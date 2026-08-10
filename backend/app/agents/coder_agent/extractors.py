"""Deterministic (regex-based, no LLM) extractors for the Coder Agent.

Supports three evidence shapes:
    - plain text / logs        -> extract_from_text()
    - CSV                      -> extract_from_csv()
    - WhatsApp text exports    -> extract_from_whatsapp()

Every function returns a plain ``dict`` mapping an entity category to a
list of structured dicts (``{"value": ..., "context": ...}``) so the
Coder Agent can turn each hit into a source-attributable Finding.
"""

from __future__ import annotations

import csv
import io
import re
from typing import Any, Dict, List

# ------------------------------------------------------------------
# Entity categories produced by every extractor. Kept as a constant so
# CoderAgent and the tests agree on the exact key set.
# ------------------------------------------------------------------
ENTITY_CATEGORIES = [
    "ip_addresses",
    "emails",
    "urls",
    "phone_numbers",
    "dates",
    "times",
    "usernames",
    "file_paths",
    "amounts",
]

# ------------------------------------------------------------------
# Regex patterns
# ------------------------------------------------------------------

# IPv4 - validated octet-by-octet (0-255) to cut down false positives.
_OCTET = r"(25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)"
IPV4_RE = re.compile(rf"\b{_OCTET}\.{_OCTET}\.{_OCTET}\.{_OCTET}\b")

EMAIL_RE = re.compile(
    r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"
)

URL_RE = re.compile(
    r"\b(?:https?://|www\.)[^\s<>\"')]+", re.IGNORECASE
)

# +country code / (area) / dashes-dots-spaces, 7-15 digits total.
PHONE_RE = re.compile(
    r"(?<!\w)(?:\+?\d{1,3}[\s.-]?)?"
    r"(?:\(\d{2,4}\)[\s.-]?)?"
    r"\d{3,4}[\s.-]?\d{3,4}(?:[\s.-]?\d{2,4})?(?!\w)"
)
# Reject short numeric noise (e.g. bare 3-4 digit fragments) after matching.
_PHONE_MIN_DIGITS = 7

DATE_RE = re.compile(
    r"\b("
    r"\d{4}-\d{2}-\d{2}"                                   # 2024-08-09
    r"|\d{1,2}/\d{1,2}/\d{2,4}"                              # 09/08/2024 or 8/9/24
    r"|\d{1,2}-\d{1,2}-\d{2,4}"                              # 09-08-2024
    r"|\d{1,2}\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)"
    r"[a-z]*\s+\d{2,4}"                                      # 9 Aug 2024
    r"|(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)"
    r"[a-z]*\s+\d{1,2},?\s+\d{2,4}"                           # Aug 9, 2024
    r")\b",
    re.IGNORECASE,
)

TIME_RE = re.compile(
    r"\b\d{1,2}:\d{2}(?::\d{2})?\s?(?:[AaPp][Mm])?\b"
)

# Windows paths, UNC paths, and Unix absolute paths (with a file extension
# or at least two path segments to avoid matching plain fractions/dates).
FILE_PATH_RE = re.compile(
    r"(?:[A-Za-z]:\\(?:[^\\/:*?\"<>|\r\n]+\\)*[^\\/:*?\"<>|\r\n]+"   # C:\a\b\c.txt
    r"|\\\\[^\\/:*?\"<>|\r\n]+(?:\\[^\\/:*?\"<>|\r\n]+)+"            # \\share\path
    r"|/(?:[^/\s:*?\"<>|]+/)+[^/\s:*?\"<>|]*)"                        # /var/log/x.log
)

# $1,234.56 | INR-symbol 500 | 500 INR | USD 500 | 500 rupees / dollars
_CURRENCY_SYMBOLS = r"[$\u20ac\u00a3\u20b9\u00a5]"
_CURRENCY_CODES = r"(?:USD|INR|EUR|GBP|JPY|AUD|CAD)"
_CURRENCY_WORDS = r"(?:rupees?|dollars?|rs\.?|bucks)"
AMOUNT_RE = re.compile(
    rf"(?:"
    rf"{_CURRENCY_SYMBOLS}\s?\d[\d,]*(?:\.\d{{1,2}})?"
    rf"|\d[\d,]*(?:\.\d{{1,2}})?\s?{_CURRENCY_CODES}"
    rf"|{_CURRENCY_CODES}\s?\d[\d,]*(?:\.\d{{1,2}})?"
    rf"|\d[\d,]*(?:\.\d{{1,2}})?\s?{_CURRENCY_WORDS}"
    rf"|{_CURRENCY_WORDS}\s?\d[\d,]*(?:\.\d{{1,2}})?"
    rf")",
    re.IGNORECASE,
)

