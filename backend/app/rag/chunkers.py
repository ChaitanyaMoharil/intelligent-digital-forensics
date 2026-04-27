"""
One function per file type. Each returns a list of dicts:
  {
    "chunk_text": str,
    "chunk_index": int,
    "page_number": int | None,
    "timestamp_start": float | None,
    "timestamp_end": float | None,
  }
"""
import json
import io
from typing import List, Dict, Any


# ── Text / CSV ────────────────────────────────────────────────────────────────

def chunk_text(raw_bytes: bytes, chunk_size: int = 500, overlap: int = 50) -> List[Dict[str, Any]]:
    """
    Split plain text into overlapping chunks of ~chunk_size characters.
    Works for .txt and .csv files.
    """
    text = raw_bytes.decode("utf-8", errors="replace")
    # split on double newlines first (natural paragraph boundaries)
    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]

    chunks = []
    current = ""
    chunk_index = 0

    for para in paragraphs:
        if len(current) + len(para) <= chunk_size:
            current += (" " if current else "") + para
        else:
            if current:
                chunks.append({
                    "chunk_text": current,
                    "chunk_index": chunk_index,
                    "page_number": None,
                    "timestamp_start": None,
                    "timestamp_end": None,
                })
                chunk_index += 1
                # overlap: carry forward last `overlap` chars
                current = current[-overlap:] + " " + para if overlap else para
            else:
                # single paragraph larger than chunk_size — split by words
                words = para.split()
                buf = []
                buf_len = 0
                for word in words:
                    if buf_len + len(word) > chunk_size and buf:
                        chunks.append({
                            "chunk_text": " ".join(buf),
                            "chunk_index": chunk_index,
                            "page_number": None,
                            "timestamp_start": None,
                            "timestamp_end": None,
                        })
                        chunk_index += 1
                        buf = buf[-5:] if overlap else []  # keep last 5 words as overlap
                        buf_len = sum(len(w) for w in buf)
                    buf.append(word)
                    buf_len += len(word) + 1
                if buf:
                    current = " ".join(buf)

    if current.strip():
        chunks.append({
            "chunk_text": current.strip(),
            "chunk_index": chunk_index,
            "page_number": None,
            "timestamp_start": None,
            "timestamp_end": None,
        })

    return chunks


# ── PDF ───────────────────────────────────────────────────────────────────────

def chunk_pdf(raw_bytes: bytes) -> List[Dict[str, Any]]:
    """
    Extract text page by page from a PDF.
    Each page becomes one or more chunks.
    """
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(raw_bytes))
    chunks = []
    chunk_index = 0

    for page_num, page in enumerate(reader.pages, start=1):
        page_text = page.extract_text() or ""
        page_text = page_text.strip()
        if not page_text:
            continue

        # If page text is large, split further
        if len(page_text) > 800:
            words = page_text.split()
            buf = []
            buf_len = 0
            for word in words:
                if buf_len + len(word) > 700 and buf:
                    chunks.append({
                        "chunk_text": " ".join(buf),
                        "chunk_index": chunk_index,
                        "page_number": page_num,
                        "timestamp_start": None,
                        "timestamp_end": None,
                    })
                    chunk_index += 1
                    buf = buf[-5:]
                    buf_len = sum(len(w) for w in buf)
                buf.append(word)
                buf_len += len(word) + 1
            if buf:
                chunks.append({
                    "chunk_text": " ".join(buf),
                    "chunk_index": chunk_index,
                    "page_number": page_num,
                    "timestamp_start": None,
                    "timestamp_end": None,
                })
                chunk_index += 1
        else:
            chunks.append({
                "chunk_text": page_text,
                "chunk_index": chunk_index,
                "page_number": page_num,
                "timestamp_start": None,
                "timestamp_end": None,
            })
            chunk_index += 1

    return chunks


# ── Transcript (JSON from Phase 1 Celery) ────────────────────────────────────

def chunk_transcript(raw_bytes: bytes) -> List[Dict[str, Any]]:
    """
    Parse a Whisper-style transcript JSON.
    Expected format (from Phase 1 Celery output):
    {
      "segments": [
        {"start": 0.0, "end": 3.2, "text": "Hello world"},
        ...
      ],
      "text": "full transcript text"
    }

    Groups segments into ~30-second windows to form meaningful chunks.
    Falls back to plain text chunking if the format is unexpected.
    """
    try:
        data = json.loads(raw_bytes.decode("utf-8", errors="replace"))
    except json.JSONDecodeError:
        # Not valid JSON — treat as plain text
        return chunk_text(raw_bytes)

    segments = data.get("segments", [])

    if not segments:
        # Might be a plain text transcript
        full_text = data.get("text", "")
        if full_text:
            return chunk_text(full_text.encode("utf-8"))
        return []

    chunks = []
    chunk_index = 0
    WINDOW_SECONDS = 30.0

    window_texts = []
    window_start = segments[0].get("start", 0.0)
    window_end = window_start

    for seg in segments:
        seg_start = seg.get("start", 0.0)
        seg_end = seg.get("end", seg_start + 1.0)
        seg_text = seg.get("text", "").strip()

        if not seg_text:
            continue

        if seg_end - window_start > WINDOW_SECONDS and window_texts:
            # flush current window
            chunks.append({
                "chunk_text": " ".join(window_texts),
                "chunk_index": chunk_index,
                "page_number": None,
                "timestamp_start": round(window_start, 2),
                "timestamp_end": round(window_end, 2),
            })
            chunk_index += 1
            window_texts = [seg_text]
            window_start = seg_start
            window_end = seg_end
        else:
            window_texts.append(seg_text)
            window_end = seg_end

    # flush last window
    if window_texts:
        chunks.append({
            "chunk_text": " ".join(window_texts),
            "chunk_index": chunk_index,
            "page_number": None,
            "timestamp_start": round(window_start, 2),
            "timestamp_end": round(window_end, 2),
        })

    return chunks


# ── Router: pick the right chunker ───────────────────────────────────────────

def chunk_file(
    raw_bytes: bytes,
    file_type: str,
    original_filename: str
) -> List[Dict[str, Any]]:
    """
    Route to the correct chunker based on file_type and filename extension.
    file_type values come from your existing ALLOWED_TYPES map:
      'document', 'audio', 'video', 'image'
    """
    ext = original_filename.rsplit(".", 1)[-1].lower() if "." in original_filename else ""

    if ext == "pdf":
        return chunk_pdf(raw_bytes)

    if ext == "json":
        # Assume it's a Whisper transcript from Phase 1
        return chunk_transcript(raw_bytes)

    if file_type == "document" or ext in ("txt", "csv", "log", "md"):
        return chunk_text(raw_bytes)

    # video/audio/image — not directly indexable as text
    # Phase 1 will produce a .json transcript for audio/video which gets indexed separately
    return []