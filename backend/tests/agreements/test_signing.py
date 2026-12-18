"""Spec tasks T15 and T16: consent, signatures and what "final" requires (R11.3, R12, R13)."""

from __future__ import annotations

import base64
import io

import httpx

from tests.agreements.test_risk_rules import PROPERTY
from tests.test_document_upload import alice, bob  # noqa: F401 - fixtures used by name


def png_data_url() -> str:
    """A small drawn "signature", as the browser's canvas would send it."""
    from PIL import Image, ImageDraw

    image = Image.new("RGBA", (300, 100), (255, 255, 255, 0))
    ImageDraw.Draw(image).line((10, 80, 100, 20, 200, 70, 290, 30), fill=(0, 0, 120, 255), width=3)
    out = io.BytesIO()
    image.save(out, format="PNG")
    return "data:image/png;base64," + base64.b64encode(out.getvalue()).decode("ascii")


async def create(client: httpx.AsyncClient, api: str, account: dict, values: dict, **extra: object) -> dict:
    response = await client.post(
        f"{api}/agreements",
        headers=account["headers"],
        json={"template_id": "property_sale_agreement", "values": values, **extra},
    )
    assert response.status_code == 201, response.text
    return response.json()


async def put(client: httpx.AsyncClient, api: str, account: dict, agreement_id: str, **body: object) -> httpx.Response:
    return await client.put(f"{api}/agreements/{agreement_id}", headers=account["headers"], json=body)


async def consent(client: httpx.AsyncClient, api: str, account: dict, agreement_id: str, party: str, accepted: bool = True) -> httpx.Response:
    return await client.post(
        f"{api}/agreements/{agreement_id}/consent", headers=account["headers"], json={"party": party, "accepted": accepted}
    )


async def sign(client: httpx.AsyncClient, api: str, account: dict, agreement_id: str, role: str, name: str = "Ali Raza", image: str | None = "png") -> httpx.Response:
    return await client.post(
        f"{api}/agreements/{agreement_id}/signatures",
        headers=account["headers"],
        json={"role": role, "name": name, "image": png_data_url() if image == "png" else image},
    )


async def test_the_road_to_final_one_blocker_at_a_time(client: httpx.AsyncClient, api: str, alice: dict) -> None:
    # A seller who has agreed to pay the purchaser's stamp duty.
    agreement = await create(client, api, alice, {**PROPERTY, "stamp_duty_payer": "party_1"})
    agreement_id = agreement["id"]
    assert agreement["rendered"]["risk_state"] == "open"
    assert agreement["blockers"] == ["open_risks", "consent_party_1", "consent_party_2", "signature_party_1", "signature_party_2"]

    # 1. An open risk blocks everything else (R11.3).
    blocked = await put(client, api, alice, agreement_id, status="final")
    assert blocked.status_code == 422 and blocked.json()["error"]["code"] == "agreement_blocked_open_risks"

    # 2. The seller accepts it knowingly: it becomes a signed clause.
    accepted = (await put(client, api, alice, agreement_id, accepted_risks=["stamp_duty_on_seller", "not_a_rule"])).json()
    assert accepted["accepted_risks"] == ["stamp_duty_on_seller"]
    assert accepted["rendered"]["risk_state"] == "accepted"
    ack = next(c for c in accepted["rendered"]["clauses"] if c["heading"] == "Acknowledgement by the Seller")
    assert ack["sign"] == ["party_1"]
    assert accepted["blockers"][0] == "consent_party_1"

    # 3. Each party sees its own terms and ticks its own box (R12).
    assert any("Rs. 20,000,000" in term for term in accepted["rendered"]["party_1_terms"])
    assert accepted["rendered"]["party_1_terms"] != accepted["rendered"]["party_2_terms"]
    assert (await put(client, api, alice, agreement_id, status="final")).json()["error"]["code"] == "agreement_blocked_consent_party_1"
    first = (await consent(client, api, alice, agreement_id, "party_1")).json()
    assert first["consents"]["party_1"] and first["consents"]["party_2"] is None
    assert (await put(client, api, alice, agreement_id, status="final")).json()["error"]["code"] == "agreement_blocked_consent_party_2"
    await consent(client, api, alice, agreement_id, "party_2")

    # 4. Both parties sign; witnesses may sign on screen or on paper (R13.2).
    assert (await put(client, api, alice, agreement_id, status="final")).json()["error"]["code"] == "agreement_blocked_signature_party_1"
    assert (await sign(client, api, alice, agreement_id, "party_1", "Ali Raza")).status_code == 200
    signed = (await sign(client, api, alice, agreement_id, "party_2", "Bilal Ahmed")).json()
    assert signed["blockers"] == []
    assert signed["signatures"]["party_2"]["name"] == "Bilal Ahmed" and signed["signatures"]["party_2"]["signed_at"]
    await sign(client, api, alice, agreement_id, "witness_1", "Usman Tariq")

    # 5. Now, and only now, it can be final.
    final = await put(client, api, alice, agreement_id, status="final")
    assert final.status_code == 200, final.text
    assert final.json()["status"] == "final"
    assert set(final.json()["signatures"]) == {"party_1", "party_2", "witness_1"}


