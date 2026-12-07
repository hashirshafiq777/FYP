"""Service agreement between a client and a freelancer or business."""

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
    witness_fields,
)
from app.agreements.risk_rules import Rule, number
from app.agreements.templates.base import WITNESS_SECTION
from app.agreements.templates.common_rules import witnesses_missing

SERVICE_AGREEMENT = Template(
    id="service_agreement",
    title="Service Agreement",
    title_ur="خدمات کا معاہدہ",
    description="For hiring a freelancer, contractor or company to do a piece of work.",
    description_ur="کسی فری لانسر، ٹھیکیدار یا کمپنی سے کام کروانے کے لیے۔",
    party_1="Client",
    party_1_ur="کلائنٹ",
    party_2="Service Provider",
    party_2_ur="خدمات فراہم کرنے والا",
    sections=(
        Section("agreement", "Agreement details", "معاہدے کی تفصیل"),
        Section("party_1", "Client", "کلائنٹ"),
        Section("party_2", "Service provider", "خدمات فراہم کرنے والا"),
        Section("work", "The work", "کام"),
        Section("money", "Fee and payment", "معاوضہ اور ادائیگی"),
        Section("terms", "Other terms", "دیگر شرائط"),
        WITNESS_SECTION,
    ),
    fields=(
        *agreement_fields(),
        *party_fields(
            "party_1", "party_1", name_label="Client's name (person or company)", name_label_ur="کلائنٹ کا نام (فرد یا کمپنی)", person=False
        ),
        *party_fields(
            "party_2",
            "party_2",
            name_label="Service provider's name (person or company)",
            name_label_ur="خدمات فراہم کرنے والے کا نام (فرد یا کمپنی)",
            person=False,
        ),
        Field("services_description", "Work to be done", "کیا کام کرنا ہے", "work", kind="textarea"),
        Field("deliverables", "What will be handed over", "کیا چیزیں حوالے کی جائیں گی", "work", kind="textarea", required=False),
        Field("start_date", "Work starts on", "کام شروع ہونے کی تاریخ", "work", kind="date"),
        Field("end_date", "Work to be finished by", "کام مکمل ہونے کی تاریخ", "work", kind="date", required=False),
        Field("amount", "Total fee (Rs.)", "کل معاوضہ (روپے)", "money", kind="money"),
        Field(
            "payment_terms",
            "How the fee is paid",
            "معاوضہ کیسے ادا ہوگا",
            "money",
            kind="textarea",
            hint="For example: 50% in advance and 50% on completion",
            hint_ur="مثلاً: 50 فیصد پیشگی اور 50 فیصد کام مکمل ہونے پر",
        ),
        Field("notice_period_days", "Notice to end the agreement (days)", "معاہدہ ختم کرنے کا نوٹس (دن)", "terms", kind="number"),
        special_terms_field("terms"),
        *witness_fields(),
    ),
    preamble=(
        "This Service Agreement is made at {agreement_place} on {agreement_date} between "
        + party_description("party_1", person=False)
        + ' (the "Client"), and '
        + party_description("party_2", person=False)
        + ' (the "Service Provider").'
    ),
    clauses=(
        Clause("Services", "The Service Provider shall carry out the following work for the Client: {services_description}."),
        Clause("Deliverables", "The Service Provider shall hand over to the Client: {deliverables}.", requires=("deliverables",)),
        Clause(
            "Timing",
            "The Service Provider shall start the work on {start_date}[[ and complete it by {end_date}]]. "
            "Each party shall tell the other promptly about anything likely to cause a delay.",
        ),
        Clause("Fee", "The Client shall pay the Service Provider a total fee of {amount} for the work."),
        Clause(
            "Payment",
            "The fee shall be paid as follows: {payment_terms}. The Service Provider shall give a "
            "receipt or invoice for every payment.",
        ),
        Clause(
            "Standard of work",
            "The Service Provider shall do the work with reasonable skill and care and shall correct, "
            "at no extra charge, any part that does not match what was agreed.",
        ),
        Clause(
            "Independent contractor",
            "The Service Provider works as an independent contractor and not as an employee of the "
            "Client, and is responsible for their own taxes.",
        ),
        Clause(
            "Confidentiality",
            "Each party shall keep the other's confidential information private and use it only for "
            "the purposes of this agreement.",
        ),
        Clause(
            "Ownership of the work",
            "Once the fee has been paid in full, the Client owns the finished work handed over under "
            "this agreement. The Service Provider keeps the right to their general tools, methods "
            "and know-how.",
        ),
        Clause(
            "Ending the agreement",
            "Either party may end this agreement by giving the other {notice_period_days} days' "
            "written notice. The Client shall pay for the work properly done up to the end date.",
        ),
        SPECIAL_TERMS,
        ENTIRE_AGREEMENT,
        GOVERNING_LAW,
    ),
    party_1_terms=(
        'Pay the Service Provider a total fee of {amount}.',
        'Pay for work properly done up to the end date if the agreement is ended early.',
    ),
    party_2_terms=(
        'Carry out the agreed work with reasonable skill and care, starting on {start_date}.',
        'Correct, at no extra charge, any part of the work that does not match what was agreed.',
        "Keep the Client's confidential information private.",
    ),
    rules=(
        Rule(
            id='no_completion_date',
            severity='low',
            protects='party_1',
            when=lambda v: not v.get("end_date"),
            title='No completion date is set',
            title_ur='کام مکمل ہونے کی کوئی تاریخ مقرر نہیں',
            detail='Without a date there is no point at which the work is late, so delay is hard to act on.',
            detail_ur='تاریخ کے بغیر یہ طے نہیں ہوتا کہ کام کب تاخیر کا شکار ہے، اس لیے تاخیر پر کارروائی مشکل ہے۔',
            advice='Enter the date by which the work must be finished.',
            advice_ur='وہ تاریخ درج کریں جب تک کام مکمل ہونا ضروری ہے۔',
            fields=('end_date',),
        ),
        witnesses_missing(),
    ),
)
