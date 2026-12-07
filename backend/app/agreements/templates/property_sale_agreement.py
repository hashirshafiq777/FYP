"""Agreement to sell immovable property: a plot, a house or a flat (bayana)."""

from __future__ import annotations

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
    payer_field,
    special_terms_field,
    witness_fields,
)
from app.agreements.templates.common_rules import cash_payment, witnesses_missing

_PARTIES = {"party_1": "Seller", "party_1_ur": "فروخت کنندہ", "party_2": "Purchaser", "party_2_ur": "خریدار"}


def _payer(key: str, label: str, label_ur: str, default: str) -> Field:
    return payer_field(key, label, label_ur, "costs", default=default, **_PARTIES)  # type: ignore[arg-type]


def _on_seller(rule_id: str, field: str, what: str, what_ur: str, basis: str, basis_ur: str, question: str) -> Rule:
    """A cost the purchaser normally bears has been put on the seller."""
    return Rule(
        id=rule_id,
        severity="medium",
        protects="party_1",
        when=lambda v: v.get(field) == "party_1",
        title=f"{what} is put on the Seller",
        title_ur=f"{what_ur} فروخت کنندہ پر ڈالی گئی ہے",
        detail=(
            f"{what} is normally paid by the Purchaser. This agreement makes the Seller pay it, which "
            "reduces what the Seller actually receives for the property."
        ),
        detail_ur=(
            f"{what_ur} عام طور پر خریدار ادا کرتا ہے۔ اس معاہدے میں یہ فروخت کنندہ کے ذمے ہے، جس سے "
            "فروخت کنندہ کو جائیداد کی اصل رقم کم ملے گی۔"
        ),
        advice="Change it to the Purchaser, or accept it only if this was really agreed and the price allows for it.",
        advice_ur="اسے خریدار کے ذمے کریں، یا صرف تب قبول کریں جب واقعی یہی طے ہوا ہو اور قیمت میں اس کا حساب رکھا گیا ہو۔",
        basis=basis,
        basis_ur=basis_ur,
        question=question,
        fields=(field,),
        acceptance=(
            f"The Seller confirms that he knows that {what.lower()} is ordinarily borne by the purchaser, "
            "and that he has agreed of his own free will, without pressure, to pay it under this agreement."
        ),
    )


def _possession_before_payment(values: dict[str, str]) -> bool:
    price, advance = number(values, "sale_price"), number(values, "advance_paid")
    return values.get("possession_timing") == "on_signing" and price is not None and (advance or 0) < price


def _large_advance(values: dict[str, str]) -> bool:
    price, advance = number(values, "sale_price"), number(values, "advance_paid")
    return bool(price and advance and advance * 2 > price and values.get("possession_timing") != "on_signing")


