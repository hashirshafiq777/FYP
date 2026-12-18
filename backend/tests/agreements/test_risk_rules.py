"""Spec tasks T13 and T14: new templates, choice fields and the risk rules (R9, R10, R11).

Pure functions: no database, no server, no model.
"""

from __future__ import annotations

import pytest

from app.agreements import renderer, risk_rules, validation
from app.agreements.templates import all_templates, get_template

WITNESSES = {
    "witness_1_name": "Usman Tariq",
    "witness_1_cnic": "42101-3333333-3",
    "witness_2_name": "Kamran Akmal",
    "witness_2_cnic": "42101-4444444-5",
}

PROPERTY = {
    "agreement_date": "2026-12-08",
    "agreement_place": "Karachi",
    "party_1_name": "Ali Raza",
    "party_1_cnic": "42101-1111111-1",
    "party_1_address": "House 1, PECHS, Karachi",
    "party_2_name": "Bilal Ahmed",
    "party_2_cnic": "42201-2222222-3",
    "party_2_address": "Flat 2, Clifton, Karachi",
    "property_address": "Plot 45-B, Block 5, Gulshan-e-Iqbal, Karachi",
    "title_document": "registered sale deed No. 1234 dated 5 May 2015",
    "sale_price": "20000000",
    "advance_paid": "2000000",
    "balance_due_date": "2027-02-01",
    **WITNESSES,
}


def flags_for(template_id: str, values: dict[str, str], accepted: frozenset[str] = frozenset()) -> dict[str, risk_rules.RaisedFlag]:
    template = get_template(template_id)
    cleaned, errors = validation.clean_values(template, values)
    assert errors == {}, errors
    return {flag.rule.id: flag for flag in risk_rules.evaluate(template, cleaned, accepted)}


# ------------------------------------------------------------- T13: templates


def test_seven_agreement_types_are_offered() -> None:
    assert [template.id for template in all_templates()] == [
        "rent_agreement",
        "property_sale_agreement",
        "vehicle_sale_agreement",
        "loan_agreement",
        "employment_contract",
        "service_agreement",
        "non_disclosure_agreement",
    ]


@pytest.mark.parametrize("template", all_templates(), ids=lambda t: t.id)
def test_every_template_has_witnesses_terms_and_sound_rules(template) -> None:
    # R9.3: one witness per party.
    for key in ("witness_1_name", "witness_1_cnic", "witness_2_name", "witness_2_cnic"):
        assert template.field(key) is not None
    # R12.1: each party has its own list of terms.
    assert template.party_1_terms and template.party_2_terms

    ids = [rule.id for rule in template.rules]
    assert len(ids) == len(set(ids))
    assert "witnesses_missing" in ids
    for rule in template.rules:
        assert all(template.field(key) for key in rule.fields), rule.id
        # R10.3: every flag explains itself in both languages.
        for text in (rule.title, rule.title_ur, rule.detail, rule.detail_ur, rule.advice, rule.advice_ur, rule.basis, rule.basis_ur):
            assert text.strip(), rule.id
        # R10.4: a rule either rests on practice or names a real instrument, never a bare "section".
        assert rule.basis == risk_rules.PRACTICE or any(
            name in rule.basis for name in ("Act", "Ordinance", "Order", "practice")
        ), rule.id

    # A choice field offers only its options and always has a valid default (R9.2).
    for item in template.fields:
        if item.kind == "choice":
            assert len(item.options) >= 2 and item.option(item.default) is not None


def test_choice_fields_take_only_their_options_and_fall_back_to_the_default() -> None:
    template = get_template("property_sale_agreement")
    values, errors = validation.clean_values(template, {"stamp_duty_payer": "the_government", "payment_mode": "cash"})
    assert errors == {}
    assert values["stamp_duty_payer"] == "party_2"  # not an option: the default (the purchaser)
    assert values["payment_mode"] == "cash"
    assert values["possession_timing"] == "on_full_payment"  # never sent: the default

    rendered = renderer.render(template, {**PROPERTY, **values})
    costs = next(clause for clause in rendered.clauses if clause.heading == "Costs of transfer")
    # The agreement prints the party's name, not the stored value.
    assert "Stamp duty on the sale deed shall be paid by the Purchaser." in costs.text
    assert "party_2" not in costs.text


# ------------------------------------------------------------ T14: risk rules


def test_a_fair_property_sale_raises_nothing() -> None:
    assert flags_for("property_sale_agreement", PROPERTY) == {}
    rendered = renderer.render(get_template("property_sale_agreement"), validation.clean_values(get_template("property_sale_agreement"), PROPERTY)[0])
    assert rendered.risk_state == "clear" and rendered.flags == []