async def test_changing_the_text_clears_consents_and_signatures(client: httpx.AsyncClient, api: str, alice: dict) -> None:
    agreement_id = (await create(client, api, alice, PROPERTY))["id"]
    for party in ("party_1", "party_2"):
        await consent(client, api, alice, agreement_id, party)
        await sign(client, api, alice, agreement_id, party)
    assert (await put(client, api, alice, agreement_id, status="final")).json()["status"] == "final"

    # Renaming the agreement does not change its text: everything stands.
    renamed = (await put(client, api, alice, agreement_id, title="Gulshan plot")).json()
    assert renamed["status"] == "final" and len(renamed["signatures"]) == 2

    # Saving the same values again is not a change either.
    same = (await put(client, api, alice, agreement_id, values=PROPERTY)).json()
    assert same["status"] == "final" and len(same["signatures"]) == 2

    # A different price is a different agreement: the earlier consent and signatures are void (R13.4).
    changed = (await put(client, api, alice, agreement_id, values={**PROPERTY, "sale_price": "25000000"})).json()
    assert changed["status"] == "draft"
    assert changed["signatures"] == {} and changed["consents"] == {"party_1": None, "party_2": None}
    assert changed["blockers"][:2] == ["consent_party_1", "consent_party_2"]


async def test_withdrawing_a_consent_or_a_party_signature_reopens_a_final_agreement(
    client: httpx.AsyncClient, api: str, alice: dict
) -> None:
    agreement_id = (await create(client, api, alice, PROPERTY))["id"]
    for party in ("party_1", "party_2"):
        await consent(client, api, alice, agreement_id, party)
        await sign(client, api, alice, agreement_id, party)
    await put(client, api, alice, agreement_id, status="final")

    unticked = (await consent(client, api, alice, agreement_id, "party_2", accepted=False)).json()
    assert unticked["status"] == "draft" and unticked["blockers"] == ["consent_party_2"]

    await consent(client, api, alice, agreement_id, "party_2")
    await put(client, api, alice, agreement_id, status="final")
    removed = (await sign(client, api, alice, agreement_id, "party_1", image=None)).json()
    assert removed["status"] == "draft" and "party_1" not in removed["signatures"]


async def test_a_signature_must_be_a_real_drawn_image_with_a_name(client: httpx.AsyncClient, api: str, alice: dict) -> None:
    agreement_id = (await create(client, api, alice, PROPERTY))["id"]

    assert (await sign(client, api, alice, agreement_id, "party_1", name="   ")).status_code == 422
    assert (await sign(client, api, alice, agreement_id, "party_1", image="data:text/html;base64,PHNjcmlwdD4=")).status_code == 422
    fake_png = "data:image/png;base64," + base64.b64encode(b"<script>alert(1)</script>" * 10).decode("ascii")
    assert (await sign(client, api, alice, agreement_id, "party_1", image=fake_png)).status_code == 422
    assert (await sign(client, api, alice, agreement_id, "notary")).status_code == 422
    assert (await client.get(f"{api}/agreements/{agreement_id}", headers=alice["headers"])).json()["signatures"] == {}


