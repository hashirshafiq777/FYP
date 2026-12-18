"""Spec task T5: auto-fill from uploaded documents (R3.1 to R3.9).

Documents are inserted directly in the shape Module 3 stores them. The language
model is a fake, so what is tested is our handling of its reply.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone

import httpx
import pytest
from bson import ObjectId

from app.ai.llm import LLMUnavailable, Message
from tests.test_document_upload import alice, bob  # noqa: F401 - fixtures used by name

CNIC_FIELDS = [
    {"key": "full_name", "label": "Name", "value": "Muhammad Ali"},
    {"key": "father_name", "label": "Father Name", "value": "Ahmed Khan"},
    {"key": "cnic_number", "label": "Identity Number", "value": "42101-1234567-1"},
    {"key": "date_of_birth", "label": "Date of Birth", "value": "14.08.1995"},
    {"key": "permanent_address", "label": "Address", "value": "House 7, Street 3, Lahore"},
]

OLD_LEASE_TEXT = (
    "RENT AGREEMENT made on 1 January 2025 between Ali Raza and Bilal Ahmed for House 12, Block 5, "
    "Gulshan-e-Iqbal, Karachi. Monthly rent Rs. 45,000/- payable by the 5th. Security deposit Rs. 90,000. "
    "The tenancy is for eleven months and may be ended on 30 days notice."
)


async def add_document(
    account: dict,
    *,
    title: str,
    fields: list[dict] | None = None,
    text: str = "Some text.",
    status: str = "ready",
) -> str:
    from app.db.mongo import get_documents_collection

    now = datetime.now(timezone.utc)
    result = await get_documents_collection().insert_one(
        {
            "owner_id": ObjectId(account["id"]),
            "title": title,
            "status": status,
            "fields": fields or [],
            "pages": [{"page": 1, "text": text, "method": "text"}],
            "char_count": len(text),
            "created_at": now,
            "updated_at": now,
        }
    )
    return str(result.inserted_id)


@pytest.fixture
def model(monkeypatch: pytest.MonkeyPatch) -> dict:
    """A fake model. `reply` is what it answers; None means it is unavailable."""
    from app.ai import llm

    state: dict = {"prompts": [], "reply": "{}"}

    async def fake_generate(messages: list[Message], **_: object) -> tuple[str, str]:
        state["prompts"].append(messages[-1].content)
        if state["reply"] is None:
            raise LLMUnavailable("groq: 429")
        return state["reply"], "fake"

    monkeypatch.setattr(llm, "generate", fake_generate)
    return state


async def autofill(client: httpx.AsyncClient, api: str, account: dict, sources: list[dict], values: dict | None = None, template: str = "rent_agreement") -> httpx.Response:
    return await client.post(
        f"{api}/agreements/autofill",
        headers=account["headers"],
        json={"template_id": template, "sources": sources, "values": values or {}},
    )


async def test_party_document_fills_that_partys_fields_from_stored_fields(
    client: httpx.AsyncClient, api: str, alice: dict, model: dict
) -> None:
    cnic = await add_document(alice, title="CNIC - Muhammad Ali", fields=CNIC_FIELDS, text="PAKISTAN National Identity Card")

    response = await autofill(client, api, alice, [{"document_id": cnic, "role": "party_2"}])
    assert response.status_code == 200, response.text
    values = response.json()["values"]

    # R3.2: name, father's name, CNIC and address of the tenant; the address falls back to the permanent one.
    assert {key: item["value"] for key, item in values.items()} == {
        "party_2_name": "Muhammad Ali",
        "party_2_father_name": "Ahmed Khan",
        "party_2_cnic": "42101-1234567-1",
        "party_2_address": "House 7, Street 3, Lahore",
    }
    # R3.6: every value says where it came from.
    assert all(item["document_id"] == cnic and item["document_title"] == "CNIC - Muhammad Ali" for item in values.values())
    assert all(item["method"] == "fields" for item in values.values())
    # Nothing of the landlord's or of the property was guessed from a tenant's ID card.
    assert not any(key.startswith("party_1") or key == "property_address" for key in values)
    # Stored fields covered every field this document can answer: the model was not needed.
    assert response.json()["text_search"] == "not_needed" and model["prompts"] == []


async def test_general_document_fills_matching_fields_and_parties_of_an_older_agreement(
    client: httpx.AsyncClient, api: str, alice: dict, model: dict
) -> None:
    lease = await add_document(
        alice,
        title="Old lease",
        text=OLD_LEASE_TEXT,
        fields=[
            {"key": "first_party", "label": "Landlord", "value": "Ali Raza"},
            {"key": "second_party", "label": "Tenant", "value": "Bilal Ahmed"},
            {"key": "property_address", "label": "Property", "value": "House 12, Block 5, Gulshan-e-Iqbal, Karachi"},
            {"key": "monthly_rent", "label": "Rent", "value": "Rs. 45,000/-"},
            {"key": "security_deposit", "label": "Deposit", "value": "Rs. 90,000"},
            {"key": "agreement_date", "label": "Date", "value": "1 January 2025"},
        ],
    )
    response = await autofill(client, api, alice, [{"document_id": lease, "role": "general"}])
    got = {key: item["value"] for key, item in response.json()["values"].items()}

    assert got["party_1_name"] == "Ali Raza" and got["party_2_name"] == "Bilal Ahmed"
    assert got["property_address"] == "House 12, Block 5, Gulshan-e-Iqbal, Karachi"
    # Values are stored in the field's canonical form: digits for money, ISO for dates.
    assert got["monthly_rent"] == "45000" and got["security_deposit"] == "90000"
    assert got["agreement_date"] == "2025-01-01"


async def test_text_search_fills_what_stored_fields_do_not_and_rejects_invented_values(
    client: httpx.AsyncClient, api: str, alice: dict, model: dict
) -> None:
    # A document with NO stored fields at all: any kind of document must still work (R3.4).
    letter = await add_document(alice, title="Scanned letter", text=OLD_LEASE_TEXT)
    model["reply"] = "Here is the form:\n" + json.dumps(
        {
            "property_address": "House 12, Block 5, Gulshan-e-Iqbal, Karachi",
            "monthly_rent": "Rs. 45,000/-",
            "rent_due_day": "5",  # too short to prove it is in the text -> dropped
            "security_deposit": "Rs. 95,000",  # not what the document says -> dropped
            "party_1_name": "Ali Raza",
            "party_2_name": "Chaudhry Invented",  # not in the document -> dropped
            "term_months": "eleven",  # in the text but not a number -> dropped
            "notice_period_days": "30 days",  # in the text but not a clean number -> dropped
            "agreement_date": "1 January 2025",
            "not_a_field": "x",
        }
    )

    response = await autofill(client, api, alice, [{"document_id": letter, "role": "general"}])
    assert response.status_code == 200, response.text
    body = response.json()
    got = {key: item["value"] for key, item in body["values"].items()}

    assert got == {
        "property_address": "House 12, Block 5, Gulshan-e-Iqbal, Karachi",
        "monthly_rent": "45000",
        "party_1_name": "Ali Raza",
        "agreement_date": "2025-01-01",
    }
    assert all(item["method"] == "text" for item in body["values"].values())
    assert body["text_search"] == "done"
    # The model was shown this document's text and the list of fields to find.
    assert "Gulshan-e-Iqbal" in model["prompts"][0] and '"monthly_rent"' in model["prompts"][0]


async def test_values_the_user_typed_are_never_replaced_and_first_document_wins(
    client: httpx.AsyncClient, api: str, alice: dict, model: dict
) -> None:
    first = await add_document(alice, title="CNIC A", fields=CNIC_FIELDS)
    second = await add_document(
        alice, title="CNIC B", fields=[{"key": "full_name", "label": "Name", "value": "Someone Else"}]
    )
    response = await autofill(
        client,
        api,
        alice,
        [{"document_id": first, "role": "party_1"}, {"document_id": second, "role": "party_1"}],
        values={"party_1_cnic": "35202-7654321-9"},
    )
    values = response.json()["values"]

    assert "party_1_cnic" not in values  # R3.7: the typed CNIC is left alone
    assert values["party_1_name"]["value"] == "Muhammad Ali"  # the first document chosen wins
    assert values["party_1_name"]["document_title"] == "CNIC A"


async def test_stored_fields_still_work_when_the_model_is_unavailable(
    client: httpx.AsyncClient, api: str, alice: dict, model: dict
) -> None:
    model["reply"] = None
    cnic = await add_document(alice, title="CNIC", fields=CNIC_FIELDS[:1], text="Name: Muhammad Ali")

    response = await autofill(client, api, alice, [{"document_id": cnic, "role": "party_1"}])
    assert response.status_code == 200, response.text
    assert response.json()["values"]["party_1_name"]["value"] == "Muhammad Ali"
    assert response.json()["text_search"] == "skipped"  # R3.8


async def test_autofill_only_reads_the_callers_own_ready_documents(
    client: httpx.AsyncClient, api: str, alice: dict, bob: dict, model: dict
) -> None:
    hers = await add_document(alice, title="CNIC", fields=CNIC_FIELDS)
    unfinished = await add_document(bob, title="Scan", status="ocr")

    stolen = await autofill(client, api, bob, [{"document_id": hers, "role": "party_1"}])
    assert stolen.status_code == 404  # R3.9
    assert (await autofill(client, api, bob, [{"document_id": "not-an-id", "role": "general"}])).status_code == 404
    assert (await autofill(client, api, bob, [{"document_id": unfinished, "role": "general"}])).status_code == 409
    assert (await autofill(client, api, alice, [{"document_id": hers, "role": "party_1"}], template="nope")).status_code == 404
    assert (await client.post(f"{api}/agreements/autofill", json={})).status_code == 401
    assert model["prompts"] == []  # none of the refused requests reached the model


def test_a_value_must_really_be_in_the_document() -> None:
    from app.agreements.autofill import appears_in

    text = "Name: Muhammad  Ali\nCNIC 42101 1234567 1. Rent Rs. 45,000/- per month."
    assert appears_in("muhammad ali", text)
    assert appears_in("42101-1234567-1", text)  # same digits, different separators
    assert appears_in("Rs. 45,000", text)
    assert not appears_in("Muhammad Aslam", text)
    assert not appears_in("42101-7654321-1", text)
    assert not appears_in("5", text)  # a single character proves nothing


# ------------------------------------------------- T17: whose document is it (R14)


async def add_identity(account: dict, name: str, cnic: str, title: str | None = None) -> str:
    from app.db.mongo import get_documents_collection

    document_id = await add_document(
        account,
        title=title or f"CNIC - {name}",
        fields=[
            {"key": "full_name", "label": "Name", "value": name},
            {"key": "cnic_number", "label": "CNIC", "value": cnic},
            {"key": "current_address", "label": "Address", "value": f"House of {name}, Karachi"},
        ],
    )
    await get_documents_collection().update_one(
        {"_id": ObjectId(document_id)}, {"$set": {"doc_type": "identity", "detected_kind": "cnic"}}
    )
    return document_id


async def test_auto_role_matches_documents_to_parties_by_name_and_never_guesses(
    client: httpx.AsyncClient, api: str, alice: dict, model: dict
) -> None:
    landlord = await add_identity(alice, "Mr. Ali Raza", "42101-1111111-1")
    tenant = await add_identity(alice, "BILAL AHMED KHAN", "42201-2222222-3")
    stranger = await add_identity(alice, "Chaudhry Nisar", "42301-9999999-9")
    lease = await add_document(
        alice, title="Old lease", text=OLD_LEASE_TEXT,
        fields=[{"key": "property_address", "label": "Property", "value": "House 12, Block 5, Gulshan-e-Iqbal, Karachi"}],
    )

    response = await autofill(
        client, api, alice,
        [{"document_id": doc, "role": "auto"} for doc in (stranger, tenant, landlord, lease)],
        values={"party_1_name": "Ali Raza", "party_2_name": "Bilal Ahmed"},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    got = {key: item["value"] for key, item in body["values"].items()}

    # Each person's CNIC went under the right party, whatever order the documents came in.
    assert got["party_1_cnic"] == "42101-1111111-1" and got["party_2_cnic"] == "42201-2222222-3"
    assert got["party_2_address"] == "House of BILAL AHMED KHAN, Karachi"
    # A non-identity document is general background.
    assert got["property_address"] == "House 12, Block 5, Gulshan-e-Iqbal, Karachi"
    # The identity card that matches nobody is reported, and nothing was taken from it (R14.2).
    assert body["unassigned"] == [{"document_id": stranger, "document_title": "CNIC - Chaudhry Nisar"}]
    assert "42301-9999999-9" not in got.values()


def test_name_matching_is_strict() -> None:
    from app.agreements.autofill import names_match

    assert names_match("Mr. Ali Raza", "ali raza")
    assert names_match("Bilal Ahmed", "BILAL AHMED KHAN")  # every word of the shorter name is in the longer
    assert not names_match("Ali Raza", "Ali Khan")
    assert not names_match("Ali", "Ali Raza")  # one word is not enough to identify a person
    assert not names_match("", "Ali Raza")
