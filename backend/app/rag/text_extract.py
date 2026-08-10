# backend/app/rag/text_extract.py
"""
Extracts plain text from document-type evidence at ingestion time.
Scope: .txt, .csv, .pdf only — video/audio go through transcripts (Person B's domain).
"""
import io


def extract_text_from_bytes(file_bytes: bytes, file_type: str, filename: str) -> str | None:
    """
    file_type: the value already stored in EvidenceFile.file_type
    ("document" per your ALLOWED_TYPES mapping in api/evidence.py)
    """
    ext = filename.lower().rsplit(".", 1)[-1] if "." in filename else ""

    if ext in ("txt", "csv"):
        try:
            text = file_bytes.decode("utf-8-sig", errors="ignore")
            text = text.replace("\x00", "")  # strip any NUL bytes, Postgres can't store them
            return text if text.strip() else None
        except Exception:
            return None

    if ext == "pdf":
        try:
            import pdfplumber
            text_parts = []
            with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
                for page in pdf.pages:
                    page_text = page.extract_text()
                    if page_text:
                        text_parts.append(page_text)
            text = "\n\n".join(text_parts).replace("\x00", "")
            return text if text.strip() else None
        except Exception:
            return None

    return None  # video/image/audio — not this module's job