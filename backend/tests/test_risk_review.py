"""Module 4 — risk flagging of contract clauses.

The language model is a fake. What is tested is what we do with its reply:
flags must quote the document, the level and score follow from the flags, the
review runs for the right kinds of document, and it stays private to the owner.
"""

from __future__ import annotations

import json

import httpx
import pytest
from bson import ObjectId

from app.ai.llm import LLMUnavailable, Message
from tests.test_document_upload import (  # noqa: F401 - fixtures are used by name
    CNIC_TEXT,
    alice,
    bob,
    make_pdf,
    make_png,
    pipeline,
    upload,
)

LEASE_PAGE_1 = (
    "RENT AGREEMENT. This agreement is made on 1 January 2026 between Ali Raza, the landlord, "
    "and Bilal Ahmed, the tenant, for House 12, Block 5, Gulshan-e-Iqbal, Karachi. "
    "The monthly rent is Rs. 45,000, payable by the 5th of each month."
)
LEASE_PAGE_2 = (
    "The landlord may terminate this agreement at any time without notice and the security "
    "deposit shall be forfeited in full. A late fee of Rs. 2,000 per day applies to any delay. "
    "The landlord may revise the rent at his sole discretion."
)

FIELDS_LEASE = json.dumps(
    {
        "kind": "rent_agreement",
        "title": "Rent Agreement - House 12",
        "summary": "A rent agreement for a house in Karachi.",
        "fields": [{"key": "monthly_rent", "label": "Monthly rent", "value": "Rs. 45,000"}],
    }
)

RISK_REPLY = {
    "summary_en": "This agreement is heavily one-sided in favour of the landlord.",
    "summary_ur": "یہ معاہدہ مالک مکان کے حق میں بہت یک طرفہ ہے۔",
    "flags": [
        {
            "category": "Late Fees",  # not a known category -> "other"
            "severity": "medium",
            "page": 2,
            "quote": "A late fee of Rs. 2,000 per day applies to any delay.",
            "reason_en": "A daily late fee adds up very quickly.",
            "reason_ur": "روزانہ جرمانہ بہت جلد بڑی رقم بن جاتا ہے۔",
            "suggestion_en": "Ask for a small fixed late fee.",
            "suggestion_ur": "ایک چھوٹی مقررہ رقم طے کروائیں۔",
        },
        {
            "category": "termination",
            "severity": "HIGH",
            "page": 1,  # wrong page on purpose: the quote is on page 2
            "quote": "terminate this  agreement at any time without notice",
            "reason_en": "You can be asked to leave with no warning.",
            "reason_ur": "آپ کو بغیر اطلاع کے مکان خالی کرنے کو کہا جا سکتا ہے۔",
            "suggestion_en": "Ask for at least one month of notice.",
            "suggestion_ur": "کم از کم ایک ماہ کے نوٹس کا مطالبہ کریں۔",
        },
        {
            "category": "liability",
            "severity": "high",
            "page": 2,
            "quote": "The tenant shall pay unlimited damages for any reason whatsoever.",  # invented
            "reason_en": "Unlimited liability.",
        },
        {
            "category": "payment",
            "severity": "catastrophic",  # not a severity -> dropped
            "page": 1,
            "quote": "The monthly rent is Rs. 45,000",
            "reason_en": "x",
        },
        {
            "category": "unilateral_changes",
            "severity": "low",
            "page": 2,
            "quote": "The landlord may revise the rent ... at his sole discretion.",  # elided middle
            "reason_en": "The rent can be raised without your agreement.",
        },
    ],
}


@pytest.fixture
def reviewer(pipeline: dict, monkeypatch: pytest.MonkeyPatch) -> dict:
    """One fake model that answers the field prompt and the risk prompt differently."""
    from app.ai import llm

    calls: dict = {"risk_prompts": [], "fields": FIELDS_LEASE, "risk": json.dumps(RISK_REPLY)}

    async def fake_generate(messages: list[Message], **_: object) -> tuple[str, str]:
        prompt = messages[-1].content
        if prompt.startswith("You review a legal document"):
            calls["risk_prompts"].append(prompt)
            if calls["risk"] is None:
                raise LLMUnavailable("groq: 429")
            return calls["risk"], "fake"
        return calls["fields"], "fake"

    monkeypatch.setattr(llm, "generate", fake_generate)
    return calls


