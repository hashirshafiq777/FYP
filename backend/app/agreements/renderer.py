"""Template + values -> the agreement as structured text (design section 7).

Pure string substitution: the same input always gives the same agreement, and
no model is involved (R7.2). The frontend preview and both export formats are
built from the structure returned here, so they cannot disagree (R6.2).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date

from app.agreements.templates.base import Template

BLANK = "__________"

NOTICE = (
    "This document is a draft prepared with LegalDocReader from a standard template and the "
    "details entered by the user. It is not legal advice. Have it reviewed by an advocate, and "
    "executed on stamp paper of the proper value where the law requires, before signing."
)

_PLACEHOLDER = re.compile(r"\{([a-z0-9_]+)\}")
_OPTIONAL = re.compile(r"\[\[(.*?)\]\]", re.DOTALL)


@dataclass
class RenderedClause:
    number: int
    heading: str
    text: str


@dataclass
class Signature:
    role: str  # "Landlord", "Witness 1" ...
    name: str  # "" for a blank line to be filled by hand


@dataclass
class RenderedAgreement:
    title: str
    preamble: str
    clauses: list[RenderedClause] = field(default_factory=list)
    closing: str = ""
    signatures: list[Signature] = field(default_factory=list)
    notice: str = NOTICE
    # Keys of required fields that are still empty (shown as blanks in the text).
    missing: list[str] = field(default_factory=list)


def format_value(kind: str, value: str) -> str:
    """How a stored value reads inside the agreement."""
    if not value:
        return ""
    if kind == "date":
        try:
            parsed = date.fromisoformat(value)
        except ValueError:
            return value
        return f"{parsed.day} {parsed.strftime('%B %Y')}"
    if kind == "money":
        return f"Rs. {int(value):,}" if value.isdigit() else value
    # A value sits inside a sentence of the template, so its own closing
    # punctuation is dropped: "…Karachi. (the Premises)" would read wrongly.
    return " ".join(value.split()).rstrip(" .,;:")


def _fill(text: str, template: Template, values: dict[str, str]) -> str:
    """Substitute placeholders. `[[ ... ]]` phrases vanish when a value inside is empty."""

    def shown(key: str) -> str:
        item = template.field(key)
        return format_value(item.kind if item else "text", values.get(key, ""))

    def optional(match: re.Match[str]) -> str:
        phrase = match.group(1)
        keys = _PLACEHOLDER.findall(phrase)
        if any(not values.get(key) for key in keys):
            return ""
        return _PLACEHOLDER.sub(lambda m: shown(m.group(1)), phrase)

    text = _OPTIONAL.sub(optional, text)
    text = _PLACEHOLDER.sub(lambda m: shown(m.group(1)) or BLANK, text)
    # A value that already ends its sentence must not produce "..".
    return re.sub(r"\.{2,}(?=\s|$)", ".", text)


def render(template: Template, values: dict[str, str]) -> RenderedAgreement:
    clauses: list[RenderedClause] = []
    for clause in template.clauses:
        # A clause about an optional value is dropped when that value is absent...
        if any(not values.get(key) for key in clause.requires):
            continue
        # ...and numbers are given afterwards, so they run 1, 2, 3 with no gaps (R4.3).
        clauses.append(
            RenderedClause(number=len(clauses) + 1, heading=clause.heading, text=_fill(clause.body, template, values))
        )

    return RenderedAgreement(
        title=template.title.upper(),
        preamble=_fill(template.preamble, template, values),
        clauses=clauses,
        closing=template.closing,
        signatures=[
            Signature(role=template.party_1, name=values.get(template.signatory_1, "")),
            Signature(role=template.party_2, name=values.get(template.signatory_2, "")),
            Signature(role="Witness 1", name=""),
            Signature(role="Witness 2", name=""),
        ],
        missing=[item.key for item in template.fields if item.required and not values.get(item.key)],
    )


def default_title(template: Template, values: dict[str, str]) -> str:
    """A list title such as "Rent Agreement - Ali Raza and Bilal Ahmed"."""
    names = [values.get(template.signatory_1, ""), values.get(template.signatory_2, "")]
    names = [name for name in names if name]
    return f"{template.title} - {' and '.join(names)}" if names else template.title
