"""Dashboard summary: real figures from the caller's own records, and nobody else's."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import httpx
from bson import ObjectId

from tests.test_document_upload import alice, bob  # noqa: F401 - fixtures used by name


def _flag(category: str, severity: str) -> dict:
    return {"category": category, "severity": severity, "page": 1, "quote": "q", "reason_en": "r"}


async def seed(account: dict) -> dict:
    from app.db.mongo import (
        get_agreements_collection,
        get_conversations_collection,
        get_documents_collection,
        get_messages_collection,
    )

    owner = ObjectId(account["id"])
    now = datetime.now(timezone.utc)
    old = now - timedelta(days=30)

    lease = await get_documents_collection().insert_one(
        {
            "owner_id": owner, "title": "Lease", "status": "ready", "doc_type": "agreement", "language": "en",
            "pages": [{"page": 1, "text": "secret page text", "method": "text"}],
            "risk": {"status": "done", "level": "high", "score": 75,
                     "flags": [_flag("termination", "high"), _flag("penalties", "medium"), _flag("termination", "medium")]},
            "created_at": now, "updated_at": now,
        }
    )
    await get_documents_collection().insert_many(
        [
            {"owner_id": owner, "title": "کرایہ نامہ", "status": "ready", "doc_type": "agreement", "language": "ur",
             "risk": {"status": "done", "level": "high", "score": 30, "flags": [_flag("penalties", "high")]},
             "created_at": old, "updated_at": old},
            {"owner_id": owner, "title": "CNIC", "status": "ocr", "doc_type": "identity", "language": "en",
             "risk": {"status": "skipped", "level": "none", "score": 0, "flags": []}, "created_at": old, "updated_at": old},
        ]
    )
    conversation = await get_conversations_collection().insert_one(
        {"owner_id": owner, "title": "Notice period?", "mode": "document", "language": "roman-ur",
         "created_at": now, "updated_at": now}
    )
    await get_messages_collection().insert_many(
        [
            {"owner_id": owner, "conversation_id": conversation.inserted_id, "role": "user", "content": "Notice?", "created_at": old},
            {"owner_id": owner, "conversation_id": conversation.inserted_id, "role": "assistant",
             "content": "**Two months** notice is needed [p. 2].", "created_at": old},
            {"owner_id": owner, "conversation_id": conversation.inserted_id, "role": "user", "content": "Aur deposit?", "created_at": now},
            {"owner_id": owner, "conversation_id": conversation.inserted_id, "role": "assistant",
             "content": "The deposit is **Rs. 90,000** " + "and more words " * 30, "created_at": now},
        ]
    )
    agreement = await get_agreements_collection().insert_one(
        {"owner_id": owner, "template_id": "rent_agreement", "title": "Gulshan house", "status": "final",
         "values": {"party_1_name": "Ali"}, "created_at": now, "updated_at": now}
    )
    return {"lease": str(lease.inserted_id), "agreement": str(agreement.inserted_id)}


async def test_dashboard_reports_the_callers_real_figures(client: httpx.AsyncClient, api: str, alice: dict) -> None:
    ids = await seed(alice)

    response = await client.get(f"{api}/dashboard", headers=alice["headers"])
    assert response.status_code == 200, response.text
    body = response.json()

    assert body["stats"] == {
        "documents": {"value": 3, "this_week": 1},
        "questions": {"value": 2, "this_week": 1},  # the user's own messages only
        "agreements": {"value": 1, "this_week": 1},
        "high_risk_clauses": {"value": 2, "this_week": 1},
    }
    assert body["risk"] == {"high": 2, "medium": 2, "low": 0}
    # Most flagged first; each category carries the worst severity seen in it.
    assert body["categories"] == [
        {"category": "termination", "count": 2, "level": "high"},
        {"category": "penalties", "count": 2, "level": "high"},
    ]

    newest = body["documents"][0]
    assert newest["id"] == ids["lease"] and newest["risk_level"] == "high" and newest["doc_type"] == "agreement"
    assert {doc["status"] for doc in body["documents"]} == {"ready", "ocr"}
    assert "pages" not in newest and "secret page text" not in response.text  # never the document text

    chat = body["conversations"][0]
    assert chat["title"] == "Notice period?" and chat["language"] == "roman-ur"
    # The latest answer, as plain words, shortened.
    assert chat["snippet"].startswith("The deposit is Rs. 90,000") and chat["snippet"].endswith("…")
    assert len(chat["snippet"]) <= 141

    assert body["agreements"] == [
        {"id": ids["agreement"], "template_id": "rent_agreement", "title": "Gulshan house", "status": "final",
         "updated_at": body["agreements"][0]["updated_at"]}
    ]


async def test_dashboard_is_empty_for_a_new_account_and_private(
    client: httpx.AsyncClient, api: str, alice: dict, bob: dict
) -> None:
    await seed(alice)

    body = (await client.get(f"{api}/dashboard", headers=bob["headers"])).json()
    assert body["stats"]["documents"] == {"value": 0, "this_week": 0}
    assert body["stats"]["high_risk_clauses"]["value"] == 0
    assert body["risk"] == {"high": 0, "medium": 0, "low": 0}
    assert body["categories"] == [] and body["documents"] == []
    assert body["conversations"] == [] and body["agreements"] == []

    assert (await client.get(f"{api}/dashboard")).status_code == 401
