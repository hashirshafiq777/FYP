"""Spec tasks T2 and T6: template routes, saving, finalising, listing, deleting, privacy (R1, R2.4, R4.4, R5)."""

from __future__ import annotations

import httpx
from bson import ObjectId

from tests.agreements.test_templates_and_rendering import RENT_VALUES
from tests.test_document_upload import alice, bob  # noqa: F401 - fixtures used by name


async def create(client: httpx.AsyncClient, api: str, account: dict, **body: object) -> httpx.Response:
    return await client.post(f"{api}/agreements", headers=account["headers"], json={"template_id": "rent_agreement", **body})


# ------------------------------------------------------------------ templates


async def test_templates_are_listed_and_described(client: httpx.AsyncClient, api: str, alice: dict) -> None:
    listing = await client.get(f"{api}/agreements/templates", headers=alice["headers"])
    assert listing.status_code == 200, listing.text
    assert [item["id"] for item in listing.json()] == [
        "rent_agreement",
        "employment_contract",
        "service_agreement",
        "non_disclosure_agreement",
    ]
    assert all(item["title"] and item["title_ur"] and item["description_ur"] for item in listing.json())

    detail = (await client.get(f"{api}/agreements/templates/rent_agreement", headers=alice["headers"])).json()
    assert detail["party_1"] == "Landlord" and detail["party_2_ur"]
    assert [section["key"] for section in detail["sections"]][:3] == ["agreement", "party_1", "party_2"]
    cnic = next(field for field in detail["fields"] if field["key"] == "party_2_cnic")
    assert cnic == {
        "key": "party_2_cnic",
        "label": "CNIC number",
        "label_ur": "شناختی کارڈ نمبر",
        "section": "party_2",
        "kind": "cnic",
        "required": True,
        "party": "party_2",
        "hint": "Format: 12345-1234567-1",
        "hint_ur": "طریقہ: 12345-1234567-1",
    }

    assert (await client.get(f"{api}/agreements/templates/nope", headers=alice["headers"])).status_code == 404
    assert (await client.get(f"{api}/agreements/templates")).status_code == 401


# -------------------------------------------------------------------- preview