def test_charges_the_purchaser_normally_pays_put_on_the_seller_are_flagged() -> None:
    """R10.2, the example the feature was asked for."""
    flags = flags_for(
        "property_sale_agreement",
        {**PROPERTY, "stamp_duty_payer": "party_1", "registration_fee_payer": "party_1", "purchaser_tax_payer": "party_1"},
    )
    assert set(flags) == {"stamp_duty_on_seller", "transfer_fees_on_seller", "purchaser_tax_on_seller"}

    stamp = flags["stamp_duty_on_seller"]
    assert stamp.rule.protects == "party_1" and stamp.rule.severity == "medium"
    assert stamp.status == "open" and stamp.blocks
    assert "Stamp Act 1899, section 29(c)" in stamp.rule.basis
    assert "Seller" in stamp.rule.title and stamp.rule.question
    assert flags["purchaser_tax_on_seller"].rule.basis.startswith("Income Tax Ordinance 2001, section 236K")
    # No statute is claimed where the rule rests on practice.
    assert flags["transfer_fees_on_seller"].rule.basis.startswith("Common practice")


def test_risks_to_the_purchaser_and_dangerous_possession_are_flagged() -> None:
    flags = flags_for(
        "property_sale_agreement",
        {
            **PROPERTY,
            "seller_tax_payer": "party_2",
            "dues_payer": "party_2",
            "payment_mode": "cash",
            "possession_timing": "on_signing",
            "title_document": "",
        },
    )
    assert flags["seller_tax_on_purchaser"].rule.protects == "party_2"
    assert "section 236C" in flags["seller_tax_on_purchaser"].rule.basis
    assert flags["old_dues_on_purchaser"].rule.protects == "party_2"
    assert flags["payment_in_cash"].blocks
    # Possession before the full price is the one high risk here, and it protects the seller.
    assert flags["possession_before_full_payment"].rule.severity == "high"
    assert flags["possession_before_full_payment"].rule.protects == "party_1"
    # A low flag informs but does not block.
    assert flags["title_document_not_named"].rule.severity == "low" and not flags["title_document_not_named"].blocks

    # Most serious first.
    ordered = [flag.rule.severity for flag in risk_rules.evaluate(get_template("property_sale_agreement"), validation.clean_values(get_template("property_sale_agreement"), {**PROPERTY, "possession_timing": "on_signing", "title_document": ""})[0])]
    assert ordered == sorted(ordered, key=["high", "medium", "low"].index)


def test_large_advance_and_possession_rules_follow_the_numbers() -> None:
    assert "large_advance" in flags_for("property_sale_agreement", {**PROPERTY, "advance_paid": "12000000"})
    assert "large_advance" not in flags_for("property_sale_agreement", {**PROPERTY, "advance_paid": "10000000"})
    # Paid in full on signing: handing over possession is not a risk.
    assert "possession_before_full_payment" not in flags_for(
        "property_sale_agreement", {**PROPERTY, "advance_paid": "20000000", "possession_timing": "on_signing"}
    )


def test_accepting_a_risk_writes_a_signed_acknowledgement_into_the_agreement() -> None:
    template = get_template("property_sale_agreement")
    values, _ = validation.clean_values(template, {**PROPERTY, "stamp_duty_payer": "party_1", "special_terms": "The Seller shall leave the water tank in place"})

    open_ = renderer.render(template, values)
    assert open_.risk_state == "open"
    assert not any(clause.heading.startswith("Acknowledgement") for clause in open_.clauses)

    accepted = renderer.render(template, values, frozenset({"stamp_duty_on_seller"}))
    assert accepted.risk_state == "accepted"
    flag = accepted.flags[0]
    assert flag.status == "accepted" and not flag.blocks

    headings = [clause.heading for clause in accepted.clauses]
    ack = next(clause for clause in accepted.clauses if clause.heading == "Acknowledgement by the Seller")
    # R11.2: says the party knew, and is signed by that party alone, right under it.
    assert "of his own free will" in ack.text and "ordinarily borne by the purchaser" in ack.text
    assert ack.sign == ["party_1"]
    # It sits with the parties' own terms, before the boilerplate, and numbering has no gaps.
    assert headings.index("Acknowledgement by the Seller") == headings.index("Entire agreement and changes") - 1
    assert [clause.number for clause in accepted.clauses] == list(range(1, len(accepted.clauses) + 1))

    # R11.4: a term added by the parties is signed by both, under the clause.
    special = next(clause for clause in accepted.clauses if clause.heading.startswith("Special terms"))
    assert special.sign == ["party_1", "party_2"]