async def test_consent_and_signing_are_private(client: httpx.AsyncClient, api: str, alice: dict, bob: dict) -> None:
    agreement_id = (await create(client, api, alice, PROPERTY))["id"]

    assert (await consent(client, api, bob, agreement_id, "party_1")).status_code == 404
    assert (await sign(client, api, bob, agreement_id, "party_1")).status_code == 404
    assert (await client.post(f"{api}/agreements/{agreement_id}/consent", json={"party": "party_1", "accepted": True})).status_code == 401
    mine = (await client.get(f"{api}/agreements/{agreement_id}", headers=alice["headers"])).json()
    assert mine["consents"] == {"party_1": None, "party_2": None} and mine["signatures"] == {}


async def test_preview_shows_risks_live_without_saving(client: httpx.AsyncClient, api: str, alice: dict) -> None:
    """R10.5: the flags come back with every preview, and follow the accepted list."""
    body = {"template_id": "property_sale_agreement", "values": {**PROPERTY, "possession_timing": "on_signing"}}
    open_ = (await client.post(f"{api}/agreements/preview", headers=alice["headers"], json=body)).json()["rendered"]
    assert open_["risk_state"] == "open"
    flag = open_["risks"][0]
    assert flag["id"] == "possession_before_full_payment" and flag["severity"] == "high"
    assert flag["protects"] == "party_1" and flag["protects_label"] == "Seller" and flag["protects_label_ur"]
    assert flag["status"] == "open" and flag["blocks"] and flag["can_accept"]
    assert flag["title_ur"] and flag["detail_ur"] and flag["advice"] and flag["question"]
    assert flag["fields"] == ["possession_timing", "advance_paid", "sale_price"]

    accepted = (
        await client.post(
            f"{api}/agreements/preview",
            headers=alice["headers"],
            json={**body, "accepted_risks": ["possession_before_full_payment"]},
        )
    ).json()["rendered"]
    assert accepted["risk_state"] == "accepted" and accepted["risks"][0]["status"] == "accepted"

    clear = (
        await client.post(
            f"{api}/agreements/preview",
            headers=alice["headers"],
            json={"template_id": "property_sale_agreement", "values": PROPERTY},
        )
    ).json()["rendered"]
    assert clear["risk_state"] == "clear" and clear["risks"] == []


async def test_exported_file_carries_the_signatures_and_the_record(client: httpx.AsyncClient, api: str, alice: dict) -> None:
    import unicodedata

    import docx
    import pymupdf

    agreement_id = (
        await create(client, api, alice, {**PROPERTY, "stamp_duty_payer": "party_1"}, accepted_risks=["stamp_duty_on_seller"])
    )["id"]
    await consent(client, api, alice, agreement_id, "party_1")
    await sign(client, api, alice, agreement_id, "party_1", "Ali Raza")
    await sign(client, api, alice, agreement_id, "witness_2", "Kamran Akmal")

    pdf = await client.get(f"{api}/agreements/{agreement_id}/export?format=pdf", headers=alice["headers"])
    assert pdf.status_code == 200, pdf.text
    document = pymupdf.open(stream=pdf.content, filetype="pdf")
    text = " ".join(unicodedata.normalize("NFKC", " ".join(page.get_text() for page in document)).split())
    # The seller's signature appears twice (under his acknowledgement and at the end), the witness's once.
    # (counted as placements on the page: identical images are stored once in a PDF)
    assert sum(len(page.get_image_info()) for page in document) == 3
    assert "Acknowledgement by the Seller" in text
    assert "The Seller confirmed on" in text and "has read and accepts the terms" in text
    assert "Seller (Ali Raza): signed electronically on" in text
    assert "Witness of the Purchaser (Kamran Akmal): signed electronically on" in text
    assert "simple electronic signatures" in text  # R13.5: said plainly

    word = await client.get(f"{api}/agreements/{agreement_id}/export?format=docx", headers=alice["headers"])
    assert word.status_code == 200
    parsed = docx.Document(io.BytesIO(word.content))
    assert len(parsed.inline_shapes) == 3
    assert any("signed electronically" in paragraph.text for paragraph in parsed.paragraphs)
