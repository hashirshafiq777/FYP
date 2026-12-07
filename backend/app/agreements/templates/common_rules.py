"""Risk rules shared by several templates."""

from __future__ import annotations

from app.agreements.risk_rules import Rule


def witnesses_missing() -> Rule:
    """An agreement about money or future obligations needs two attesting witnesses."""
    return Rule(
        id="witnesses_missing",
        severity="medium",
        protects="party_1",
        when=lambda v: not (v.get("witness_1_name") and v.get("witness_2_name")),
        title="Two witnesses are not named",
        title_ur="دو گواہوں کے نام درج نہیں",
        detail=(
            "An agreement about money or future obligations should be signed in front of two witnesses. "
            "Without them it is much harder to prove in court that the other side really signed it."
        ),
        detail_ur=(
            "رقم یا آئندہ کی ذمہ داریوں کا معاہدہ دو گواہوں کے سامنے دستخط ہونا چاہیے۔ گواہوں کے بغیر "
            "عدالت میں یہ ثابت کرنا بہت مشکل ہو جاتا ہے کہ دوسرے فریق نے واقعی دستخط کیے تھے۔"
        ),
        advice="Enter one witness for each party, with their CNIC numbers.",
        advice_ur="ہر فریق کی طرف سے ایک گواہ کا نام اور شناختی کارڈ نمبر درج کریں۔",
        basis=(
            "Qanun-e-Shahadat Order 1984, Article 17(2)(a): a written instrument about financial or "
            "future obligations is to be attested by two men, or one man and two women."
        ),
        basis_ur=(
            "قانونِ شہادت آرڈر 1984، آرٹیکل 17(2)(الف): مالی یا آئندہ کی ذمہ داریوں کی تحریر پر دو مرد، "
            "یا ایک مرد اور دو عورتیں گواہ ہوں۔"
        ),
        question="Agreement par gawah kyun zaroori hain aur kitne hone chahiyen?",
        fields=("witness_1_name", "witness_2_name"),
    )


def cash_payment(field: str, protects: str, payer_label: str) -> Rule:
    """Paying a large sum in cash leaves no independent record."""
    return Rule(
        id="payment_in_cash",
        severity="medium",
        protects=protects,  # type: ignore[arg-type]
        when=lambda v: v.get(field) == "cash",
        title="Payment in cash",
        title_ur="نقد ادائیگی",
        detail=(
            "Cash leaves no bank record. If the other side later denies receiving the money, a signed "
            "receipt is the only proof, and a large cash payment can also cause tax problems."
        ),
        detail_ur=(
            "نقد رقم کا بینک میں کوئی ریکارڈ نہیں رہتا۔ اگر دوسرا فریق بعد میں رقم لینے سے انکار کر دے تو "
            "دستخط شدہ رسید ہی واحد ثبوت ہوگی، اور بڑی نقد ادائیگی سے ٹیکس کے مسائل بھی ہو سکتے ہیں۔"
        ),
        advice="Pay by pay order, crossed cheque or bank transfer. If cash must be used, take a signed receipt for every payment.",
        advice_ur="پے آرڈر، کراس چیک یا بینک ٹرانسفر سے ادائیگی کریں۔ نقد دینا ضروری ہو تو ہر ادائیگی کی دستخط شدہ رسید لیں۔",
        question="Bari raqam cash mein dene ke kya nuqsanat hain aur safe tareeqa kya hai?",
        fields=(field,),
        acceptance=(
            f"The {payer_label} confirms that the parties have chosen payment in cash knowing that a bank "
            "instrument is the safer method, and that a signed receipt shall be given for every cash payment."
        ),
    )
