"""
Layer 2 — Chat Manager
Orchestrates the full chat flow for a single investigator message:
  1. Load case context + history from Redis
  2. Classify intent (fast keyword path)
  3. Build system prompt with forensic context
  4. Call LLaMA 3.1 via Ollama
  5. Parse structured response
  6. Persist updated history
  7. Return ChatResponse to the API layer
"""

import json
import re
from datetime import datetime, timezone

from app.core.chat_history import (
    get_history,
    append_message,
    get_forensic_context,
    set_forensic_context,
)
from app.core.ollama_client import chat_completion
from app.core.intent_classifier import classify_intent_fast, IntentResult


# ── System prompt ─────────────────────────────────────────────────────────────

_SYSTEM_PROMPT_TEMPLATE = """You are ARIA — Agentic Reasoning for Investigative Analysis — the AI core of the Intelligent Digital Forensics (IDF) system.

You are assisting Investigator {investigator_name} on Case {case_number}: "{case_title}".
{suspect_line}

Your role:
- Understand the investigator's natural language query
- Reason about what digital evidence needs to be examined
- Produce a structured JSON response that the IDF agent pipeline can execute
- Maintain forensic rigour: never speculate beyond the evidence

Current case context:
{context_block}

CRITICAL RULES:
1. Always respond with valid JSON (no markdown fences, no extra text before/after the JSON)
2. The "answer" field is your natural language reply to the investigator
3. The "agent_tasks" array tells the pipeline which agents to invoke
4. Confidence must be between 0.0 and 1.0
5. Never fabricate evidence — if you don't know, say so in the answer field

Response schema (output ONLY this JSON):
{{
  "answer": "<natural language reply to the investigator>",
  "intent": "<video_query|audio_query|document_query|biometric_query|general>",
  "confidence": 0.0,
  "agent_tasks": [
    {{
      "agent": "<video_intelligence|audio_intelligence|vector_intelligence|biometric|coder|none>",
      "task": "<brief task description>",
      "query": "<exact search query or instruction for the agent>",
      "priority": "<high|medium|low>"
    }}
  ],
  "entities": {{
    "suspect_name": null,
    "time_references": [],
    "search_terms": [],
    "file_types": []
  }},
  "follow_up_questions": ["<optional clarifying question if the query is ambiguous>"]
}}"""


def _build_context_block(context: dict, case: dict) -> str:
    """Convert stored forensic context into a readable string for the prompt."""
    lines = []
    if context.get("evidence_types"):
        lines.append(f"- Evidence on file: {', '.join(context['evidence_types'])}")
    if context.get("evidence_count"):
        lines.append(f"- Total evidence items: {context['evidence_count']}")
    if context.get("key_findings"):
        lines.append("- Key findings so far:")
        for finding in context["key_findings"][-5:]:  # last 5 findings
            lines.append(f"  • {finding}")
    if not lines:
        lines.append("- No prior context established yet. This is the first query on this case.")
    return "\n".join(lines)


def _parse_llm_response(raw: str, intent_hint: IntentResult) -> dict:
    """
    Parse the LLM output. Falls back to a safe default if JSON is malformed.
    """
    # Strip markdown fences if model added them despite instructions
    cleaned = re.sub(r"```(?:json)?", "", raw).strip().rstrip("`").strip()

    try:
        parsed = json.loads(cleaned)
        # Validate required keys
        for key in ("answer", "intent", "confidence", "agent_tasks"):
            if key not in parsed:
                raise ValueError(f"Missing key: {key}")
        return parsed
    except (json.JSONDecodeError, ValueError):
        # Graceful fallback — use the fast classifier result
        return {
            "answer": raw.strip() or "I processed your query but could not format a structured response. Please rephrase.",
            "intent": intent_hint.intent,
            "confidence": intent_hint.confidence,
            "agent_tasks": _default_tasks_for_intent(intent_hint),
            "entities": intent_hint.entities,
            "follow_up_questions": [],
        }


def _default_tasks_for_intent(intent: IntentResult) -> list[dict]:
    """Fallback tasks when LLM output is unparseable."""
    mapping = {
        "video_query": {"agent": "video_intelligence", "task": "search_frames", "priority": "high"},
        "audio_query": {"agent": "audio_intelligence", "task": "search_transcript", "priority": "high"},
        "document_query": {"agent": "vector_intelligence", "task": "semantic_search", "priority": "high"},
        "biometric_query": {"agent": "biometric", "task": "face_search", "priority": "high"},
        "general": {"agent": "none", "task": "no_agent_needed", "priority": "low"},
    }
    base = mapping.get(intent.intent, mapping["general"]).copy()
    base["query"] = ""
    return [base]


# ── Main entry point ──────────────────────────────────────────────────────────

async def process_chat_message(
    message: str,
    case_id: str,
    case: dict,                   # {case_number, title, suspect_name, status}
    investigator_name: str,
    evidence_summary: list[dict] | None = None,
) -> dict:
    """
    Full chat processing pipeline for one investigator message.
    Returns a dict matching ChatResponse schema.
    """

    # 1. Fast intent classification (no LLM cost)
    intent_result = classify_intent_fast(message)

    # 2. Load history + context from Redis
    history = get_history(case_id)
    context = get_forensic_context(case_id)

    # 3. Update context with any new evidence summary passed in
    if evidence_summary:
        context["evidence_types"] = list({e.get("file_type", "unknown") for e in evidence_summary})
        context["evidence_count"] = len(evidence_summary)
        set_forensic_context(case_id, context)

    # 4. Build system prompt
    suspect_line = (
        f"The primary suspect is: {case.get('suspect_name')}."
        if case.get("suspect_name")
        else "No suspect has been identified yet."
    )
    system_prompt = _SYSTEM_PROMPT_TEMPLATE.format(
        investigator_name=investigator_name,
        case_number=case.get("case_number", "UNKNOWN"),
        case_title=case.get("title", "Untitled"),
        suspect_line=suspect_line,
        context_block=_build_context_block(context, case),
    )

    # 5. Assemble messages array for Ollama
    messages = [{"role": "system", "content": system_prompt}]
    messages.extend(history[-20:])          # keep last 20 for context window
    messages.append({"role": "user", "content": message})

    # 6. Call LLaMA via Ollama
    raw_reply = await chat_completion(messages)

    # 7. Parse structured response
    parsed = _parse_llm_response(raw_reply, intent_result)

    # 8. Persist this exchange to Redis history
    append_message(case_id, "user", message)
    append_message(case_id, "assistant", parsed.get("answer", raw_reply))

    # 9. Update context with any new findings the LLM identified
    if parsed.get("entities", {}).get("suspect_name"):
        context["confirmed_suspect"] = parsed["entities"]["suspect_name"]
        set_forensic_context(case_id, context)

    # 10. Return structured response
    return {
        "case_id": case_id,
        "message_id": _generate_message_id(),
        "answer": parsed.get("answer"),
        "intent": parsed.get("intent", intent_result.intent),
        "confidence": parsed.get("confidence", intent_result.confidence),
        "agent_tasks": parsed.get("agent_tasks", []),
        "entities": parsed.get("entities", intent_result.entities),
        "follow_up_questions": parsed.get("follow_up_questions", []),
        "routing_hint": intent_result.routing_hint,
        "model": "llama3.1:8b",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


def _generate_message_id() -> str:
    import uuid
    return str(uuid.uuid4())