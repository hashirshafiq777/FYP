"""Non-disclosure agreement: one party shares confidential information with another."""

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

NON_DISCLOSURE_AGREEMENT = Template(
    id="non_disclosure_agreement",
    title="Non-Disclosure Agreement",
    title_ur="رازداری کا معاہدہ",
    description="For sharing confidential information that the other side must keep private.",
    description_ur="ایسی خفیہ معلومات دینے کے لیے جنہیں دوسرا فریق راز میں رکھے۔",
    party_1="Disclosing Party",
    party_1_ur="معلومات دینے والا فریق",
    party_2="Receiving Party",
    party_2_ur="معلومات لینے والا فریق",
    sections=(
        Section("agreement", "Agreement details", "معاہدے کی تفصیل"),
        Section("party_1", "Party giving the information", "معلومات دینے والا فریق"),
        Section("party_2", "Party receiving the information", "معلومات لینے والا فریق"),
        Section("terms", "What is covered", "کیا شامل ہے"),
        WITNESS_SECTION,
    ),
    fields=(
        *agreement_fields(),
        *party_fields(
            "party_1", "party_1", name_label="Name (person or company)", name_label_ur="نام (فرد یا کمپنی)", person=False
        ),
        *party_fields(
            "party_2", "party_2", name_label="Name (person or company)", name_label_ur="نام (فرد یا کمپنی)", person=False
        ),
        Field(
            "purpose",
            "Why the information is being shared",
            "معلومات کس مقصد کے لیے دی جا رہی ہیں",
            "terms",
            kind="textarea",
            hint="For example: to discuss a possible business partnership",
            hint_ur="مثلاً: ممکنہ کاروباری شراکت پر بات چیت کے لیے",
        ),
        Field(
            "confidentiality_years",
            "Keep it confidential for (years)",
            "کتنے سال راز میں رکھنا ہے",
            "terms",
            kind="number",
        ),
        special_terms_field("terms"),
        *witness_fields(),
    ),
    preamble=(
        "This Non-Disclosure Agreement is made at {agreement_place} on {agreement_date} between "
        + party_description("party_1", person=False)
        + ' (the "Disclosing Party"), and '
        + party_description("party_2", person=False)
        + ' (the "Receiving Party").'
    ),
    clauses=(
        Clause(
            "Purpose",
            "The Disclosing Party will share confidential information with the Receiving Party for "
            'this purpose only: {purpose} (the "Purpose").',
        ),
        Clause(
            "Confidential information",
            '"Confidential Information" means any information the Disclosing Party gives the '
            "Receiving Party, in any form, that is marked confidential or that a reasonable person "
            "would understand to be confidential, including business plans, financial details, "
            "customer data, designs and software.",
        ),
        Clause(
            "Duties of the Receiving Party",
            "The Receiving Party shall keep the Confidential Information secret, use it only for the "
            "Purpose, protect it with at least reasonable care, and share it only with those of its "
            "people who need it for the Purpose and are bound to keep it confidential.",
        ),
        Clause(
            "What is not confidential",
            "These duties do not apply to information that is or becomes public without a breach of "
            "this agreement, that the Receiving Party already lawfully knew, that it receives "
            "lawfully from someone else, or that it develops independently.",
        ),
        Clause(
            "Disclosure required by law",
            "If a court or authority lawfully orders the Receiving Party to disclose Confidential "
            "Information, it may do so, and shall tell the Disclosing Party first where the law allows.",
        ),
        Clause(
            "Return of information",
            "When the Disclosing Party asks in writing, the Receiving Party shall return or destroy "
            "all Confidential Information and copies of it.",
        ),
        Clause(
            "How long this lasts",
            "The Receiving Party's duties under this agreement continue for {confidentiality_years} "
            "years from the date of this agreement.",
        ),
        Clause(
            "No transfer of rights",
            "Nothing in this agreement gives the Receiving Party ownership of, or any licence to, "
            "the Confidential Information.",
        ),
        SPECIAL_TERMS,
        ENTIRE_AGREEMENT,
        GOVERNING_LAW,
    ),
    party_1_terms=(
        'Share confidential information only for the stated Purpose.',
    ),
    party_2_terms=(
        'Keep the confidential information secret and use it only for the Purpose.',
        'Return or destroy the information when asked in writing.',
        'Keep these duties for {confidentiality_years} years from the date of the agreement.',
    ),
    rules=(
        Rule(
            id='very_long_confidentiality',
            severity='low',
            protects='party_2',
            when=lambda v: (number(v, "confidentiality_years") or 0) > 5,
            title='The duty of confidentiality lasts more than five years',
            title_ur='رازداری کی ذمہ داری پانچ سال سے زیادہ ہے',
            detail='A very long period is a lasting burden on the party receiving the information.',
            detail_ur='بہت لمبی مدت معلومات لینے والے فریق پر دیرپا بوجھ ہے۔',
            advice='Two to five years is usual for most business information.',
            advice_ur='زیادہ تر کاروباری معلومات کے لیے دو سے پانچ سال عام مدت ہے۔',
            fields=('confidentiality_years',),
        ),
        witnesses_missing(),
    ),
)
