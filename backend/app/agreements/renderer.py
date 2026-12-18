"""Template + values -> the agreement as structured text (design sections 7, 12, 13).

Pure string substitution: the same input always gives the same agreement, and
no model is involved (R7.2). The frontend preview and both export formats are
built from the structure returned here, so they cannot disagree (R6.2).

The same pass evaluates the template's risk rules, so the flags a user sees are
always the flags of the text beside them (R10.5).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date

from app.agreements import risk_rules
from app.agreements.risk_rules import RaisedFlag, RiskState
from app.agreements.templates.base import ENTIRE_AGREEMENT, Field, Template

BLANK = "__________"

NOTICE = (
    "This document is a draft prepared with LegalDocReader from a standard template and the "
    "details entered by the user. It is not legal advice. Have it reviewed by an advocate, and "
    "executed on stamp paper of the proper value where the law requires, before signing."
)

SIGNATURE_NOTICE = (
    "Signatures shown in this document are simple electronic signatures recorded by the LegalDocReader "
    "application. For registration or use in court, the printed copy should also be signed by hand on "
    "stamp paper in the presence of the witnesses."
)

_PLACEHOLDER = re.compile(r"\{([a-z0-9_]+)\}")
_OPTIONAL = re.compile(r"\[\[(.*?)\]\]", re.DOTALL)

SIGNING_ROLES = ("party_1", "party_2", "witness_1", "witness_2")


@dataclass
class RenderedClause:
    number: int
    heading: str
    text: str
    # Roles that sign directly under this clause (R11.2, R11.4).
    sign: list[str] = field(default_factory=list)


@dataclass
class Signature:
    role: str  # "party_1", "party_2", "witness_1", "witness_2"
    label: str  # "Landlord", "Witness of the Landlord" ...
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
    # Risk flags raised by the current values, and their overall state.
    flags: list[RaisedFlag] = field(default_factory=list)
    risk_state: RiskState = "clear"
    # What each party undertakes, for the consent screen (R12.1).
    party_1_terms: list[str] = field(default_factory=list)
    party_2_terms: list[str] = field(default_factory=list)


def format_value(item: Field | None, value: str) -> str:
    """How a stored value reads inside the agreement."""
    if not value:
        return ""
    kind = item.kind if item else "text"
    if kind == "choice" and item is not None:
        option = item.option(value)
        return option.label if option else ""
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
        return format_value(template.field(key), values.get(key, ""))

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


def party_label(template: Template, role: str) -> str:
    return {
        "party_1": template.party_1,
        "party_2": template.party_2,
        "witness_1": f"Witness of the {template.party_1}",
        "witness_2": f"Witness of the {template.party_2}",
    }.get(role, role)


def render(
    template: Template,
    values: dict[str, str],
    accepted: set[str] | frozenset[str] = frozenset(),
) -> RenderedAgreement:
    flags = risk_rules.evaluate(template, values, accepted)

    # A risk the protected party accepted knowingly is written into the agreement
    # as its own clause, signed by that party directly underneath (R11.2).
    acknowledgements = [
        (f"Acknowledgement by the {party_label(template, flag.rule.protects)}", flag.rule.acceptance, flag.rule.protects)
        for flag in flags
        if flag.status == "accepted"
    ]

    clauses: list[RenderedClause] = []

    def add(heading: str, text: str, sign: tuple[str, ...] = ()) -> None:
        # Numbers are given as clauses are kept, so they run 1, 2, 3 with no gaps (R4.3).
        clauses.append(RenderedClause(number=len(clauses) + 1, heading=heading, text=text, sign=list(sign)))

    for clause in template.clauses:
        if clause is ENTIRE_AGREEMENT:
            # Acknowledgements sit with the parties' own terms, before the boilerplate.
            for heading, text, role in acknowledgements:
                add(heading, text, (role,))
            acknowledgements = []
        # A clause about an optional value is dropped when that value is absent.
        if any(not values.get(key) for key in clause.requires):
            continue
        add(clause.heading, _fill(clause.body, template, values), clause.sign)
    for heading, text, role in acknowledgements:  # a template without the standard closing clauses
        add(heading, text, (role,))

    return RenderedAgreement(
        title=template.title.upper(),
        preamble=_fill(template.preamble, template, values),
        clauses=clauses,
        closing=template.closing,
        signatures=[
            Signature("party_1", template.party_1, values.get(template.signatory_1, "")),
            Signature("party_2", template.party_2, values.get(template.signatory_2, "")),
            Signature("witness_1", party_label(template, "witness_1"), values.get("witness_1_name", "")),
            Signature("witness_2", party_label(template, "witness_2"), values.get("witness_2_name", "")),
        ],
        missing=[item.key for item in template.fields if item.required and not values.get(item.key)],
        flags=flags,
        risk_state=risk_rules.state(flags),
        party_1_terms=[_fill(term, template, values) for term in template.party_1_terms],
        party_2_terms=[_fill(term, template, values) for term in template.party_2_terms],
    )


def default_title(template: Template, values: dict[str, str]) -> str:
    """A list title such as "Rent Agreement - Ali Raza and Bilal Ahmed"."""
    names = [values.get(template.signatory_1, ""), values.get(template.signatory_2, "")]
    names = [name for name in names if name]
    return f"{template.title} - {' and '.join(names)}" if names else template.title
