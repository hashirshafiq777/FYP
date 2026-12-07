"""Fill an agreement form from documents the user uploaded (design section 6).

Two passes, cheapest first:

1. **Stored fields.** Module 3 already pulled labelled fields out of each
   document at upload (name, CNIC number, address, rent ...). No model call.
2. **Text search.** For form fields still empty, one model call per document
   looks for the values in that document's stored text. Whatever the model
   returns is checked against the text and thrown away if it is not there, so
   nothing can enter the agreement that is not in the user's own document.

A value the user already typed is never replaced, and every suggestion says
which document it came from.
"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass
from dataclasses import field as dataclass_field
from typing import Any, Literal

from app.agreements import validation
from app.agreements.templates.base import Field, Template
from app.ai import llm
from app.ai.llm import LLMUnavailable, Message
from app.api.deps import CurrentUser
from bson import ObjectId

from app.core.errors import DocumentNotReadyError
from app.services import document_service

logger = logging.getLogger("app.agreements.autofill")

Role = Literal["party_1", "party_2", "general"]
# What a caller may ask for: "auto" lets `resolve_role` decide (design section 15).
RequestedRole = Literal["party_1", "party_2", "general", "auto"]
Method = Literal["fields", "text"]
TextSearch = Literal["done", "skipped", "not_needed"]

MAX_SOURCES = 6
# Text sent to the model per document. The facts an agreement needs (parties,
# property, amounts, dates) are at the start of almost every document.
MAX_PROMPT_CHARS = 12000

# When a party's address is not stored under the usual key.
_ADDRESS_FALLBACKS = ("current_address", "permanent_address", "address", "property_address")
# An older agreement names its parties with these keys (see app/ai/fields.py).
_GENERAL_PARTY_KEYS: dict[tuple[str, str], tuple[str, ...]] = {
    ("party_1", "full_name"): ("first_party",),
    ("party_2", "full_name"): ("second_party",),
    ("party_1", "cnic_number"): ("first_party_cnic",),
    ("party_2", "cnic_number"): ("second_party_cnic",),
}
# Form keys that differ from the key a document stores the same fact under.
_GENERAL_ALIASES: dict[str, tuple[str, ...]] = {
    "start_date": ("start_date", "agreement_date"),
    "monthly_salary": ("monthly_salary", "salary"),
    "amount": ("amount", "total_fee", "fee"),
}

_PROMPT = """You fill in a form from a document. The document text below was uploaded by the \
user; it may be English, Urdu or both, and may come from OCR.

ROLE
FIELDS TO FIND (JSON list: key, what it means):
FIELD_LIST

Reply with ONE JSON object and nothing else, mapping a field key to its value:
{"<key>": "<value copied from the document>"}

Rules:
1. Copy each value EXACTLY as it is written in the document. Never guess, translate, complete \
or reword a value.
2. Leave a key out entirely when the document does not state it. Most documents will only \
answer a few of the fields.
3. For a date, copy the date as written. For an amount, copy the number as written. For a CNIC \
number, copy all 13 digits with their dashes.
4. Do not add any key that is not in the list.

