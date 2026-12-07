"""Rent agreement for a house, flat, portion or shop."""

from __future__ import annotations

from app.agreements.templates.base import (
    ENTIRE_AGREEMENT,
    GOVERNING_LAW,
    SPECIAL_TERMS,
    Clause,
    Field,
    Section,
    Template,
    agreement_fields,
    party_description,
    party_fields,
    special_terms_field,
)

RENT_AGREEMENT = Template(
    id="rent_agreement",
    title="Rent Agreement",
    title_ur="کرایہ نامہ",
    description="For renting out a house, flat, portion or shop.",
    description_ur="مکان، فلیٹ، پورشن یا دکان کرائے پر دینے کے لیے۔",
    party_1="Landlord",
    party_1_ur="مالک مکان",
    party_2="Tenant",
    party_2_ur="کرایہ دار",
    sections=(
        Section("agreement", "Agreement details", "معاہدے کی تفصیل"),
        Section("party_1", "Landlord", "مالک مکان"),
        Section("party_2", "Tenant", "کرایہ دار"),
        Section("property", "Property", "جائیداد"),
        Section("money", "Rent and deposit", "کرایہ اور ڈپازٹ"),
        Section("terms", "Period and other terms", "مدت اور دیگر شرائط"),
    ),
    fields=(
        *agreement_fields(),
        *party_fields("party_1", "party_1", name_label="Landlord's full name", name_label_ur="مالک مکان کا پورا نام"),
        *party_fields("party_2", "party_2", name_label="Tenant's full name", name_label_ur="کرایہ دار کا پورا نام"),
        Field("property_address", "Address of the property", "جائیداد کا پتہ", "property", kind="textarea"),
        Field(
            "property_description",
            "Description of the property",
            "جائیداد کی تفصیل",
            "property",
            required=False,
            hint="For example: ground floor portion with 3 rooms",
            hint_ur="مثلاً: گراؤنڈ فلور کا پورشن، 3 کمرے",
        ),
        Field(
            "purpose",
            "Use of the property",
            "جائیداد کا استعمال",
            "property",
            hint="residential or commercial",
            hint_ur="رہائشی یا کاروباری",
        ),
        Field("monthly_rent", "Monthly rent (Rs.)", "ماہانہ کرایہ (روپے)", "money", kind="money"),
        Field(
            "rent_due_day",
            "Rent is due by this day of each month",
            "ہر ماہ کرایہ اس تاریخ تک دینا ہے",
            "money",
            kind="number",
            hint="A day from 1 to 28, for example 5",
            hint_ur="1 سے 28 تک کوئی تاریخ، مثلاً 5",
        ),
        Field("security_deposit", "Security deposit (Rs.)", "سیکیورٹی ڈپازٹ (روپے)", "money", kind="money", required=False),
        Field(
            "annual_increase_percent",
            "Yearly rent increase (%)",
            "سالانہ کرائے میں اضافہ (فیصد)",
            "money",
            kind="number",
            required=False,
        ),
        Field("start_date", "Tenancy starts on", "کرایہ داری شروع ہونے کی تاریخ", "terms", kind="date"),
        Field("term_months", "Length of tenancy (months)", "کرایہ داری کی مدت (ماہ)", "terms", kind="number"),
        Field(
            "notice_period_days",
            "Notice to end the agreement (days)",
            "معاہدہ ختم کرنے کا نوٹس (دن)",
            "terms",
            kind="number",
        ),
        special_terms_field("terms"),
    ),
    preamble=(
        "This Rent Agreement is made at {agreement_place} on {agreement_date} between "
        + party_description("party_1")
        + ' (the "Landlord"), and '
        + party_description("party_2")
        + ' (the "Tenant").'
    ),
    clauses=(
        Clause(
            "Premises",
            "The Landlord lets, and the Tenant takes on rent, the property located at "
            '{property_address}[[, described as {property_description}]] (the "Premises").',
        ),
        Clause(
            "Period of tenancy",
            "The tenancy is for {term_months} months, starting on {start_date}. It may be renewed "
            "by written agreement of both parties.",
        ),
        Clause(
            "Rent",
            "The Tenant shall pay a monthly rent of {monthly_rent} in advance, on or before day "
            "{rent_due_day} of each month. The Landlord shall give a signed receipt for every payment.",
        ),
        Clause(
            "Security deposit",
            "The Tenant has paid the Landlord {security_deposit} as a security deposit. The Landlord "
            "shall return it within 30 days of the Tenant handing back the Premises, after deducting "
            "only unpaid rent, unpaid utility bills and the cost of repairing damage beyond normal "
            "wear and tear, and shall give the Tenant a written account of any deduction.",
            requires=("security_deposit",),
        ),
        Clause(
            "Rent increase",
            "If the tenancy is renewed, the rent may be increased by not more than "
            "{annual_increase_percent} percent for each year.",
            requires=("annual_increase_percent",),
        ),
        Clause(
            "Use of the Premises",
            "The Premises shall be used only for {purpose} purposes. The Tenant shall not use them "
            "for any unlawful purpose or in a way that causes a nuisance to neighbours.",
        ),
        Clause(
            "Utility bills",
            "The Tenant shall pay the electricity, gas, water and other utility charges for the "
            "period of the tenancy and shall hand over the paid bills when leaving.",
        ),
        Clause(
            "Repairs",
            "The Tenant shall keep the Premises clean and in good condition and shall carry out "
            "minor day-to-day repairs. The Landlord is responsible for major and structural repairs "
            "that are not caused by the Tenant.",
        ),
        Clause(
            "Sub-letting and alterations",
            "The Tenant shall not sub-let the Premises or any part of them, or make structural "
            "changes, without the Landlord's written consent.",
        ),
        Clause(
            "Inspection",
            "The Landlord may inspect the Premises at a reasonable hour after giving the Tenant "
            "reasonable notice in advance.",
        ),
        Clause(
            "Ending the agreement",
            "Either party may end this agreement by giving the other {notice_period_days} days' "
            "written notice. On the last day the Tenant shall hand back vacant possession of the "
            "Premises in the condition in which they were received, normal wear and tear excepted.",
        ),
        SPECIAL_TERMS,
        ENTIRE_AGREEMENT,
        GOVERNING_LAW,
    ),
)
