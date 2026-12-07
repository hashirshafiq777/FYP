"""Building blocks of an agreement template (design section 3).

A template is plain data: which fields the form asks for and which clauses the
agreement contains. Nothing here talks to a database, a model or the network.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Literal

FieldKind = Literal["text", "textarea", "date", "number", "money", "cnic"]
Party = Literal["party_1", "party_2"]

_PLACEHOLDER = re.compile(r"\{([a-z0-9_]+)\}")


@dataclass(frozen=True)
class Section:
    """A group of fields on the form, e.g. "Landlord"."""

    key: str
    title: str
    title_ur: str


@dataclass(frozen=True)
class Field:
    """One question on the form.

    `party` + `source` drive auto-fill: "the `full_name` field of whichever
    document the user chose for `party_2`" needs no per-template code.
    """

    key: str
    label: str
    label_ur: str
    section: str
    kind: FieldKind = "text"
    required: bool = True
    # Which party this field describes, if any.
    party: Party | None = None
    # The uploaded document's field key that fills it (see app/ai/fields.py).
    source: str | None = None
    hint: str = ""
    hint_ur: str = ""


@dataclass(frozen=True)
class Clause:
    """One numbered clause. `body` uses `{field_key}` placeholders.

    `requires` lists optional fields this clause is about; if any of them is
    empty the whole clause is left out of the agreement.
    """

    heading: str
    body: str
    requires: tuple[str, ...] = ()


@dataclass(frozen=True)
class Template:
    id: str
    title: str
    title_ur: str
    description: str
    description_ur: str
    # What the two parties are called in this agreement.
    party_1: str
    party_1_ur: str
    party_2: str
    party_2_ur: str
    sections: tuple[Section, ...]
    fields: tuple[Field, ...]
    preamble: str
    clauses: tuple[Clause, ...]
    closing: str = (
        "IN WITNESS WHEREOF, the parties have signed this agreement on the date first written "
        "above, in the presence of the witnesses named below."
    )
    # Field keys whose values name the two signatories.
    signatory_1: str = "party_1_name"
    signatory_2: str = "party_2_name"
    _by_key: dict[str, Field] = field(default_factory=dict, compare=False, repr=False)

    def __post_init__(self) -> None:
        object.__setattr__(self, "_by_key", {item.key: item for item in self.fields})

    def field(self, key: str) -> Field | None:
        return self._by_key.get(key)

    @property
    def field_keys(self) -> set[str]:
        return set(self._by_key)

    def placeholders(self) -> set[str]:
        """Every `{key}` used anywhere in the text of the agreement."""
        text = " ".join([self.preamble, *(clause.body for clause in self.clauses)])
        return set(_PLACEHOLDER.findall(text))


# ------------------------------------------------------------ shared pieces
# The two parties are described the same way in every agreement, so the fields
# are built once. `source` names match the keys Module 3 stores for a document.


def party_fields(
    party: Party,
    section: str,
    *,
    name_label: str,
    name_label_ur: str,
    person: bool = True,
) -> tuple[Field, ...]:
    """Fields describing one party.

    `person=True` is an individual (father's name asked, CNIC required).
    `person=False` may be a company, so the father's name is not asked and the
    CNIC / registration number is optional.
    """
    prefix = party  # "party_1" / "party_2"
    fields: list[Field] = [
        Field(f"{prefix}_name", name_label, name_label_ur, section, party=party, source="full_name"),
    ]
    if person:
        fields.append(
            Field(
                f"{prefix}_father_name",
                "Father's / husband's name",
                "والد / شوہر کا نام",
                section,
                required=False,
                party=party,
                source="father_name",
            )
        )
    fields.append(
        Field(
            f"{prefix}_cnic",
            "CNIC number",
            "شناختی کارڈ نمبر",
            section,
            kind="cnic",
            required=person,
            party=party,
            source="cnic_number",
            hint="Format: 12345-1234567-1",
            hint_ur="طریقہ: 12345-1234567-1",
        )
    )
    fields.append(
        Field(
            f"{prefix}_address",
            "Address",
            "پتہ",
            section,
            kind="textarea",
            party=party,
            source="current_address",
        )
    )
    return tuple(fields)


def party_description(party: Party, *, person: bool = True) -> str:
    """"Ali Raza, son/daughter/wife of Ahmed Khan, holding CNIC No. ..., resident of ..."

    Optional values are wrapped in `[[ ... ]]`: the renderer removes the whole
    bracketed phrase when the value inside it is empty.
    """
    if person:
        return (
            f"{{{party}_name}}[[, son/daughter/wife of {{{party}_father_name}}]], "
            f"holding CNIC No. {{{party}_cnic}}, resident of {{{party}_address}}"
        )
    return f"{{{party}_name}}[[, CNIC No. {{{party}_cnic}}]], having its address at {{{party}_address}}"


GOVERNING_LAW = Clause(
    "Governing law and disputes",
    "This agreement is governed by the laws of Pakistan. The parties shall first try to settle "
    "any dispute by discussion in good faith. If that fails, the courts at {agreement_place} "
    "shall have jurisdiction.",
)

ENTIRE_AGREEMENT = Clause(
    "Entire agreement and changes",
    "This document is the whole agreement between the parties on its subject. It may be changed "
    "only in writing signed by both parties.",
)

SPECIAL_TERMS = Clause("Special terms", "{special_terms}.", requires=("special_terms",))


def agreement_fields(section: str = "agreement") -> tuple[Field, ...]:
    """Date and place of signing: asked by every template."""
    return (
        Field("agreement_date", "Date of agreement", "معاہدے کی تاریخ", section, kind="date"),
        Field(
            "agreement_place",
            "City where it is signed",
            "شہر جہاں دستخط ہوں گے",
            section,
            hint="For example: Karachi",
            hint_ur="مثلاً: کراچی",
        ),
    )


def special_terms_field(section: str) -> Field:
    return Field(
        "special_terms",
        "Any other terms agreed",
        "کوئی اور طے شدہ شرائط",
        section,
        kind="textarea",
        required=False,
        hint="Optional. Written into the agreement exactly as typed.",
        hint_ur="اختیاری۔ معاہدے میں بالکل ویسے ہی لکھی جائیں گی۔",
    )
