"""Sale of a car, motorcycle or other motor vehicle."""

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


def _delivery_before_payment(values: dict[str, str]) -> bool:
    price, advance = number(values, "sale_price"), number(values, "advance_paid")
    return values.get("delivery_timing") == "on_signing" and price is not None and advance is not None and advance < price


VEHICLE_SALE_AGREEMENT = Template(
    id="vehicle_sale_agreement",
    title="Vehicle Sale Agreement",
    title_ur="گاڑی کی فروخت کا معاہدہ",
    description="For selling a car or motorcycle: price, handing over, transfer of registration and liability.",
    description_ur="گاڑی یا موٹر سائیکل کی فروخت کے لیے: قیمت، حوالگی، رجسٹریشن کی منتقلی اور ذمہ داری۔",
    **_PARTIES,
    sections=(
        Section("agreement", "Agreement details", "معاہدے کی تفصیل"),
        Section("party_1", "Seller", "فروخت کنندہ"),
        Section("party_2", "Purchaser", "خریدار"),
        Section("vehicle", "Vehicle", "گاڑی"),
        Section("money", "Price and payment", "قیمت اور ادائیگی"),
        Section("terms", "Handing over and transfer", "حوالگی اور منتقلی"),
        WITNESS_SECTION,
    ),
    fields=(
        *agreement_fields(),
        *party_fields("party_1", "party_1", name_label="Seller's full name", name_label_ur="فروخت کنندہ کا پورا نام"),
        *party_fields("party_2", "party_2", name_label="Purchaser's full name", name_label_ur="خریدار کا پورا نام"),
        Field("vehicle_make_model", "Make and model", "کمپنی اور ماڈل", "vehicle", hint="For example: Toyota Corolla GLi 1.3", hint_ur="مثلاً: ٹویوٹا کرولا GLi 1.3"),
        Field("vehicle_year", "Model year", "ماڈل کا سال", "vehicle", kind="number", required=False),
        Field("vehicle_color", "Colour", "رنگ", "vehicle", required=False),
        Field("vehicle_registration_no", "Registration number", "رجسٹریشن نمبر", "vehicle"),
        Field("vehicle_chassis_no", "Chassis number", "چیسس نمبر", "vehicle"),
        Field("vehicle_engine_no", "Engine number", "انجن نمبر", "vehicle"),
        Field("sale_price", "Sale price (Rs.)", "قیمت فروخت (روپے)", "money", kind="money"),
        Field("advance_paid", "Advance paid now (Rs.)", "ابھی ادا کردہ پیشگی رقم (روپے)", "money", kind="money", required=False),
        Field("balance_due_date", "Balance to be paid by", "باقی رقم ادا کرنے کی آخری تاریخ", "money", kind="date", required=False),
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
        Field(
            "delivery_timing",
            "The vehicle and its documents are handed over",
            "گاڑی اور کاغذات کب حوالے ہوں گے",
            "terms",
            kind="choice",
            options=(
                Option("on_full_payment", "on payment of the full price", "پوری قیمت کی ادائیگی پر"),
                Option("on_signing", "on the signing of this agreement", "اس معاہدے پر دستخط کے وقت"),
            ),
            default="on_full_payment",
        ),
        Field(
            "transfer_days",
            "Purchaser must transfer the vehicle to his name within (days)",
            "خریدار کتنے دن میں گاڑی اپنے نام کروائے گا",
            "terms",
            kind="number",
            hint="30 or fewer is safest for the seller",
            hint_ur="فروخت کنندہ کے لیے 30 یا اس سے کم دن محفوظ ہیں",
        ),
        payer_field(
            "transfer_fee_payer",
            "Transfer fee and related taxes are paid by",
            "منتقلی فیس اور متعلقہ ٹیکس کون دے گا",
            "terms",
            default="party_2",
            **_PARTIES,
        ),
        special_terms_field("terms"),
        *witness_fields(),
    ),
    preamble=(
        "This Vehicle Sale Agreement is made at {agreement_place} on {agreement_date} between "
        + party_description("party_1")
        + ' (the "Seller"), and '
        + party_description("party_2")
        + ' (the "Purchaser").'
    ),
    clauses=(
        Clause(
            "Sale",
            "The Seller sells, and the Purchaser buys, the vehicle {vehicle_make_model}[[, model year "
            "{vehicle_year}]][[, colour {vehicle_color}]], registration No. {vehicle_registration_no}, chassis "
            'No. {vehicle_chassis_no}, engine No. {vehicle_engine_no} (the "Vehicle").',
        ),
        Clause(
            "Price and payment",
            "The price of the Vehicle is {sale_price}[[, of which {advance_paid} has been paid in advance and "
            "the balance shall be paid on or before {balance_due_date}]]. All payments shall be made "
            "{payment_mode}, and the Seller shall give a signed receipt.",
        ),
        Clause(
            "Seller's declaration",
            "The Seller declares that he is the lawful owner of the Vehicle, that it is not stolen, that it is "
            "free from any loan, lien, bank lease or court order, and that all taxes, challans and fines up to "
            "the time of handing over have been paid. The Seller remains responsible for anything arising "
            "before the handing over.",
        ),
        Clause(
            "Handing over",
            "The Seller shall hand over the Vehicle, its keys, the registration book or smart card and all "
            "other original documents to the Purchaser {delivery_timing}. The date and time of handing over "
            "shall be written on the receipt.",
        ),
        Clause(
            "Transfer of registration",
            "The Purchaser shall have the Vehicle transferred into his own name with the Excise and Taxation "
            "department within {transfer_days} days of the handing over. The transfer fee and related taxes "
            "shall be paid by the {transfer_fee_payer}. The Seller shall sign the transfer forms and appear for "
            "biometric verification when required.",
        ),
        Clause(
            "Responsibility after handing over",
            "From the date and time of handing over, the Purchaser is responsible for the Vehicle, including "
            "any accident, traffic challan, tax, or unlawful use.",
        ),
        Clause(
            "Condition of the Vehicle",
            "The Purchaser has inspected the Vehicle and its documents and buys it in its present condition.",
        ),
        SPECIAL_TERMS,
        ENTIRE_AGREEMENT,
        GOVERNING_LAW,
    ),
    party_1_terms=(
        "Sell the Vehicle {vehicle_make_model}, registration No. {vehicle_registration_no}, to the Purchaser for {sale_price}.",
        "Hand over the Vehicle, keys and original documents {delivery_timing}.",
        "Answer for any loan, challan, tax or claim on the Vehicle from before the handing over.",
        "Sign the transfer forms and appear for biometric verification when required.",
    ),
    party_2_terms=(
        "Pay the price of {sale_price}, {payment_mode}.",
        "Transfer the Vehicle into the Purchaser's own name within {transfer_days} days of the handing over.",
        "Answer for any accident, challan, tax or unlawful use of the Vehicle after the handing over.",
    ),
    rules=(
        Rule(
            id="delivery_before_full_payment",
            severity="high",
            protects="party_1",
            when=_delivery_before_payment,
            title="The vehicle is handed over before the full price is paid",
            title_ur="پوری قیمت سے پہلے گاڑی حوالے کی جا رہی ہے",
            detail="The Purchaser gets the vehicle and its documents while part of the price is unpaid. A vehicle can be resold or moved to another city within days.",
            detail_ur="خریدار کو گاڑی اور کاغذات مل رہے ہیں جبکہ قیمت کا کچھ حصہ باقی ہے۔ گاڑی چند دنوں میں آگے بیچی یا دوسرے شہر لے جائی جا سکتی ہے۔",
            advice="Hand over the vehicle and the original documents only when the full price has been received.",
            advice_ur="گاڑی اور اصل کاغذات صرف پوری قیمت ملنے پر حوالے کریں۔",
            question="Gaari bechte waqt poori payment se pehle gaari dena kyun khatarnak hai?",
            fields=("delivery_timing", "advance_paid", "sale_price"),
            acceptance=(
                "The Seller confirms that he is handing over the Vehicle before receiving the full price, that "
                "he understands the risk of doing so, and that he does this of his own free will."
            ),
        ),
        Rule(
            id="slow_transfer",
            severity="medium",
            protects="party_1",
            when=lambda v: (number(v, "transfer_days") or 0) > 30,
            title="The vehicle may stay in the Seller's name for more than 30 days",
            title_ur="گاڑی 30 دن سے زیادہ فروخت کنندہ کے نام رہ سکتی ہے",
            detail=(
                "Until the registration is transferred, the record still shows the Seller as owner. Challans, "
                "tax notices and police enquiries about an accident or a crime involving the vehicle come to "
                "the Seller."
            ),
            detail_ur=(
                "جب تک رجسٹریشن منتقل نہ ہو، ریکارڈ میں مالک فروخت کنندہ ہی رہتا ہے۔ چالان، ٹیکس نوٹس اور گاڑی سے "
                "متعلق کسی حادثے یا جرم کی پولیس تفتیش فروخت کنندہ کے پاس آتی ہے۔"
            ),
            advice="Set 30 days or fewer, keep a copy of the Purchaser's CNIC, and note the date and time of handing over.",
            advice_ur="30 دن یا اس سے کم رکھیں، خریدار کے شناختی کارڈ کی کاپی رکھیں، اور حوالگی کی تاریخ اور وقت لکھ لیں۔",
            question="Gaari bechne ke baad transfer na ho (open letter) to seller ko kya nuqsan ho sakta hai?",
            fields=("transfer_days",),
            acceptance=(
                "The Seller confirms that he knows the Vehicle will remain registered in his name for more than "
                "30 days after the handing over, and that he accepts this of his own free will."
            ),
        ),
        Rule(
            id="transfer_fee_on_seller",
            severity="medium",
            protects="party_1",
            when=lambda v: v.get("transfer_fee_payer") == "party_1",
            title="The transfer fee is put on the Seller",
            title_ur="منتقلی فیس فروخت کنندہ پر ڈالی گئی ہے",
            detail="The cost of putting the vehicle in the Purchaser's name is normally the Purchaser's. Here the Seller pays it, which reduces what he receives.",
            detail_ur="گاڑی خریدار کے نام کروانے کا خرچ عام طور پر خریدار کا ہوتا ہے۔ یہاں فروخت کنندہ دے رہا ہے، جس سے اسے کم رقم ملے گی۔",
            advice="Change it to the Purchaser, or accept it only if this was really agreed.",
            advice_ur="اسے خریدار کے ذمے کریں، یا صرف تب قبول کریں جب واقعی یہی طے ہوا ہو۔",
            question="Gaari ki transfer fee kaun deta hai, seller ya purchaser?",
            fields=("transfer_fee_payer",),
            acceptance=(
                "The Seller confirms that he knows the transfer fee is ordinarily borne by the purchaser, and "
                "that he has agreed of his own free will to pay it."
            ),
        ),
        cash_payment("payment_mode", "party_2", "Purchaser"),
        witnesses_missing(),
    ),
)