PROPERTY_SALE_AGREEMENT = Template(
    id="property_sale_agreement",
    title="Property Sale Agreement",
    title_ur="جائیداد کی فروخت کا معاہدہ",
    description="Agreement to sell a plot, house or flat: price, advance (bayana), transfer and who pays which charge.",
    description_ur="پلاٹ، مکان یا فلیٹ کی فروخت کا اقرار نامہ: قیمت، بیعانہ، منتقلی اور کون سا خرچ کس کے ذمے ہے۔",
    **_PARTIES,
    sections=(
        Section("agreement", "Agreement details", "معاہدے کی تفصیل"),
        Section("party_1", "Seller", "فروخت کنندہ"),
        Section("party_2", "Purchaser", "خریدار"),
        Section("property", "Property", "جائیداد"),
        Section("money", "Price and payment", "قیمت اور ادائیگی"),
        Section("costs", "Who pays which charge", "کون سا خرچ کس کے ذمے"),
        Section("terms", "Possession and other terms", "قبضہ اور دیگر شرائط"),
        WITNESS_SECTION,
    ),
    fields=(
        *agreement_fields(),
        *party_fields("party_1", "party_1", name_label="Seller's full name", name_label_ur="فروخت کنندہ کا پورا نام"),
        *party_fields("party_2", "party_2", name_label="Purchaser's full name", name_label_ur="خریدار کا پورا نام"),
        Field("property_address", "Address of the property", "جائیداد کا پتہ", "property", kind="textarea"),
        Field(
            "property_description",
            "Plot / house / flat number and type",
            "پلاٹ / مکان / فلیٹ نمبر اور قسم",
            "property",
            required=False,
            hint="For example: residential plot No. 45-B",
            hint_ur="مثلاً: رہائشی پلاٹ نمبر 45-B",
        ),
        Field("property_area", "Area", "رقبہ", "property", required=False, hint="For example: 240 square yards", hint_ur="مثلاً: 240 مربع گز"),
        Field(
            "title_document",
            "Seller's title document",
            "فروخت کنندہ کی ملکیتی دستاویز",
            "property",
            required=False,
            hint="For example: registered sale deed No. 1234 dated 5 May 2015, or allotment letter No. ...",
            hint_ur="مثلاً: رجسٹرڈ بیع نامہ نمبر 1234 مورخہ 5 مئی 2015، یا الاٹمنٹ لیٹر نمبر ...",
        ),
        Field("sale_price", "Total sale price (Rs.)", "کل قیمت فروخت (روپے)", "money", kind="money"),
        Field("advance_paid", "Advance / bayana paid now (Rs.)", "ابھی ادا کردہ بیعانہ (روپے)", "money", kind="money"),
        Field("balance_due_date", "Balance to be paid by", "باقی رقم ادا کرنے کی آخری تاریخ", "money", kind="date"),
        Field(
            "payment_mode",
            "How the price is paid",
            "قیمت کس طرح ادا ہوگی",
            "money",
            kind="choice",
            options=(
                Option("bank", "by pay order, banker's cheque or bank transfer", "پے آرڈر، بینک چیک یا بینک ٹرانسفر سے"),
                Option("cash", "in cash against a signed receipt", "نقد، دستخط شدہ رسید کے عوض"),
            ),
            default="bank",
        ),
        _payer("stamp_duty_payer", "Stamp duty on the sale deed is paid by", "بیع نامے کی اسٹامپ ڈیوٹی کون دے گا", "party_2"),
        _payer(
            "registration_fee_payer",
            "Registration, transfer / mutation fee and authority or society charges are paid by",
            "رجسٹریشن، منتقلی / انتقال فیس اور اتھارٹی یا سوسائٹی کے اخراجات کون دے گا",
            "party_2",
        ),
        _payer("purchaser_tax_payer", "Advance tax collected from the purchaser is paid by", "خریدار سے وصول ہونے والا ایڈوانس ٹیکس کون دے گا", "party_2"),
        _payer("seller_tax_payer", "Advance tax collected from the seller is paid by", "فروخت کنندہ سے وصول ہونے والا ایڈوانس ٹیکس کون دے گا", "party_1"),
        _payer("dues_payer", "Property tax and utility dues up to possession are paid by", "قبضے تک کا پراپرٹی ٹیکس اور یوٹیلٹی بل کون دے گا", "party_1"),
        Field(
            "possession_timing",
            "Possession is handed over",
            "قبضہ کب دیا جائے گا",
            "terms",
            kind="choice",
            options=(
                Option("on_full_payment", "on payment of the full sale price", "پوری قیمت کی ادائیگی پر"),
                Option("on_signing", "on the signing of this agreement", "اس معاہدے پر دستخط کے وقت"),
            ),
            default="on_full_payment",
        ),
        special_terms_field("terms"),
        *witness_fields(),
    ),
    preamble=(
        "This Agreement to Sell is made at {agreement_place} on {agreement_date} between "
        + party_description("party_1")
        + ' (the "Seller"), and '
        + party_description("party_2")
        + ' (the "Purchaser").'
    ),
    clauses=(
        Clause(
            "Sale",
            "The Seller agrees to sell, and the Purchaser agrees to purchase, the property located at "
            "{property_address}[[, being {property_description}]][[, measuring {property_area}]] "
            '(the "Property"), free from all encumbrances, on the terms of this agreement.',
        ),
        Clause(
            "Seller's title",
            "The Seller declares that he is the lawful owner of the Property[[ under {title_document}]], that "
            "it is free from any mortgage, charge, lien, court case or other claim, and that he has full right "
            "to sell it. The Seller shall show the original title documents to the Purchaser for inspection and "
            "shall hand them over on completion of the sale.",
        ),
        Clause("Price", "The total sale price of the Property is {sale_price}."),
        Clause(
            "Payment",
            "The Purchaser has paid the Seller {advance_paid} as advance (earnest money) on the signing of this "
            "agreement, which the Seller acknowledges. The balance shall be paid on or before "
            "{balance_due_date}. All payments shall be made {payment_mode}.",
        ),
        Clause(
            "Transfer",
            "On receiving the full sale price the Seller shall execute and register the sale deed, or complete "
            "the transfer in the records of the relevant authority or society, in the name of the Purchaser or "
            "his nominee, and shall sign every document and appear before every officer needed for that purpose.",
        ),
        Clause("Possession", "The Seller shall hand over vacant physical possession of the Property to the Purchaser {possession_timing}."),
        Clause(
            "Costs of transfer",
            "Stamp duty on the sale deed shall be paid by the {stamp_duty_payer}. Registration fee, transfer or "
            "mutation fee and the charges of the relevant authority or society shall be paid by the "
            "{registration_fee_payer}. Advance income tax collected from a purchaser of immovable property shall "
            "be paid by the {purchaser_tax_payer}, and advance income tax collected from a seller shall be paid "
            "by the {seller_tax_payer}.",
        ),
        Clause(
            "Outstanding dues",
            "Property tax, utility bills and all other dues of the Property up to the date of possession shall "
            "be paid by the {dues_payer}.",
        ),
        Clause(
            "Default",
            "If the Purchaser fails to pay the balance by the due date, the Seller may cancel this agreement "
            "after giving 15 days' written notice and may keep the advance. If the Seller fails or refuses to "
            "complete the sale, he shall pay the Purchaser double the advance, and the Purchaser may also ask a "
            "court to enforce this agreement.",
        ),
        SPECIAL_TERMS,
        ENTIRE_AGREEMENT,
        GOVERNING_LAW,
    ),
    party_1_terms=(
        "Sell and transfer the Property at {property_address} to the Purchaser for {sale_price}.",
        "Hand over vacant possession {possession_timing}.",
        "Register the sale deed or complete the transfer on receiving the full price.",
        "Pay every charge that the clause on costs of transfer and the clause on outstanding dues place on the Seller.",
        "Pay the Purchaser double the advance if the Seller fails or refuses to complete the sale.",
    ),
    party_2_terms=(
        "Pay the balance of the price on or before {balance_due_date}, {payment_mode}.",
        "Pay every charge that the clause on costs of transfer and the clause on outstanding dues place on the Purchaser.",
        "Lose the advance of {advance_paid} if the balance is not paid within 15 days of the Seller's written notice.",
    ),
    rules=(
        Rule(
            id="possession_before_full_payment",
            severity="high",
            protects="party_1",
            when=_possession_before_payment,
            title="Possession is given before the full price is paid",
            title_ur="پوری قیمت سے پہلے قبضہ دیا جا رہا ہے",
            detail=(
                "The Purchaser takes the property on signing while part of the price is still unpaid. If the "
                "balance is never paid, the Seller has to go to court to get the property or the money back, "
                "which can take years."
            ),
            detail_ur=(
                "خریدار دستخط کے وقت ہی قبضہ لے رہا ہے جبکہ قیمت کا کچھ حصہ باقی ہے۔ اگر باقی رقم کبھی نہ ملی "
                "تو فروخت کنندہ کو جائیداد یا رقم واپس لینے کے لیے عدالت جانا پڑے گا، جس میں برسوں لگ سکتے ہیں۔"
            ),
            advice="Hand over possession only when the full price has been paid.",
            advice_ur="قبضہ صرف پوری قیمت ملنے پر دیں۔",
            question="Property ki poori qeemat milne se pehle qabza dena kyun khatarnak hai?",
            fields=("possession_timing", "advance_paid", "sale_price"),
            acceptance=(
                "The Seller confirms that he is handing over possession before receiving the full sale price, "
                "that he understands the risk of doing so, and that he does this of his own free will."
            ),
        ),
        _on_seller(
            "stamp_duty_on_seller",
            "stamp_duty_payer",
            "Stamp duty on the sale deed",
            "بیع نامے کی اسٹامپ ڈیوٹی",
            "Stamp Act 1899, section 29(c): in a conveyance the stamp duty is borne by the grantee (the purchaser), unless the parties agree otherwise.",
            "اسٹامپ ایکٹ 1899، دفعہ 29(ج): بیع نامے کی اسٹامپ ڈیوٹی خریدار کے ذمے ہے، جب تک فریقین کچھ اور طے نہ کریں۔",
            "Property ki sale deed par stamp duty kaun deta hai, seller ya purchaser?",
        ),
        _on_seller(
            "transfer_fees_on_seller",
            "registration_fee_payer",
            "Registration, transfer fee and authority charges",
            "رجسٹریشن، منتقلی فیس اور اتھارٹی کے اخراجات",
            "Common practice in Pakistan: the purchaser pays the cost of putting the property in his own name. Not a rule of a specific statute.",
            "پاکستان میں عام رواج: جائیداد اپنے نام کروانے کا خرچ خریدار اٹھاتا ہے۔ یہ کسی خاص قانون کی دفعہ نہیں۔",
            "Property transfer ki fees aur authority ke charges kaun deta hai?",
        ),
        _on_seller(
            "purchaser_tax_on_seller",
            "purchaser_tax_payer",
            "The purchaser's advance income tax",
            "خریدار کا ایڈوانس انکم ٹیکس",
            "Income Tax Ordinance 2001, section 236K: advance tax on the purchase of immovable property is collected from the purchaser.",
            "انکم ٹیکس آرڈیننس 2001، دفعہ 236K: غیر منقولہ جائیداد کی خریداری پر ایڈوانس ٹیکس خریدار سے لیا جاتا ہے۔",
            "Property khareedne par section 236K ka advance tax kaun deta hai?",
        ),
        Rule(
            id="seller_tax_on_purchaser",
            severity="medium",
            protects="party_2",
            when=lambda v: v.get("seller_tax_payer") == "party_2",
            title="The Seller's advance income tax is put on the Purchaser",
            title_ur="فروخت کنندہ کا ایڈوانس انکم ٹیکس خریدار پر ڈالا گیا ہے",
            detail="This tax is the Seller's own tax on the sale. Making the Purchaser pay it raises the real price of the property.",
            detail_ur="یہ فروخت پر فروخت کنندہ کا اپنا ٹیکس ہے۔ اسے خریدار پر ڈالنے سے جائیداد کی اصل قیمت بڑھ جاتی ہے۔",
            advice="Change it to the Seller, or accept it only if the price was reduced to allow for it.",
            advice_ur="اسے فروخت کنندہ کے ذمے کریں، یا صرف تب قبول کریں جب قیمت اسی حساب سے کم کی گئی ہو۔",
            basis="Income Tax Ordinance 2001, section 236C: advance tax on the sale of immovable property is collected from the seller.",
            basis_ur="انکم ٹیکس آرڈیننس 2001، دفعہ 236C: غیر منقولہ جائیداد کی فروخت پر ایڈوانس ٹیکس فروخت کنندہ سے لیا جاتا ہے۔",
            question="Property bechne par section 236C ka advance tax kaun deta hai?",
            fields=("seller_tax_payer",),
            acceptance=(
                "The Purchaser confirms that he knows the advance income tax on the sale is ordinarily the "
                "seller's, and that he has agreed of his own free will to pay it under this agreement."
            ),
        ),
        Rule(
            id="old_dues_on_purchaser",
            severity="medium",
            protects="party_2",
            when=lambda v: v.get("dues_payer") == "party_2",
            title="Dues from before possession are put on the Purchaser",
            title_ur="قبضے سے پہلے کے واجبات خریدار پر ڈالے گئے ہیں",
            detail="Property tax and utility bills up to possession belong to the time the Seller used the property. Their amount may be large and unknown.",
            detail_ur="قبضے تک کا پراپرٹی ٹیکس اور بل اس مدت کے ہیں جب جائیداد فروخت کنندہ کے استعمال میں تھی۔ یہ رقم بڑی اور نامعلوم ہو سکتی ہے۔",
            advice="Change it to the Seller, or get the latest paid bills and tax receipts before signing.",
            advice_ur="اسے فروخت کنندہ کے ذمے کریں، یا دستخط سے پہلے تازہ ترین ادا شدہ بل اور ٹیکس رسیدیں حاصل کریں۔",
            question="Property khareedte waqt purane bills aur property tax kaun ada karta hai?",
            fields=("dues_payer",),
            acceptance=(
                "The Purchaser confirms that he has checked the outstanding dues of the Property and agrees of "
                "his own free will to pay the dues relating to the period before possession."
            ),
        ),
        Rule(
            id="large_advance",
            severity="medium",
            protects="party_2",
            when=_large_advance,
            title="More than half the price is paid before the transfer",
            title_ur="منتقلی سے پہلے آدھی سے زیادہ قیمت ادا کی جا رہی ہے",
            detail="A large advance is at risk if the Seller's title turns out to be defective or the Seller does not complete the sale.",
            detail_ur="اگر فروخت کنندہ کی ملکیت میں نقص نکلے یا وہ سودا مکمل نہ کرے تو بڑا بیعانہ خطرے میں ہوگا۔",
            advice="Keep the advance small, verify the title in the registrar's or society's record first, and pay the rest at transfer.",
            advice_ur="بیعانہ کم رکھیں، پہلے رجسٹرار یا سوسائٹی کے ریکارڈ سے ملکیت کی تصدیق کریں، اور باقی رقم منتقلی کے وقت دیں۔",
            question="Property ka bayana kitna dena chahiye aur title kaise verify karte hain?",
            fields=("advance_paid", "sale_price"),
            acceptance=(
                "The Purchaser confirms that he is paying more than half of the sale price before the transfer, "
                "that he has satisfied himself about the Seller's title, and that he does this of his own free will."
            ),
        ),
        cash_payment("payment_mode", "party_2", "Purchaser"),
        Rule(
            id="title_document_not_named",
            severity="low",
            protects="party_2",
            when=lambda v: not v.get("title_document"),
            title="The Seller's title document is not identified",
            title_ur="فروخت کنندہ کی ملکیتی دستاویز درج نہیں",
            detail="The agreement does not say under which document the Seller owns the property, so there is nothing specific to verify.",
            detail_ur="معاہدے میں یہ نہیں لکھا کہ فروخت کنندہ کس دستاویز کے تحت مالک ہے، اس لیے تصدیق کے لیے کوئی مخصوص چیز موجود نہیں۔",
            advice="Enter the sale deed or allotment letter number and date, and check it in the official record.",
            advice_ur="بیع نامے یا الاٹمنٹ لیٹر کا نمبر اور تاریخ درج کریں اور سرکاری ریکارڈ سے تصدیق کریں۔",
            question="Property khareedne se pehle malkiyat ke kaghzat kaise check karte hain?",
            fields=("title_document",),
        ),
        witnesses_missing(),
    ),
)