# Generic "username identified in free text" patterns: @handles and
# explicit user:/username= key-value mentions. WhatsApp senders are
# extracted separately (more reliable) in extract_from_whatsapp().
USERNAME_RE = re.compile(
    r"(?:@([A-Za-z0-9_.]{2,32}))"
    r"|(?:\b(?:user(?:name)?|login)\s*[:=]\s*([A-Za-z0-9_.@-]{2,64}))",
    re.IGNORECASE,
)

# WhatsApp export line, e.g.:
#   "12/08/23, 10:15 PM - John Doe: message text"
#   "[12/08/2023, 22:15:03] John Doe: message text"
_WHATSAPP_LINE_RE = re.compile(
    r"^\[?(?P<date>\d{1,2}[/.-]\d{1,2}[/.-]\d{2,4}),?\s+"
    r"(?P<time>\d{1,2}:\d{2}(?::\d{2})?\s?(?:[AaPp][Mm])?)\]?\s*[-\u2013]?\s*"
    r"(?P<sender>[^:]{1,64}):\s*(?P<message>.*)$"
)


def _dedup_context(
    matches: List[str], text: str, window: int = 40
) -> List[Dict[str, Any]]:
    """Turn raw regex matches into ``{value, context}`` dicts, de-duplicated
    on value while preserving first-seen order."""
    seen: Dict[str, Dict[str, Any]] = {}
    for m in matches:
        value = m.strip().rstrip(".,;:)")
        if not value or value in seen:
            continue
        idx = text.find(m)
        if idx == -1:
            context = ""
        else:
            start = max(0, idx - window)
            end = min(len(text), idx + len(m) + window)
            context = text[start:end].replace("\n", " ").strip()
        seen[value] = {"value": value, "context": context}
    return list(seen.values())


def extract_from_text(text: str) -> Dict[str, List[Dict[str, Any]]]:
    """Extract structured entities from a plain-text/log blob.

    Returns a dict keyed by ``ENTITY_CATEGORIES``. Never raises on
    malformed input - an empty/None text yields empty lists for every
    category.
    """
    if not text:
        return {cat: [] for cat in ENTITY_CATEGORIES}

    ip_matches = [m.group(0) for m in IPV4_RE.finditer(text)]

    phone_candidates = [m.group(0) for m in PHONE_RE.finditer(text)]
    phone_matches = [
        p for p in phone_candidates if len(re.sub(r"\D", "", p)) >= _PHONE_MIN_DIGITS
    ]

    username_matches = []
    for m in USERNAME_RE.finditer(text):
        handle = m.group(1) or m.group(2)
        if handle:
            username_matches.append(handle)

    result = {
        "ip_addresses": _dedup_context(ip_matches, text),
        "emails": _dedup_context(EMAIL_RE.findall(text), text),
        "urls": _dedup_context([m.group(0) for m in URL_RE.finditer(text)], text),
        "phone_numbers": _dedup_context(phone_matches, text),
        "dates": _dedup_context([m.group(0) for m in DATE_RE.finditer(text)], text),
        "times": _dedup_context([m.group(0) for m in TIME_RE.finditer(text)], text),
        "usernames": _dedup_context(username_matches, text),
        "file_paths": _dedup_context([m.group(0) for m in FILE_PATH_RE.finditer(text)], text),
        "amounts": _dedup_context([m.group(0) for m in AMOUNT_RE.finditer(text)], text),
    }
    return result


def extract_from_csv(text: str) -> Dict[str, List[Dict[str, Any]]]:
    """Extract entities from CSV content.

    The file is parsed with ``csv.reader`` so quoted/delimited values are
    handled correctly, then every row is flattened into a text line and
    run through :func:`extract_from_text`. This avoids needing to know
    column semantics ahead of time while still giving each match a
    row-level context snippet.
    """
    if not text:
        return {cat: [] for cat in ENTITY_CATEGORIES}

    try:
        rows = list(csv.reader(io.StringIO(text)))
    except csv.Error:
        # Fall back to treating it as plain text if it isn't valid CSV.
        return extract_from_text(text)

    flattened = "\n".join(" ".join(cell for cell in row if cell) for row in rows)
    return extract_from_text(flattened)


def extract_from_whatsapp(text: str) -> Dict[str, List[Dict[str, Any]]]:
    """Extract entities from a WhatsApp chat export.

    Sender names are parsed directly from each chat line (more reliable
    than the generic username regex) and merged into the ``usernames``
    category. All other categories run over the full text so dates/times
    already present in each line prefix are still picked up.
    """
    if not text:
        return {cat: [] for cat in ENTITY_CATEGORIES}

    result = extract_from_text(text)

    senders: List[str] = []
    for line in text.splitlines():
        m = _WHATSAPP_LINE_RE.match(line.strip())
        if m:
            sender = m.group("sender").strip()
            if sender and not sender.lower().startswith("messages and calls are"):
                senders.append(sender)

    existing = {u["value"] for u in result["usernames"]}
    for s in senders:
        if s not in existing:
            result["usernames"].append({"value": s, "context": s})
            existing.add(s)

    return result
