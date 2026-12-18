"""Spec tasks T1, T3, T4: templates are well formed, values are validated, text is rendered.

Pure functions: no database, no server, no model.
"""

from __future__ import annotations

import pytest

from app.agreements import renderer, validation
from app.agreements.templates import all_templates, get_template

RENT_VALUES = {
    "agreement_date": "2026-01-01",
    "agreement_place": "Karachi",
    "party_1_name": "Ali Raza",
    "party_1_cnic": "42101-1111111-1",
    "party_1_address": "House 1, Block 2, Karachi",
    "party_2_name": "Bilal Ahmed",
    "party_2_father_name": "Ahmed Khan",
    "party_2_cnic": "42201-2222222-3",
    "party_2_address": "Flat 2, Clifton, Karachi",
    "property_address": "House 12, Block 5, Gulshan-e-Iqbal, Karachi.",
    "purpose": "residential",
    "monthly_rent": "45000",
    "rent_due_day": "5",
    "start_date": "2026-01-01",
    "term_months": "11",
    "notice_period_days": "30",
}


# ----------------------------------------------------------- T1: templates (R1, R2.1, R2.2)


def test_the_phase_one_templates_are_offered() -> None:
    ids = {template.id for template in all_templates()}
    assert {"rent_agreement", "employment_contract", "service_agreement", "non_disclosure_agreement"} <= ids
    assert get_template("spaceship_lease") is None


@pytest.mark.parametrize("template", all_templates(), ids=lambda t: t.id)
def test_every_template_is_well_formed(template) -> None:
    keys = [item.key for item in template.fields]
    assert len(keys) == len(set(keys)), "field keys must be unique"

    # Every {placeholder} in the text has a field that fills it...
    assert template.placeholders() <= template.field_keys
    # ...every clause dependency is a real, optional field...
    for clause in template.clauses:
        for key in clause.requires:
            assert template.field(key) is not None and not template.field(key).required
    # ...and every field belongs to a section and is labelled in both languages (R1.2, R2.2).
    sections = {section.key for section in template.sections}
    for item in template.fields:
        assert item.section in sections
        assert item.label.strip() and item.label_ur.strip()
    assert template.title_ur.strip() and template.description_ur.strip()
    # The two signatories are fields of the template.
    assert template.field(template.signatory_1) and template.field(template.signatory_2)


# --------------------------------------------------------- T3: validation (R2.3, R2.4)


@pytest.mark.parametrize(
    ("kind", "typed", "expected"),
    [
        ("cnic", "42101-1234567-1", "42101-1234567-1"),
        ("cnic", "4210112345671", "42101-1234567-1"),
        ("cnic", "42101 1234567 1", "42101-1234567-1"),
        ("cnic", "42101-123456-1", None),  # 12 digits
        ("cnic", "ABCDE-1234567-1", None),
        ("date", "2026-01-31", "2026-01-31"),
        ("date", "31.01.2026", "2026-01-31"),
        ("date", "31/01/2026", "2026-01-31"),
        ("date", "1st January 2026", "2026-01-01"),
        ("date", "January 1, 2026", "2026-01-01"),
        ("date", "31.02.2026", None),  # not a real date
        ("date", "soon", None),
        ("money", "Rs. 45,000", "45000"),
        ("money", "45,000/-", "45000"),
        ("money", "45000.00", "45000"),
        ("money", "forty five thousand", None),
        ("number", "11", "11"),
        ("number", "eleven", None),
        ("number", "-3", None),
        ("text", "  Ali   Raza ", "Ali Raza"),
        ("text", "", ""),
    ],
)
def test_normalise(kind: str, typed: str, expected: str | None) -> None:
    assert validation.normalise(kind, typed) == expected


def test_clean_values_reports_invalid_fields_and_ignores_unknown_keys() -> None:
    template = get_template("rent_agreement")
    values, errors = validation.clean_values(
        template,
        {**RENT_VALUES, "party_1_cnic": "12345", "start_date": "tomorrow", "term_months": "a year", "hacker": "x"},
    )
    assert errors == {"party_1_cnic": "invalid_cnic", "start_date": "invalid_date", "term_months": "invalid_number"}
    assert "hacker" not in values
    assert values["party_1_cnic"] == "12345"  # kept as typed, so the form can show it with its error
    assert values["monthly_rent"] == "45000"

    assert validation.missing_required(template, {}) [:2] == ["agreement_date", "agreement_place"]
    assert validation.missing_required(template, RENT_VALUES) == []


