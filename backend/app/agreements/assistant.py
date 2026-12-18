"""The agreement assistant: fill or change the form from a plain instruction (design section 16).

    "seller ka naam Ali Raza hai aur gawah Usman Tariq"
        -> party_1_name = Ali Raza, witness_1_name = Usman Tariq

One model call turns the message into `{"set": {...}, "add_special_term": "...", "reply": "..."}`.
That reply is treated as untrusted: only fields of this template are kept, and
every value must pass the field's own validation (R15.4). The assistant cannot
accept a risk, tick a consent box or sign: this module never sees those (R15.5).

When it sets a party's name and one of the user's identity documents carries
that name, the rest of that party's details come from the document (R15.3).
"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass

from app.agreements import autofill, validation
from app.agreements.templates.base import Template
from app.ai import llm
from app.ai.language import LANGUAGE_NAMES, detect
from app.ai.llm import LLMUnavailable, Message
from app.api.deps import CurrentUser
from app.core.errors import AIUnavailableError

logger = logging.getLogger("app.agreements.assistant")

MAX_SPECIAL_TERM_CHARS = 600

_PROMPT = """You help a user fill in the form of a "{title}" between a "{party_1}" and a "{party_2}". \
The user writes in English, Urdu or Roman Urdu.

FORM FIELDS (key: meaning [allowed values, if limited]):
{fields}

CURRENT VALUES (JSON):
{values}

Reply with ONE JSON object and nothing else:
{{
  "set": {{"<field key>": "<new value>"}},
  "add_special_term": "<one sentence to add to the agreement, or empty>",
  "reply": "<one or two short sentences telling the user what you did, in {language}>"
}}

Rules:
1. Change only what the user asked for. Use only the field keys listed above.
2. Take every value from the user's message. Never invent a name, number, date or amount.
3. Dates as YYYY-MM-DD. Amounts and numbers as digits only. A CNIC as 12345-1234567-1.
4. For a field with allowed values, use exactly one of those values.
5. "add_special_term" is only for a term the user explicitly asks to add in words; write it as one \
clear English sentence. Do not put into it anything that has its own field.
6. If the message asks for nothing you can do with these fields, return empty "set" and say so in "reply".

USER MESSAGE:
<<<
{message}
>>>"""


@dataclass
class Change:
    field: str
    label: str
    label_ur: str
    value: str
    source: str  # "assistant" | "document"
    document_id: str | None = None
    document_title: str | None = None


@dataclass
class Result:
    reply: str
    changes: list[Change]


def _describe_fields(template: Template) -> str:
    lines: list[str] = []
    for item in template.fields:
        who = {"party_1": template.party_1, "party_2": template.party_2}.get(item.party or "", "")
        meaning = f"{who}: {item.label}" if who else item.label
        allowed = f" [one of: {', '.join(f'{o.value} = {o.label}' for o in item.options)}]" if item.options else ""
        lines.append(f"- {item.key}: {meaning} ({item.kind}){allowed}")
    return "\n".join(lines)


async def run(current_user: CurrentUser, template: Template, values: dict[str, str], message: str) -> Result:
    language = detect(message)
    prompt = _PROMPT.format(
        title=template.title,
        party_1=template.party_1,
        party_2=template.party_2,
        fields=_describe_fields(template),
        values=json.dumps(values, ensure_ascii=False),
        language=LANGUAGE_NAMES[language],
        message=message.strip(),
    )
    try:
        reply, _ = await llm.generate([Message(role="user", content=prompt)], temperature=0.0, max_tokens=1500)
    except LLMUnavailable as exc:
        logger.error("agreement assistant unavailable: %s", exc)
        raise AIUnavailableError() from None

    match = re.search(r"\{.*\}", reply, re.DOTALL)
    try:
        data = json.loads(match.group(0)) if match else {}
    except json.JSONDecodeError:
        data = {}
    if not isinstance(data, dict):
        data = {}

    changes: list[Change] = []
    updated = dict(values)

    requested = data.get("set")
    for key, raw in (requested.items() if isinstance(requested, dict) else []):
        item = template.field(str(key))
        if item is None or raw is None or isinstance(raw, (list, dict)):
            continue
        text = " ".join(str(raw).split()) if item.kind != "textarea" else str(raw).strip()
        if item.kind == "choice":
            value = text if item.option(text) else None
        else:
            value = validation.normalise(item.kind, text)
        if not value or value == updated.get(item.key):
            continue  # not valid for this field, or nothing to change
        updated[item.key] = value
        changes.append(Change(item.key, item.label, item.label_ur, value, "assistant"))

    extra = data.get("add_special_term")
    special = template.field("special_terms")
    if special is not None and isinstance(extra, str) and extra.strip():
        sentence = " ".join(extra.split())[:MAX_SPECIAL_TERM_CHARS].rstrip(".") + "."
        existing = updated.get("special_terms", "").strip()
        if sentence.lower() not in existing.lower():
            combined = f"{existing.rstrip('.')}. {sentence}" if existing else sentence
            updated["special_terms"] = combined
            changes.append(Change("special_terms", special.label, special.label_ur, combined, "assistant"))

    # A party the assistant just named: fetch the rest of their details from the
    # user's own identity documents, matched strictly by name.
    named = {change.field for change in changes if change.source == "assistant"}
    if named & {template.signatory_1, template.signatory_2}:
        filled = await autofill.autofill_named_parties(current_user, template, updated)
        for key, suggestion in filled.items():
            item = template.field(key)
            if item is None:
                continue
            updated[key] = suggestion.value
            changes.append(
                Change(key, item.label, item.label_ur, suggestion.value, "document", suggestion.document_id, suggestion.document_title)
            )

    text = data.get("reply")
    return Result(reply=" ".join(str(text).split())[:600] if isinstance(text, str) else "", changes=changes)