async def detail_of(client: httpx.AsyncClient, api: str, account: dict, document_id: str) -> dict:
    response = await client.get(f"{api}/documents/{document_id}", headers=account["headers"])
    assert response.status_code == 200, response.text
    return response.json()


# ------------------------------------------------------------------ pipeline


async def test_agreement_is_reviewed_on_upload_and_only_real_quotes_survive(
    client: httpx.AsyncClient, api: str, alice: dict, reviewer: dict
) -> None:
    uploaded = await upload(client, api, alice, make_pdf(LEASE_PAGE_1, LEASE_PAGE_2), "lease.pdf")
    detail = await detail_of(client, api, alice, uploaded.json()["id"])

    assert detail["status"] == "ready"
    assert detail["doc_type"] == "agreement"
    assert detail["risk_status"] == "done"

    flags = detail["risk_flags"]
    # The invented clause and the one with a made-up severity are gone; three remain,
    # most serious first.
    assert [(f["severity"], f["category"], f["page"]) for f in flags] == [
        ("high", "termination", 2),  # page corrected from 1 to where the words really are
        ("medium", "other", 2),  # unknown category normalised
        ("low", "unilateral_changes", 2),  # "..." in the quote still matched
    ]
    assert all("unlimited damages" not in f["quote"] for f in flags)
    assert flags[0]["reason_ur"] and flags[0]["suggestion_en"]

    # Level is the worst flag; score is 30 + 15 + 5.
    assert detail["risk_level"] == "high"
    assert detail["risk_score"] == 50
    assert detail["risk_flag_count"] == 3
    assert detail["risk_summary_en"].startswith("This agreement is heavily one-sided")
    assert detail["risk_truncated"] is False

    # The model was shown the text with page markers.
    prompt = reviewer["risk_prompts"][0]
    assert "[p. 1]" in prompt and "[p. 2]" in prompt and "without notice" in prompt

    # The list shows the level without carrying the flags.
    listing = (await client.get(f"{api}/documents", headers=alice["headers"])).json()
    item = listing["items"][0]
    assert item["risk_level"] == "high" and item["risk_flag_count"] == 3
    assert "risk_flags" not in item


