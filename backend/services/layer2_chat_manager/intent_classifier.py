"""
Layer 2 — Intent Classifier
Uses rule-based pre-screening (fast, free) followed by an LLM call when needed.
Returns a structured IntentResult that the TTA can route.

Intent types
------------
video_query    – investigator wants to search/analyse video evidence
audio_query    – investigator wants to search/transcribe audio evidence
document_query – investigator wants to search PDFs, chat exports, CSVs
biometric_query– investigator wants face/fingerprint matching
general        – everything else (status questions, case notes, etc.)
"""

import re
from dataclasses import dataclass
from typing import Optional


# ── Keyword maps (fast path, no LLM cost) ────────────────────────────────────

_VIDEO_KEYWORDS = [
    "video", "footage", "cctv", "recording", "clip", "frame",
    "mp4", "avi", "mov", "surveillance", "visual", "stabbing",
    "fight", "scene", "watch", "show me", "play",
]

_AUDIO_KEYWORDS = [
    "audio", "call", "recording", "voice", "conversation", "phone call",
    "transcript", "speech", "whisper", "mp3", "wav", "listen",
    "who said", "what was said",
]

_DOCUMENT_KEYWORDS = [
    "document", "pdf", "message", "whatsapp", "chat", "email",
    "report", "file", "text", "read", "extract", "log", "csv",
    "spreadsheet", "note", "letter", "find in",
]

_BIOMETRIC_KEYWORDS = [
    "face", "identify", "who is", "person", "suspect", "match",
    "biometric", "fingerprint", "recognition", "photo", "image", "picture",
]


def _keyword_match(text: str, keywords: list[str]) -> bool:
    lower = text.lower()
    return any(kw in lower for kw in keywords)


def _score_intents(message: str) -> dict[str, int]:
    """Return keyword hit counts per intent type."""
    return {
        "video_query": sum(1 for kw in _VIDEO_KEYWORDS if kw in message.lower()),
        "audio_query": sum(1 for kw in _AUDIO_KEYWORDS if kw in message.lower()),
        "document_query": sum(1 for kw in _DOCUMENT_KEYWORDS if kw in message.lower()),
        "biometric_query": sum(1 for kw in _BIOMETRIC_KEYWORDS if kw in message.lower()),
    }


# ── Result dataclass ──────────────────────────────────────────────────────────

@dataclass
class IntentResult:
    intent: str                  # primary intent label
    confidence: float            # 0.0 – 1.0
    secondary_intents: list[str] # other possible intents (for multi-modal queries)
    entities: dict               # extracted entities: suspect, time range, keyword, etc.
    routing_hint: str            # human-readable routing explanation


# ── Main classifier ───────────────────────────────────────────────────────────

def classify_intent_fast(message: str) -> IntentResult:
    """
    Pure keyword classifier — runs in microseconds with no LLM cost.
    Used as the primary path; LLM refinement is done downstream by the chat
    manager if scores are ambiguous.
    """
    scores = _score_intents(message)
    total = sum(scores.values())

    if total == 0:
        return IntentResult(
            intent="general",
            confidence=0.9,
            secondary_intents=[],
            entities=_extract_entities(message),
            routing_hint="No forensic-specific keywords detected. Treating as general query.",
        )

    # Primary intent = highest scoring bucket
    primary = max(scores, key=scores.get)
    primary_score = scores[primary]
    confidence = min(primary_score / max(total, 1), 1.0)

    # Secondary intents = any other bucket with at least 1 hit
    secondary = [k for k, v in scores.items() if v > 0 and k != primary]

    routing_hints = {
        "video_query": "Route to Video Intelligence Agent (CLIP + LLaVA pipeline).",
        "audio_query": "Route to Audio/Transcript Agent (Whisper pipeline).",
        "document_query": "Route to Vector Intelligence Agent (Qdrant semantic search).",
        "biometric_query": "Route to Biometric Agent (YOLOv8 + ArcFace).",
    }

    return IntentResult(
        intent=primary,
        confidence=round(confidence, 2),
        secondary_intents=secondary,
        entities=_extract_entities(message),
        routing_hint=routing_hints.get(primary, "General forensic assistant."),
    )


def _extract_entities(message: str) -> dict:
    """
    Light entity extraction — no NLP library needed for MVP.
    Extracts: time references, file extensions, quoted keywords, names.
    """
    entities: dict = {}

    # Time references  e.g. "after 10pm", "on 3rd March", "between 2am and 4am"
    time_patterns = [
        r"\b\d{1,2}[:.]\d{2}\s*(?:am|pm)?\b",
        r"\b(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b",
        r"\b\d{1,2}(?:st|nd|rd|th)?\s+(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)\w*\b",
    ]
    times = []
    for pattern in time_patterns:
        times.extend(re.findall(pattern, message, re.IGNORECASE))
    if times:
        entities["time_references"] = times

    # File extensions
    extensions = re.findall(r"\b\w+\.(mp4|avi|mov|mp3|wav|pdf|csv|txt|jpg|png)\b", message, re.IGNORECASE)
    if extensions:
        entities["file_types"] = list(set(extensions))

    # Quoted search terms
    quoted = re.findall(r'"([^"]+)"|\'([^\']+)\'', message)
    flat_quoted = [q[0] or q[1] for q in quoted]
    if flat_quoted:
        entities["search_terms"] = flat_quoted

    # Suspect name hints  (very basic: capitalised words after "suspect" / "accused")
    suspect_match = re.search(
        r"(?:suspect|accused|defendant|perpetrator)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)",
        message,
    )
    if suspect_match:
        entities["suspect_name"] = suspect_match.group(1)

    return entities