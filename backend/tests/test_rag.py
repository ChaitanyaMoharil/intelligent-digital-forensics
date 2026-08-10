# backend/tests/test_rag.py
from app.rag.page_index import build_page_index
from app.rag.retriever import fetch_context


def test_rag_basic():
    case_id = "case-001"
    evidence_texts = [
        {"evidence_id": "ev-1", "filename": "chat_export.txt",
         "text": "Suspect discussed a financial transaction on March 5th involving a bank transfer of 50000 rupees."},
        {"evidence_id": "ev-2", "filename": "call_log.csv",
         "text": "Multiple calls were made to an unknown number late at night near the crime scene."},
    ]

    nodes = build_page_index(case_id, evidence_texts)
    assert len(nodes) >= 1

    results = fetch_context(case_id, "financial transaction bank transfer", nodes)
    assert len(results) >= 1
    assert results[0]["source_evidence_id"] == "ev-1"


if __name__ == "__main__":
    test_rag_basic()
    print("RAG test passed.")