# ------------------------------------------------------------ T4: rendering (R4, R7)


def test_complete_rent_agreement_reads_correctly() -> None:
    rendered = renderer.render(get_template("rent_agreement"), RENT_VALUES)

    assert rendered.title == "RENT AGREEMENT"
    assert rendered.missing == []
    assert rendered.preamble == (
        "This Rent Agreement is made at Karachi on 1 January 2026 between Ali Raza, holding CNIC No. "
        "42101-1111111-1, resident of House 1, Block 2, Karachi (the \"Landlord\"), and Bilal Ahmed, "
        "son/daughter/wife of Ahmed Khan, holding CNIC No. 42201-2222222-3, resident of Flat 2, Clifton, "
        'Karachi (the "Tenant").'
    )
    text = " ".join(clause.text for clause in rendered.clauses)
    assert "a monthly rent of Rs. 45,000 in advance, on or before day 5 of each month" in text
    assert "for 11 months, starting on 1 January 2026" in text
    # The address's own full stop does not leak into the sentence.
    assert 'Gulshan-e-Iqbal, Karachi (the "Premises")' in text
    assert "{" not in text and "[[" not in text and "__" not in text

    assert [signature.label for signature in rendered.signatures] == [
        "Landlord",
        "Tenant",
        "Witness of the Landlord",
        "Witness of the Tenant",
    ]
    assert rendered.signatures[0].name == "Ali Raza" and rendered.signatures[2].name == ""
    assert "not legal advice" in rendered.notice  # R7.1


def test_optional_clauses_are_dropped_and_numbering_has_no_gaps() -> None:
    template = get_template("rent_agreement")
    without = renderer.render(template, RENT_VALUES)
    headings = [clause.heading for clause in without.clauses]
    assert "Security deposit" not in headings and "Rent increase" not in headings
    assert not any(heading.startswith("Special terms") for heading in headings)
    assert [clause.number for clause in without.clauses] == list(range(1, len(without.clauses) + 1))

    with_extras = renderer.render(
        template, {**RENT_VALUES, "security_deposit": "90000", "special_terms": "No pets are allowed."}
    )
    headings = [clause.heading for clause in with_extras.clauses]
    assert headings.index("Security deposit") == headings.index("Rent") + 1
    assert len(with_extras.clauses) == len(without.clauses) + 2
    assert [clause.number for clause in with_extras.clauses] == list(range(1, len(with_extras.clauses) + 1))
    deposit = next(clause for clause in with_extras.clauses if clause.heading == "Security deposit")
    assert "Rs. 90,000" in deposit.text
    special = next(clause for clause in with_extras.clauses if clause.heading.startswith("Special terms"))
    assert special.text == "No pets are allowed."  # one full stop, not two


def test_missing_required_values_show_as_blanks_and_optional_phrases_vanish() -> None:
    values = {key: value for key, value in RENT_VALUES.items() if key not in ("party_2_father_name", "monthly_rent")}
    rendered = renderer.render(get_template("rent_agreement"), values)

    assert rendered.missing == ["monthly_rent"]
    rent = next(clause for clause in rendered.clauses if clause.heading == "Rent")
    assert f"a monthly rent of {renderer.BLANK} in advance" in rent.text  # R4.2
    # No father's name: the whole "son/daughter/wife of" phrase goes, not just the name.
    assert "Bilal Ahmed, holding CNIC No." in rendered.preamble
    assert "son/daughter/wife of" not in rendered.preamble.split("Bilal Ahmed")[1]

    empty = renderer.render(get_template("non_disclosure_agreement"), {})
    assert renderer.BLANK in empty.preamble and len(empty.missing) >= 6


@pytest.mark.parametrize("template", all_templates(), ids=lambda t: t.id)
def test_every_template_renders_cleanly_when_fully_filled(template) -> None:
    samples = {"date": "2026-03-15", "number": "12", "money": "50000", "cnic": "42101-1234567-1"}
    values = {
        item.key: item.default if item.kind == "choice" else samples.get(item.kind, f"Sample {item.label}")
        for item in template.fields
    }
    rendered = renderer.render(template, values)

    assert rendered.missing == []
    assert len(rendered.clauses) == len(template.clauses)  # every optional clause is present
    whole = " ".join([rendered.preamble, *(clause.text for clause in rendered.clauses)])
    assert "{" not in whole and "}" not in whole and "[[" not in whole and renderer.BLANK not in whole
    assert renderer.default_title(template, values).startswith(template.title)