def test_a_flag_that_cannot_be_accepted_stays_open_and_missing_witnesses_block() -> None:
    no_witness = {key: value for key, value in PROPERTY.items() if not key.startswith("witness")}
    flags = flags_for("property_sale_agreement", no_witness, frozenset({"witnesses_missing"}))
    missing = flags["witnesses_missing"]
    # "Accepting" it changes nothing: it has no acceptance text, so it must be fixed.
    assert missing.status == "open" and missing.blocks
    assert "Qanun-e-Shahadat Order 1984, Article 17(2)(a)" in missing.rule.basis


@pytest.mark.parametrize(
    ("template_id", "values", "expected"),
    [
        ("rent_agreement", {"monthly_rent": "45000", "security_deposit": "200000"}, "deposit_over_three_months"),
        ("rent_agreement", {"annual_increase_percent": "15"}, "rent_increase_over_ten_percent"),
        ("rent_agreement", {"notice_period_days": "7"}, "short_notice"),
        ("rent_agreement", {"rent_due_day": "31"}, "rent_day_invalid"),
        ("employment_contract", {"probation_months": "6"}, "probation_over_three_months"),
        ("employment_contract", {"notice_period_days": "7"}, "notice_under_one_month"),
        ("employment_contract", {"annual_leave_days": "7"}, "leave_under_fourteen_days"),
        ("employment_contract", {"salary_pay_day": "20"}, "salary_paid_late"),
        ("vehicle_sale_agreement", {"sale_price": "3000000", "advance_paid": "500000", "delivery_timing": "on_signing"}, "delivery_before_full_payment"),
        ("vehicle_sale_agreement", {"transfer_days": "90"}, "slow_transfer"),
        ("vehicle_sale_agreement", {"transfer_fee_payer": "party_1"}, "transfer_fee_on_seller"),
        ("loan_agreement", {"disbursement_mode": "cash"}, "loan_given_in_cash"),
        ("loan_agreement", {"loan_amount": "800000"}, "large_loan_without_security"),
        ("loan_agreement", {"loan_date": "2026-12-08", "repayment_date": "2026-12-01"}, "repayment_date_not_after_loan"),
        ("service_agreement", {}, "no_completion_date"),
        ("non_disclosure_agreement", {"confidentiality_years": "10"}, "very_long_confidentiality"),
    ],
)
def test_each_template_flags_its_own_risks(template_id: str, values: dict[str, str], expected: str) -> None:
    assert expected in flags_for(template_id, {**WITNESSES, **values})


@pytest.mark.parametrize(
    ("template_id", "values", "absent"),
    [
        ("rent_agreement", {"monthly_rent": "45000", "security_deposit": "90000", "annual_increase_percent": "10", "notice_period_days": "30", "rent_due_day": "5"}, {"deposit_over_three_months", "rent_increase_over_ten_percent", "short_notice", "rent_day_invalid"}),
        ("employment_contract", {"probation_months": "3", "notice_period_days": "30", "annual_leave_days": "14", "salary_pay_day": "5"}, {"probation_over_three_months", "notice_under_one_month", "leave_under_fourteen_days", "salary_paid_late"}),
        ("vehicle_sale_agreement", {"transfer_days": "30", "sale_price": "3000000", "delivery_timing": "on_signing"}, {"slow_transfer", "delivery_before_full_payment"}),
        ("loan_agreement", {"loan_amount": "800000", "guarantor_name": "Usman Tariq", "loan_date": "2026-12-08", "repayment_date": "2027-06-08"}, {"large_loan_without_security", "repayment_date_not_after_loan", "loan_given_in_cash"}),
    ],
)
def test_fair_terms_are_not_flagged(template_id: str, values: dict[str, str], absent: set[str]) -> None:
    assert not absent & set(flags_for(template_id, {**WITNESSES, **values}))


def test_party_terms_are_rendered_from_the_same_values_as_the_agreement() -> None:
    template = get_template("property_sale_agreement")
    values, _ = validation.clean_values(template, PROPERTY)
    rendered = renderer.render(template, values)

    assert any("for Rs. 20,000,000" in term for term in rendered.party_1_terms)
    assert any("on or before 1 February 2027" in term and "by pay order" in term for term in rendered.party_2_terms)
    assert all("{" not in term for term in [*rendered.party_1_terms, *rendered.party_2_terms])
    # The four signing lines: the two parties and one witness for each.
    assert [(s.role, s.label, s.name) for s in rendered.signatures] == [
        ("party_1", "Seller", "Ali Raza"),
        ("party_2", "Purchaser", "Bilal Ahmed"),
        ("witness_1", "Witness of the Seller", "Usman Tariq"),
        ("witness_2", "Witness of the Purchaser", "Kamran Akmal"),
    ]
