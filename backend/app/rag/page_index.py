# backend/app/rag/page_index.py
"""
Vectorless RAG — Page Index Builder
Splits case evidence text into chunks and stores them with light metadata.
No embeddings, no vector DB — keyword/structure-based retrieval only.
"""
from dataclasses import dataclass, field
from typing import List
import re
import uuid


@dataclass
class PageNode:
    node_id: str
    case_id: str
    evidence_id: str
    title: str
    text: str
    summary: str


def _chunk_text(text: str, max_words: int = 150) -> List[str]:
    """Split text into rough paragraph/word-count chunks."""
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    chunks = []
    for para in paragraphs:
        words = para.split()
        if len(words) <= max_words:
            chunks.append(para)
        else:
            for i in range(0, len(words), max_words):
                chunks.append(" ".join(words[i:i + max_words]))
    return chunks or [text.strip()]


def _summarize(text: str, max_chars: int = 120) -> str:
    """Cheap heuristic summary — first N chars, no LLM call needed."""
    clean = " ".join(text.split())
    return clean[:max_chars] + ("..." if len(clean) > max_chars else "")


def build_page_index(case_id: str, evidence_texts: List[dict]) -> List[PageNode]:
    """
    evidence_texts: [{"evidence_id": str, "filename": str, "text": str}, ...]
    Returns a flat list of PageNode chunks for the case.
    """
    nodes: List[PageNode] = []
    for ev in evidence_texts:
        if not ev.get("text"):
            continue
        chunks = _chunk_text(ev["text"])
        for chunk in chunks:
            nodes.append(PageNode(
                node_id=str(uuid.uuid4()),
                case_id=case_id,
                evidence_id=ev["evidence_id"],
                title=ev.get("filename", "unknown"),
                text=chunk,
                summary=_summarize(chunk),
            ))
    return nodes