async def test_preview_renders_without_saving_and_reports_bad_values(
    client: httpx.AsyncClient, api: str, alice: dict
) -> None:
    from app.db.mongo import get_agreements_collection

    response = await client.post(
        f"{api}/agreements/preview",
        headers=alice["headers"],
        json={"template_id": "rent_agreement", "values": {**RENT_VALUES, "party_1_cnic": "123"}},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["errors"] == {"party_1_cnic": "invalid_cnic"}
    # The invalid CNIC is not printed into the agreement; a blank is.
    assert "holding CNIC No. __________" in body["rendered"]["preamble"]
    assert body["rendered"]["missing"] == ["party_1_cnic"]
    assert body["rendered"]["clauses"][0]["number"] == 1
    assert await get_agreements_collection().count_documents({}) == 0  # R4.4


# ---------------------------------------------------------- save and finalise


async def test_draft_can_be_saved_incomplete_then_completed_and_finalised(
    client: httpx.AsyncClient, api: str, alice: dict
) -> None:
    created = await create(client, api, alice, values={"party_1_name": "Ali Raza", "party_2_name": "Bilal Ahmed"})
    assert created.status_code == 201, created.text
    draft = created.json()
    assert draft["status"] == "draft"
    assert draft["title"] == "Rent Agreement - Ali Raza and Bilal Ahmed"  # built from the parties
    assert draft["missing_count"] > 5 and draft["template_title_ur"]
    agreement_id = draft["id"]

    # R2.4: an incomplete agreement cannot be marked final.
    early = await client.put(f"{api}/agreements/{agreement_id}", headers=alice["headers"], json={"status": "final"})
    assert early.status_code == 422
    assert early.json()["error"]["code"] == "agreement_incomplete"

    completed = await client.put(
        f"{api}/agreements/{agreement_id}",
        headers=alice["headers"],
        json={
            "values": RENT_VALUES,
            "sources": {
                "party_2_name": {"document_id": str(ObjectId()), "document_title": "CNIC - Bilal", "method": "fields"},
                "security_deposit": {"document_id": str(ObjectId()), "document_title": "Old lease", "method": "text"},
            },
            "status": "final",
        },
    )
    assert completed.status_code == 200, completed.text
    body = completed.json()
    assert body["status"] == "final" and body["missing_count"] == 0 and body["errors"] == {}
    assert "Rs. 45,000" in " ".join(clause["text"] for clause in body["rendered"]["clauses"])
    # R5.4: the source is remembered, but only for a field that has a value.
    assert list(body["sources"]) == ["party_2_name"]
    assert body["sources"]["party_2_name"]["document_title"] == "CNIC - Bilal"

    # Removing a required value from a final agreement makes it a draft again.
    reopened = await client.put(
        f"{api}/agreements/{agreement_id}",
        headers=alice["headers"],
        json={"values": {**RENT_VALUES, "monthly_rent": ""}},
    )
    assert reopened.json()["status"] == "draft" and reopened.json()["missing_count"] == 1

    # A title the user sets is kept when the values change.
    renamed = await client.put(f"{api}/agreements/{agreement_id}", headers=alice["headers"], json={"title": "Gulshan house"})
    assert renamed.json()["title"] == "Gulshan house"
    again = await client.put(
        f"{api}/agreements/{agreement_id}", headers=alice["headers"], json={"values": {**RENT_VALUES, "party_1_name": "Someone"}}
    )
    assert again.json()["title"] == "Gulshan house"


async def test_list_is_newest_first_and_delete_removes(client: httpx.AsyncClient, api: str, alice: dict) -> None:
    first = (await create(client, api, alice, title="First")).json()["id"]
    second = (await create(client, api, alice, title="Second")).json()["id"]
    await client.put(f"{api}/agreements/{first}", headers=alice["headers"], json={"values": {"purpose": "residential"}})

    listing = (await client.get(f"{api}/agreements", headers=alice["headers"])).json()
    assert listing["total"] == 2
    assert [item["title"] for item in listing["items"]] == ["First", "Second"]  # last changed comes first
    assert "values" not in listing["items"][0] and "rendered" not in listing["items"][0]

    assert (await client.delete(f"{api}/agreements/{second}", headers=alice["headers"])).status_code == 204
    assert (await client.get(f"{api}/agreements/{second}", headers=alice["headers"])).status_code == 404
    assert (await client.get(f"{api}/agreements", headers=alice["headers"])).json()["total"] == 1


async def test_unknown_template_and_bad_ids(client: httpx.AsyncClient, api: str, alice: dict) -> None:
    assert (await client.post(f"{api}/agreements", headers=alice["headers"], json={"template_id": "nope"})).status_code == 404
    assert (await client.get(f"{api}/agreements/not-an-id", headers=alice["headers"])).status_code == 404
    assert (await client.post(f"{api}/agreements", json={"template_id": "rent_agreement"})).status_code == 401
    # The owner can never be set from the request body.
    forged = await client.post(
        f"{api}/agreements",
        headers=alice["headers"],
        json={"template_id": "rent_agreement", "owner_id": str(ObjectId())},
    )
    assert forged.status_code == 422


# -------------------------------------------------------------------- privacy


async def test_agreements_are_private_to_their_owner(
    client: httpx.AsyncClient, api: str, alice: dict, bob: dict
) -> None:
    agreement_id = (await create(client, api, alice, values=RENT_VALUES)).json()["id"]

    assert (await client.get(f"{api}/agreements", headers=bob["headers"])).json() == {"items": [], "total": 0}
    assert (await client.get(f"{api}/agreements/{agreement_id}", headers=bob["headers"])).status_code == 404
    assert (
        await client.put(f"{api}/agreements/{agreement_id}", headers=bob["headers"], json={"title": "Mine now"})
    ).status_code == 404
    assert (
        await client.get(f"{api}/agreements/{agreement_id}/export?format=pdf", headers=bob["headers"])
    ).status_code == 404
    assert (await client.delete(f"{api}/agreements/{agreement_id}", headers=bob["headers"])).status_code == 404

    mine = await client.get(f"{api}/agreements/{agreement_id}", headers=alice["headers"])
    assert mine.status_code == 200 and mine.json()["values"]["party_1_name"] == "Ali Raza"
