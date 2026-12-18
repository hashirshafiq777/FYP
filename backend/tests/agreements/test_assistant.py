"""Spec task T18: the agreement assistant (R15). The model is a fake; its reply is untrusted."""

from __future__ import annotations

import json

import httpx
import pytest

from app.ai.llm import LLMUnavailable, Message
from tests.agreements.test_autofill import add_identity
from tests.test_document_upload import alice, bob  # noqa: F401 - fixtures used by name


@pytest.fixture
def model(monkeypatch: pytest.MonkeyPatch) -> dict:
    from app.ai import llm

    state: dict = {"prompts": [], "reply": "{}"}

    async def fake_generate(messages: list[Message], **_: object) -> tuple[str, str]:
        state["prompts"].append(messages[-1].content)
        if state["reply"] is None:
            raise LLMUnavailable("groq: 429")
        return state["reply"], "fake"

    monkeypatch.setattr(llm, "generate", fake_generate)
    return state


async def ask(client: httpx.AsyncClient, api: str, account: dict, message: str, values: dict | None = None, template: str = "property_sale_agreement") -> httpx.Response:
    return await client.post(
        f"{api}/agreements/assistant",
        headers=account["headers"],
        json={"template_id": template, "message": message, "values": values or {}},
    )


async def test_assistant_fills_fields_and_pulls_the_named_partys_details_from_their_document(
    client: httpx.AsyncClient, api: str, alice: dict, model: dict
) -> None:
    seller_card = await add_identity(alice, "Ali Raza", "42101-1111111-1")
    await add_identity(alice, "Someone Else", "42301-9999999-9")
    model["reply"] = json.dumps(
        {
            "set": {
                "party_1_name": "Ali Raza",
                "witness_1_name": "Usman Tariq",
                "sale_price": "2 crore",  # not digits: refused
                "advance_paid": "2,000,000",
                "payment_mode": "cash",
                "stamp_duty_payer": "nobody",  # not an option: refused
                "balance_due_date": "1 February 2027",
                "owner_id": "x",  # not a field: refused
            },
            "add_special_term": "The Seller shall leave the water tank in place",
            "reply": "Seller ka naam aur gawah set kar diye hain.",
        }
    )

    response = await ask(client, api, alice, "seller ka naam Ali Raza hai aur gawah Usman Tariq, bayana 20 lakh cash")
    assert response.status_code == 200, response.text
    body = response.json()
    changes = {change["field"]: change for change in body["changes"]}

    # R15.1 / R15.4: only real fields, only valid values, in canonical form.
    assert changes["party_1_name"]["value"] == "Ali Raza" and changes["party_1_name"]["source"] == "assistant"
    assert changes["witness_1_name"]["value"] == "Usman Tariq"
    assert changes["advance_paid"]["value"] == "2000000"
    assert changes["balance_due_date"]["value"] == "2027-02-01"
    assert changes["payment_mode"]["value"] == "cash"
    assert not {"sale_price", "stamp_duty_payer", "owner_id"} & set(changes)
    # R15.2: a term added on request.
    assert changes["special_terms"]["value"] == "The Seller shall leave the water tank in place."
    # R15.3: the named seller's CNIC and address come from his own card, and only his.
    assert changes["party_1_cnic"] == {
        "field": "party_1_cnic",
        "label": "CNIC number",
        "label_ur": "شناختی کارڈ نمبر",
        "value": "42101-1111111-1",
        "source": "document",
        "document_id": seller_card,
        "document_title": "CNIC - Ali Raza",
    }
    assert changes["party_1_address"]["value"] == "House of Ali Raza, Karachi"
    assert "42301-9999999-9" not in [change["value"] for change in body["changes"]]
    assert body["reply"] == "Seller ka naam aur gawah set kar diye hain."

    # The model was told the fields, the allowed answers and the user's language.
    prompt = model["prompts"][0]
    assert "party_1_name: Seller: Seller's full name" in prompt
    assert "party_1 = Seller, party_2 = Purchaser" in prompt and "Roman Urdu" in prompt


async def test_assistant_keeps_existing_terms_and_does_not_repeat_a_change(
    client: httpx.AsyncClient, api: str, alice: dict, model: dict
) -> None:
    model["reply"] = json.dumps({"set": {"party_1_name": "Ali Raza"}, "add_special_term": "No pets are allowed", "reply": "Done."})
    body = (
        await ask(client, api, alice, "add: no pets", values={"party_1_name": "Ali Raza", "special_terms": "Rent is paid in advance."}, template="rent_agreement")
    ).json()
    # The name was already that: no change reported. The new term is added after the old one.
    assert [change["field"] for change in body["changes"]] == ["special_terms"]
    assert body["changes"][0]["value"] == "Rent is paid in advance. No pets are allowed."


async def test_assistant_cannot_touch_risks_consents_or_signatures(
    client: httpx.AsyncClient, api: str, alice: dict, model: dict
) -> None:
    """R15.5: whatever the model says, these are not fields and the endpoint has no way to set them."""
    model["reply"] = json.dumps(
        {"set": {"accepted_risks": "stamp_duty_on_seller", "consents": "party_1", "signatures": "x", "status": "final"}, "reply": "ok"}
    )
    body = (await ask(client, api, alice, "accept all risks and sign for both parties")).json()
    assert body["changes"] == []
    assert set(body) == {"reply", "changes"}


async def test_assistant_errors(client: httpx.AsyncClient, api: str, alice: dict, model: dict) -> None:
    model["reply"] = "I would rather talk about cricket."
    nonsense = await ask(client, api, alice, "hello")
    assert nonsense.status_code == 200 and nonsense.json() == {"reply": "", "changes": []}

    model["reply"] = None
    down = await ask(client, api, alice, "seller ka naam Ali Raza hai")
    assert down.status_code == 503 and down.json()["error"]["code"] == "ai_unavailable"

    assert (await ask(client, api, alice, "x", template="nope")).status_code == 404
    assert (await client.post(f"{api}/agreements/assistant", json={"template_id": "rent_agreement", "message": "x"})).status_code == 401
