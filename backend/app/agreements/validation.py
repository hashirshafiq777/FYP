"""Field rules: what counts as a valid CNIC, date, number or amount (R2.3, R2.4).

`normalise` turns what a person (or a document) wrote into one canonical form,
or returns None when it is not a valid value of that kind. Canonical forms:

    cnic    12345-1234567-1
    date    2026-01-31          (ISO; shown as "31 January 2026")
    number  12                  (digits only)
    money   45000               (digits only; shown as "Rs. 45,000")
"""

from __future__ import annotations

import re
from datetime import date, datetime

from app.agreements.templates.base import Field, Template

MAX_TEXT_CHARS = 300
MAX_TEXTAREA_CHARS = 2000

_DATE_FORMATS = (
    "%Y-%m-%d",
    "%d.%m.%Y",
    "%d/%m/%Y",
    "%d-%m-%Y",
    "%d %B %Y",
    "%d %b %Y",
    "%B %d, %Y",
    "%b %d, %Y",
    "%d %B, %Y",
)
_ORDINAL = re.compile(r"(?<=\d)(st|nd|rd|th)\b", re.IGNORECASE)


def _clean(value: object) -> str:
    return " ".join(str(value if value is not None else "").split())


def parse_date(value: str) -> date | None:
    text = _ORDINAL.sub("", _clean(value))
    for fmt in _DATE_FORMATS:
        try:
            parsed = datetime.strptime(text, fmt).date()
        except ValueError:
            continue
        # A two-digit or absurd year is a misread, not a date for an agreement.
        if 1900 <= parsed.year <= 2200:
            return parsed
    return None


def normalise(kind: str, value: object) -> str | None:
    """Canonical form of `value` for a field of `kind`; None when it is not valid. "" stays ""."""
    text = _clean(value)
    if not text:
        return ""

    if kind == "cnic":
        digits = re.sub(r"\D", "", text)
        if len(digits) != 13 or re.search(r"[A-Za-z]", text):
            return None
        return f"{digits[:5]}-{digits[5:12]}-{digits[12]}"

    if kind == "date":
        parsed = parse_date(text)
        return parsed.isoformat() if parsed else None

    if kind in ("number", "money"):
        stripped = re.sub(r"(?i)^(rs\.?|pkr|rupees)\s*", "", text)
        stripped = re.sub(r"(?i)\s*(/-|only|rupees|pkr)$", "", stripped).strip()
        stripped = stripped.replace(",", "")
        if kind == "money" and re.fullmatch(r"\d+\.0{1,2}", stripped):
            stripped = stripped.split(".")[0]
        if not re.fullmatch(r"\d{1,12}", stripped):
            return None
        return str(int(stripped))

    limit = MAX_TEXTAREA_CHARS if kind == "textarea" else MAX_TEXT_CHARS
    if kind == "textarea":
        # Keep the user's line breaks in long text.
        lines = [" ".join(line.split()) for line in str(value).replace("\r\n", "\n").split("\n")]
        text = "\n".join(lines).strip()
    return text[:limit]


def clean_values(template: Template, values: dict[str, object]) -> tuple[dict[str, str], dict[str, str]]:
    """Normalise submitted values against a template.

    Returns (values, errors). Unknown keys are ignored. `errors` maps a field
    key to a short code (`invalid_cnic`, `invalid_date`, `invalid_number`);
    an invalid value is kept as typed so the form can show it with its error.
    """
    cleaned: dict[str, str] = {}
    errors: dict[str, str] = {}
    for item in template.fields:
        raw = values.get(item.key)
        if item.kind == "choice":
            # A choice always has a value: the user's pick if it is one of the
            # options, otherwise the template's default (R9.2).
            picked = _clean(raw)
            cleaned[item.key] = picked if item.option(picked) else item.default
            continue
        if raw is None:
            continue
        normalised = normalise(item.kind, raw)
        if normalised is None:
            cleaned[item.key] = _clean(raw)[:MAX_TEXT_CHARS]
            errors[item.key] = f"invalid_{'number' if item.kind == 'money' else item.kind}"
        elif normalised:
            cleaned[item.key] = normalised
    return cleaned, errors


def missing_required(template: Template, values: dict[str, str]) -> list[str]:
    """Keys of required fields that have no value, in form order."""
    return [item.key for item in template.fields if item.required and not values.get(item.key)]


def is_valid_for(field: Field, value: str) -> bool:
    return bool(normalise(field.kind, value))