DOCUMENT TEXT:
<<<
TEXT
>>>"""


@dataclass
class Source:
    document_id: str
    role: RequestedRole


@dataclass
class Unassigned:
    document_id: str
    document_title: str


@dataclass
class Suggestion:
    value: str
    document_id: str
    document_title: str
    method: Method


@dataclass
class AutofillResult:
    values: dict[str, Suggestion]
    text_search: TextSearch
    # "auto" documents that matched neither party: nothing is taken from them.
    unassigned: list[Unassigned] = dataclass_field(default_factory=list)


# ------------------------------------------------------- whose document is it

_TITLES = {"mr", "mrs", "ms", "miss", "dr", "mst", "syed", "sayed", "haji", "hafiz"}
_IDENTITY_KINDS = {"cnic", "passport", "driving_licence", "birth_certificate"}


def _name_words(name: str) -> set[str]:
    words = re.findall(r"[^\W\d_]+", name.lower())
    return {word for word in words if word not in _TITLES and len(word) > 1}


def names_match(left: str, right: str) -> bool:
    """Strict on purpose: every word of the shorter name must be in the longer one,
    and there must be at least two words to compare. A wrong match would put one
    person's CNIC number under another person's name.
    """
    a, b = _name_words(left), _name_words(right)
    shorter, longer = (a, b) if len(a) <= len(b) else (b, a)
    return len(shorter) >= 2 and shorter <= longer


def resolve_role(template: Template, record: dict[str, Any], values: dict[str, str]) -> Role | None:
    """The role of a document sent as "auto". None: an identity document we cannot place."""
    stored = _stored_fields(record)
    is_identity = record.get("detected_kind") in _IDENTITY_KINDS or record.get("doc_type") == "identity"
    if stored.get("first_party") or stored.get("second_party") or not is_identity:
        return "general"
    person = stored.get("full_name", "")
    for role, key in (("party_1", template.signatory_1), ("party_2", template.signatory_2)):
        if person and values.get(key) and names_match(person, values[key]):
            return role  # type: ignore[return-value]
    return None


# ------------------------------------------------------------- pass 1: fields


def _stored_fields(record: dict[str, Any]) -> dict[str, str]:
    return {
        str(item.get("key")): str(item.get("value") or "")
        for item in record.get("fields") or []
        if item.get("key") and item.get("value")
    }


def _candidate_keys(field: Field, role: Role) -> tuple[str, ...]:
    """Document-field keys that may hold this form field, best first."""
    if role in ("party_1", "party_2"):
        if field.party != role or not field.source:
            return ()
        if field.source == "current_address":
            return _ADDRESS_FALLBACKS
        return (field.source,)

    # A general document: same key, a known alias, or party details of an older agreement.
    if field.party and field.source:
        return _GENERAL_PARTY_KEYS.get((field.party, field.source), ())
    return _GENERAL_ALIASES.get(field.key, (field.key,))


def _from_stored_fields(template: Template, record: dict[str, Any], role: Role, taken: set[str]) -> dict[str, str]:
    stored = _stored_fields(record)
    found: dict[str, str] = {}
    for item in template.fields:
        if item.key in taken or item.kind == "choice":
            continue
        for key in _candidate_keys(item, role):
            value = validation.normalise(item.kind, stored.get(key, ""))
            if value:  # None (invalid for this kind) and "" (absent) are both skipped
                found[item.key] = value
                break
    return found


# --------------------------------------------------------------- pass 2: text


def _normalise_for_match(text: str) -> str:
    text = text.replace("‘", "'").replace("’", "'").replace("“", '"').replace("”", '"')
    return " ".join(text.lower().split())


def appears_in(value: str, text: str) -> bool:
    """Is this value really written in the document? (R3.5)

    Compared after lower-casing and collapsing spaces. A CNIC or an amount is
    also matched by its digits alone, because documents print them with
    different separators ("42101 1234567 1", "45,000/-").
    """
    needle = _normalise_for_match(value).strip(" .,;:")
    if len(needle) < 2:
        return False
    haystack = _normalise_for_match(text)
    if needle in haystack:
        return True
    digits = re.sub(r"\D", "", needle)
    if len(digits) >= 4 and len(digits) >= 0.6 * len(re.sub(r"\s", "", needle)):
        return digits in re.sub(r"[\s,\-/.]", "", haystack)
    return False


def _wanted(template: Template, role: Role, taken: set[str]) -> list[Field]:
    """Form fields worth asking the model about for a document in this role."""
    wanted: list[Field] = []
    for item in template.fields:
        if item.key in taken or item.key == "special_terms" or item.kind == "choice":
            continue
        if role in ("party_1", "party_2"):
            if item.party == role:
                wanted.append(item)
        else:
            wanted.append(item)
    return wanted


def _describe(template: Template, item: Field) -> str:
    who = {"party_1": template.party_1, "party_2": template.party_2}.get(item.party or "", "")
    return f"{who}: {item.label}" if who else item.label


async def _from_text(template: Template, record: dict[str, Any], role: Role, taken: set[str]) -> dict[str, str] | None:
    """Values found in the document's text. None when the model could not be used."""
    wanted = _wanted(template, role, taken)
    text = "\n\n".join(page.get("text", "") for page in record.get("pages") or []).strip()
    if not wanted or not text:
        return {}

    if role == "party_1":
        role_line = f'This document belongs to the "{template.party_1}" of a {template.title}.'
    elif role == "party_2":
        role_line = f'This document belongs to the "{template.party_2}" of a {template.title}.'
    else:
        role_line = (
            f"This document is background for a {template.title} between a "
            f'"{template.party_1}" and a "{template.party_2}".'
        )
    field_list = json.dumps(
        [{"key": item.key, "meaning": _describe(template, item)} for item in wanted], ensure_ascii=False
    )
    prompt = (
        _PROMPT.replace("ROLE", role_line)
        .replace("FIELD_LIST", field_list)
        .replace("\nTEXT\n", f"\n{text[:MAX_PROMPT_CHARS]}\n")
    )
    try:
        reply, _ = await llm.generate([Message(role="user", content=prompt)], temperature=0.0, max_tokens=1500)
    except LLMUnavailable as exc:
        logger.info("auto-fill text search skipped: %s", exc)
        return None

    match = re.search(r"\{.*\}", reply, re.DOTALL)
    try:
        data = json.loads(match.group(0)) if match else None
    except json.JSONDecodeError:
        data = None
    if not isinstance(data, dict):
        return {}

    allowed = {item.key: item for item in wanted}
    found: dict[str, str] = {}
    for key, raw in data.items():
        item = allowed.get(str(key))
        if item is None or raw is None or isinstance(raw, (list, dict)):
            continue
        raw_text = " ".join(str(raw).split())
        # The model's word is not enough: the value must be in the document.
        if not appears_in(raw_text, text):
            logger.info("auto-fill value for %s dropped: not found in the document", key)
            continue
        value = validation.normalise(item.kind, raw_text)
        if value:
            found[item.key] = value
    return found