async def test_identity_document_is_not_reviewed_automatically_but_can_be_on_request(
    client: httpx.AsyncClient, api: str, alice: dict, pipeline: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.ai import llm

    asked: list[str] = []
    original = llm.generate  # the upload fixture's fake: answers with CNIC fields

    async def counting_generate(messages: list[Message], **kwargs: object) -> tuple[str, str]:
        asked.append(messages[-1].content[:30])
        if messages[-1].content.startswith("You review a legal document"):
            return json.dumps({"summary_en": "Nothing risky.", "flags": []}), "fake"
        return await original(messages, **kwargs)

    monkeypatch.setattr(llm, "generate", counting_generate)

    uploaded = await upload(client, api, alice, make_png(), "card.png")
    document_id = uploaded.json()["id"]
    detail = await detail_of(client, api, alice, document_id)
    assert detail["doc_type"] == "identity"
    assert detail["risk_status"] == "skipped" and detail["risk_flags"] == []
    assert not any(prompt.startswith("You review a legal") for prompt in asked)

    # The user may still ask for a review; "no flags" is a result, not a failure.
    reviewed = await client.post(f"{api}/documents/{document_id}/risk-review", headers=alice["headers"])
    assert reviewed.status_code == 200, reviewed.text
    body = reviewed.json()
    assert body["risk_status"] == "done"
    assert body["risk_level"] == "none" and body["risk_score"] == 0
    assert body["risk_summary_en"] == "Nothing risky."
    assert body["pages"][0]["text"] == CNIC_TEXT  # the full document comes back


async def test_failed_review_does_not_fail_the_upload_and_can_be_retried(
    client: httpx.AsyncClient, api: str, alice: dict, reviewer: dict
) -> None:
    reviewer["risk"] = None  # the model is rate-limited
    uploaded = await upload(client, api, alice, make_pdf(LEASE_PAGE_1, LEASE_PAGE_2), "lease.pdf")
    document_id = uploaded.json()["id"]

    detail = await detail_of(client, api, alice, document_id)
    assert detail["status"] == "ready"  # text and fields are still there
    assert detail["risk_status"] == "failed"
    assert detail["risk_level"] == "none" and detail["risk_flags"] == []

    reviewer["risk"] = json.dumps(RISK_REPLY)
    retried = await client.post(f"{api}/documents/{document_id}/risk-review", headers=alice["headers"])
    assert retried.status_code == 200, retried.text
    assert retried.json()["risk_status"] == "done"
    assert retried.json()["risk_level"] == "high"
    # Persisted, not just returned.
    assert (await detail_of(client, api, alice, document_id))["risk_flag_count"] == 3


async def test_unusable_reply_is_a_failed_review_not_a_clean_bill_of_health(
    client: httpx.AsyncClient, api: str, alice: dict, reviewer: dict
) -> None:
    reviewer["risk"] = "I am sorry, I cannot help with that."
    uploaded = await upload(client, api, alice, make_pdf(LEASE_PAGE_1, LEASE_PAGE_2), "lease.pdf")
    detail = await detail_of(client, api, alice, uploaded.json()["id"])
    assert detail["risk_status"] == "failed"


# ------------------------------------------------------------- access rules


async def test_review_is_private_and_needs_a_ready_document(
    client: httpx.AsyncClient, api: str, alice: dict, bob: dict, reviewer: dict
) -> None:
    from app.db.mongo import get_documents_collection

    uploaded = await upload(client, api, alice, make_pdf(LEASE_PAGE_1, LEASE_PAGE_2), "lease.pdf")
    document_id = uploaded.json()["id"]
    reviewer["risk_prompts"].clear()

    assert (await client.post(f"{api}/documents/{document_id}/risk-review")).status_code == 401
    assert (
        await client.post(f"{api}/documents/{document_id}/risk-review", headers=bob["headers"])
    ).status_code == 404
    assert (
        await client.post(f"{api}/documents/not-an-id/risk-review", headers=alice["headers"])
    ).status_code == 404
    assert reviewer["risk_prompts"] == []  # nobody else's request reached the model

    await get_documents_collection().update_one({"_id": ObjectId(document_id)}, {"$set": {"status": "ocr"}})
    early = await client.post(f"{api}/documents/{document_id}/risk-review", headers=alice["headers"])
    assert early.status_code == 409
    assert early.json()["error"]["code"] == "document_not_ready"


# ---------------------------------------------------------------- pure units


def test_quote_must_really_be_in_the_document() -> None:
    from app.ai.risk import locate_quote

    pages = [(1, "The Tenant shall pay  rent\non the 5th."), (2, "Deposit is “non-refundable” in all cases.")]
    assert locate_quote("tenant shall pay rent on the 5th", pages) == 1  # case and spacing ignored
    assert locate_quote('Deposit is "non-refundable" in all cases', pages, hint=1) == 2  # curly quotes; wrong hint
    assert locate_quote("The tenant shall pay double rent", pages) is None  # reworded
    assert locate_quote("shall pay rent ... Deposit is non-refundable", pages) is None  # parts on two pages
    assert locate_quote("rent", pages) is None  # too short to prove anything


def test_score_level_and_long_documents() -> None:
    from app.ai.risk import MAX_WINDOWS, WINDOW_CHARS, Flag, Review, _windows

    assert Review().level == "none" and Review().score == 0
    many = Review(flags=[Flag("payment", "high", 1, "q", "r")] * 5)
    assert many.level == "high" and many.score == 100  # capped
    assert Review(flags=[Flag("other", "low", 1, "q", "r"), Flag("other", "medium", 1, "q", "r")]).level == "medium"

    # A short document is one window; a very long one is cut off and says so.
    windows, truncated = _windows([(1, "a" * 500), (2, "b" * 500)])
    assert len(windows) == 1 and truncated is False
    windows, truncated = _windows([(1, "x" * (WINDOW_CHARS * (MAX_WINDOWS + 2)))])
    assert len(windows) == MAX_WINDOWS and truncated is True
    assert all(number == 1 for window in windows for number, _ in window)
