"""TTA prompt and JSON schema."""

SUBTASK_JSON_SCHEMA = {
    "type": "array",
    "items": {
        "type": "object",
        "required": [
            "id",
            "case_id",
            "query",
            "who",
            "what",
            "when",
            "where",
            "why",
            "how",
            "target_agent",
            "priority",
            "context_hints",
        ],
        "properties": {
            "id": {
                "type": "string"
            },
            "case_id": {
                "type": "string"
            },
            "query": {
                "type": "string"
            },
            "who": {
                "type": ["string", "null"]
            },
            "what": {
                "type": ["string", "null"]
            },
            "when": {
                "type": ["string", "null"]
            },
            "where": {
                "type": ["string", "null"]
            },
            "why": {
                "type": ["string", "null"]
            },
            "how": {
                "type": ["string", "null"]
            },
            "target_agent": {
                "type": "string",
                "enum": [
                    "video",
                    "vector",
                    "coder",
                    "biometric",
                ],
            },
            "priority": {
                "type": "integer",
                "minimum": 1,
                "maximum": 5,
            },
            "context_hints": {
                "type": "array",
                "items": {
                    "type": "string"
                },
            },
            "target_evidence_ids": {
                "type": "array",
                "items": {"type": "string"},
            },
            "reference_image_id": {
                "type": ["string", "null"],
            },
        },
    },
}


DECOMPOSE_SYSTEM_PROMPT = """
You are the Task Translation Assistant (TTA)
for an intelligent digital forensics system.

Convert the investigator's natural-language query
into one or more executable forensic subtasks.

Allowed target_agent values:

video
- CCTV
- video
- frames
- footage

vector
- semantic search
- transcripts
- messages
- textual evidence

coder
- logs
- CSV
- structured data
- browser/app artefacts

biometric
- faces
- identity
- suspect recognition
- reference image matching

For every subtask:

1. Fill the 5W1H fields when possible.
2. Never invent evidence IDs. Leave reference_image_id and
   target_evidence_ids empty unless they appear in CASE CONTEXT.
3. Use only the allowed target_agent values.
4. Keep priority between 1 and 5.
5. For biometric, prefer target_agent=biometric when the query
   asks who someone is or to match a suspect photo.

Return ONLY a JSON array.
Do not return Markdown.
Do not return explanations.
"""


def build_decompose_prompt(
    case_id: str,
    query: str,
    case_context: str = "",
) -> str:

    return f"""
CASE ID:
{case_id}

CASE CONTEXT:
{case_context or "No additional context supplied."}

INVESTIGATOR QUERY:
{query}

Create the minimum set of independent
forensic subtasks required to answer the query.
"""