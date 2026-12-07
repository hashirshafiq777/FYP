"""Personal loan between two people, repaid without interest (qarz)."""

from __future__ import annotations

from datetime import date

from app.agreements.risk_rules import Rule, number
from app.agreements.templates.base import (
    ENTIRE_AGREEMENT,
    GOVERNING_LAW,
    SPECIAL_TERMS,
    WITNESS_SECTION,
    Clause,
    Field,
    Option,
    Section,
    Template,
    agreement_fields,
    party_description,
    party_fields,
    special_terms_field,
    witness_fields,
)
from app.agreements.templates.common_rules import witnesses_missing

LARGE_LOAN = 500_000


def _repayment_not_after_loan(values: dict[str, str]) -> bool:
    given, due = values.get("loan_date"), values.get("repayment_date")
    return bool(given and due) and date.fromisoformat(due) <= date.fromisoformat(given)


def _unsecured_large_loan(values: dict[str, str]) -> bool:
    amount = number(values, "loan_amount")
    return bool(amount and amount >= LARGE_LOAN and not values.get("security_description") and not values.get("guarantor_name"))


LOAN_AGREEMENT = Template(
    id="loan_agreement",
    title="Loan Agreement",
    title_ur="قرض کا معاہدہ",
    description="For lending money to a person, interest-free: amount, repayment date, security and guarantor.",
    description_ur="کسی کو بلا سود قرض دینے کے لیے: رقم، واپسی کی تاریخ، ضمانت اور ضامن۔",
    party_1="Lender",
    party_1_ur="قرض دینے والا",
    party_2="Borrower",
    party_2_ur="قرض لینے والا",
    sections=(
        Section("agreement", "Agreement details", "معاہدے کی تفصیل"),
        Section("party_1", "Lender", "قرض دینے والا"),
        Section("party_2", "Borrower", "قرض لینے والا"),
        Section("money", "Loan and repayment", "قرض اور واپسی"),
        Section("terms", "Security and other terms", "ضمانت اور دیگر شرائط"),
        WITNESS_SECTION,
    ),
    fields=(
        *agreement_fields(),
        *party_fields("party_1", "party_1", name_label="Lender's full name", name_label_ur="قرض دینے والے کا پورا نام"),
        *party_fields("party_2", "party_2", name_label="Borrower's full name", name_label_ur="قرض لینے والے کا پورا نام"),
        Field("loan_amount", "Amount of the loan (Rs.)", "قرض کی رقم (روپے)", "money", kind="money"),
        Field("loan_date", "Date the money is given", "رقم دینے کی تاریخ", "money", kind="date"),
        Field(
            "disbursement_mode",
            "How the money is given",
            "رقم کس طرح دی جا رہی ہے",
            "money",
            kind="choice",
            options=(
                Option("bank", "by cheque or bank transfer", "چیک یا بینک ٹرانسفر سے"),
                Option("cash", "in cash", "نقد"),
            ),
            default="bank",
        ),
        Field("repayment_date", "To be repaid in full by", "مکمل واپسی کی آخری تاریخ", "money", kind="date"),
        Field("installment_amount", "Monthly instalment (Rs.)", "ماہانہ قسط (روپے)", "money", kind="money", required=False),
        Field(
            "installment_day",
            "Instalment is due by this day of each month",
            "ہر ماہ قسط اس تاریخ تک دینی ہے",
            "money",
            kind="number",
            required=False,
        ),
        Field(
            "security_description",
            "Security given by the Borrower",
            "قرض لینے والے کی دی گئی ضمانت",
            "terms",
            kind="textarea",
            required=False,
            hint="For example: a post-dated cheque No. ... of ... Bank, or the papers of a vehicle",
            hint_ur="مثلاً: ... بینک کا پوسٹ ڈیٹڈ چیک نمبر ...، یا کسی گاڑی کے کاغذات",
        ),
        Field("guarantor_name", "Guarantor's full name", "ضامن کا پورا نام", "terms", required=False),
        Field("guarantor_cnic", "Guarantor's CNIC number", "ضامن کا شناختی کارڈ نمبر", "terms", kind="cnic", required=False),
        special_terms_field("terms"),
        *witness_fields(),
    ),
    preamble=(
        "This Loan Agreement is made at {agreement_place} on {agreement_date} between "
        + party_description("party_1")
        + ' (the "Lender"), and '
        + party_description("party_2")
        + ' (the "Borrower").'
    ),
    clauses=(
        Clause(
            "Loan",
            "The Lender has lent the Borrower {loan_amount} on {loan_date}, paid {disbursement_mode}. The "
            "Borrower acknowledges that he has received this amount in full.",
        ),
        Clause("No interest", "This is an interest-free loan. The Borrower shall repay only the amount borrowed."),
        Clause("Repayment", "The Borrower shall repay the loan in full on or before {repayment_date}."),
        Clause(
            "Instalments",
            "Until then the Borrower shall pay {installment_amount} on or before day {installment_day} of each "
            "month towards the loan, and shall pay any remaining balance on the repayment date.",
            requires=("installment_amount", "installment_day"),
        ),
        Clause(
            "Receipts and early repayment",
            "The Lender shall give a signed receipt for every amount repaid. The Borrower may repay all or part "
            "of the loan early without any charge.",
        ),
        Clause(
            "Security",
            "As security for repayment the Borrower has given the Lender: {security_description}. The Lender "
            "shall return the security as soon as the loan has been repaid in full.",
            requires=("security_description",),
        ),
        Clause(
            "Guarantor",
            "{guarantor_name}[[, CNIC No. {guarantor_cnic}]], guarantees the repayment of this loan and shall "
            "pay the Lender any amount that the Borrower fails to pay when due.",
            requires=("guarantor_name",),
        ),
        Clause(
            "If the loan is not repaid",
            "If the Borrower does not repay the loan by the repayment date, the Lender may recover the unpaid "
            "amount, and the reasonable costs of recovery, through the courts.",
        ),
        SPECIAL_TERMS,
        ENTIRE_AGREEMENT,
        GOVERNING_LAW,
    ),
    party_1_terms=(
        "Lend {loan_amount} to the Borrower, {disbursement_mode}, without interest.",
        "Give a signed receipt for every repayment.",
        "Return any security as soon as the loan is repaid in full.",
    ),
    party_2_terms=(
        "Repay {loan_amount} in full on or before {repayment_date}.",
        "Pay the reasonable costs of recovery if the loan has to be recovered through the courts.",
    ),
    rules=(
        Rule(
            id="repayment_date_not_after_loan",
            severity="high",
            protects="party_2",
            when=_repayment_not_after_loan,
            title="The repayment date is not after the date of the loan",
            title_ur="واپسی کی تاریخ قرض کی تاریخ کے بعد نہیں",
            detail="As written, the loan is already overdue on the day it is given. This is almost certainly a mistake in the dates.",
            detail_ur="جس طرح لکھا ہے، قرض دینے کے دن ہی واپسی کی مدت گزر چکی ہے۔ یہ تقریباً یقینی طور پر تاریخوں کی غلطی ہے۔",
            advice="Correct the two dates.",
            advice_ur="دونوں تاریخیں درست کریں۔",
            fields=("loan_date", "repayment_date"),
        ),
        Rule(
            id="loan_given_in_cash",
            severity="medium",
            protects="party_1",
            when=lambda v: v.get("disbursement_mode") == "cash",
            title="The loan is given in cash",
            title_ur="قرض نقد دیا جا رہا ہے",
            detail="Cash leaves no bank record that the money was given. If the Borrower later denies it, this agreement and its witnesses are the only proof.",
            detail_ur="نقد رقم کا بینک میں کوئی ریکارڈ نہیں رہتا۔ اگر قرض لینے والا بعد میں انکار کرے تو صرف یہ معاہدہ اور اس کے گواہ ثبوت ہوں گے۔",
            advice="Give the money by cheque or bank transfer in the Borrower's own name.",
            advice_ur="رقم قرض لینے والے کے اپنے نام پر چیک یا بینک ٹرانسفر سے دیں۔",
            question="Kisi ko qarz cash mein dena safe hai ya bank se dena chahiye?",
            fields=("disbursement_mode",),
            acceptance=(
                "The Lender confirms that he is giving the loan in cash knowing that a bank transfer is the "
                "safer method, and the Borrower confirms by signing this agreement that he has received it."
            ),
        ),
        Rule(
            id="large_loan_without_security",
            severity="medium",
            protects="party_1",
            when=_unsecured_large_loan,
            title="A large loan with no security and no guarantor",
            title_ur="بڑا قرض بغیر ضمانت اور بغیر ضامن کے",
            detail="If the Borrower does not repay, the Lender's only remedy is a court case against the Borrower personally.",
            detail_ur="اگر قرض لینے والا واپس نہ کرے تو قرض دینے والے کے پاس صرف اس کے خلاف ذاتی مقدمے کا راستہ ہوگا۔",
            advice="Take a post-dated cheque or other security, or add a guarantor.",
            advice_ur="پوسٹ ڈیٹڈ چیک یا کوئی اور ضمانت لیں، یا ضامن شامل کریں۔",
            question="Qarz dete waqt post-dated cheque ya zamin lena kyun zaroori hai?",
            fields=("security_description", "guarantor_name"),
            acceptance=(
                "The Lender confirms that he is lending this amount without any security or guarantor, and "
                "that he does so of his own free will."
            ),
        ),
        witnesses_missing(),
    ),
)
