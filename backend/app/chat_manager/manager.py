"""Chat Manager orchestration. [Person A] — TODO

Pull case context from Postgres / RAG, call Ollama/LLaMA, return reply + optional
handoff to TTA.
"""


def run_chat(case_id: str, user_message: str) -> dict:
    raise NotImplementedError("chat_manager.manager not implemented yet")