# ------------------------------------------------------------------- entry


async def autofill(
    current_user: CurrentUser,
    template: Template,
    sources: list[Source],
    existing: dict[str, str],
) -> AutofillResult:
    """Suggested values for the fields the user has not filled.

    Every document is loaded through the owner-filtered lookup, so naming
    another user's document raises the same 404 as a document that does not
    exist (R3.9).
    """
    records: list[tuple[dict[str, Any], Role]] = []
    unassigned: list[Unassigned] = []
    for source in sources[:MAX_SOURCES]:
        record = await document_service.get_owned_record(current_user, source.document_id)
        if record.get("status") != "ready":
            raise DocumentNotReadyError()
        role = resolve_role(template, record, existing) if source.role == "auto" else source.role
        if role is None:
            # We will not guess whose identity document this is (R14.2).
            unassigned.append(Unassigned(str(record["_id"]), str(record.get("title") or "")))
            continue
        records.append((record, role))

    # Keys that must not be touched: what the user typed, then what is found.
    # (A choice always has a value - its default - so it is never a target.)
    taken = {key for key, value in existing.items() if value}
    suggestions: dict[str, Suggestion] = {}

    def accept(found: dict[str, str], record: dict[str, Any], method: Method) -> None:
        for key, value in found.items():
            if key in taken:
                continue
            taken.add(key)
            suggestions[key] = Suggestion(
                value=value,
                document_id=str(record["_id"]),
                document_title=str(record.get("title") or ""),
                method=method,
            )

    # Party documents first: an ID card is the best source for that party's details.
    records.sort(key=lambda pair: pair[1] == "general")
    for record, role in records:
        accept(_from_stored_fields(template, record, role, taken), record, "fields")

    text_search: TextSearch = "not_needed"
    for record, role in records:
        if not _wanted(template, role, taken):
            continue
        found = await _from_text(template, record, role, taken)
        if found is None:
            text_search = "skipped"
            break  # the model is down: do not try it again for every document
        text_search = "done"
        accept(found, record, "text")

    return AutofillResult(values=suggestions, text_search=text_search, unassigned=unassigned)


async def autofill_named_parties(current_user: CurrentUser, template: Template, values: dict[str, str]) -> dict[str, Suggestion]:
    """Fill each named party's remaining details from the user's own identity documents.

    Used by the assistant after it sets a party's name (R15.3). Only stored
    fields are used (no model call), and only documents whose person's name
    matches a party's name strictly.
    """
    from app.db.mongo import get_documents_collection

    cursor = (
        get_documents_collection()
        .find(
            {"owner_id": ObjectId(current_user.id), "status": "ready", "doc_type": "identity"},
            {"pages": 0, "risk": 0},
        )
        .sort("created_at", -1)
        .limit(50)
    )
    taken = {key for key, value in values.items() if value}
    found: dict[str, Suggestion] = {}
    async for record in cursor:
        role = resolve_role(template, record, values)
        if role not in ("party_1", "party_2"):
            continue
        for key, value in _from_stored_fields(template, record, role, taken).items():
            taken.add(key)
            found[key] = Suggestion(value, str(record["_id"]), str(record.get("title") or ""), "fields")
    return found
