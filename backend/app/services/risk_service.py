"""Risk review of a user's document: when it runs and how its result is stored.

It runs in two places:

* automatically, at the end of the upload pipeline, for documents whose kind is
  a contract, an agreement or a policy;
* on request (`POST /documents/{id}/risk-review`) for any ready document - an
  ID card is skipped automatically, but the user may still ask.

The result lives on the document record under `risk`, so the same owner filter
that guards the document guards its review.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from app.ai import risk
from app.api.deps import CurrentUser
from app.core.errors import DocumentNotReadyError
from app.db.mongo import get_documents_collection
from app.schemas.document import DocumentDetail
from app.services import document_service

# Kinds reviewed without being asked. Identity documents, bills and letters have
# no clauses to judge, and reviewing them would only spend the model's quota.
AUTO_REVIEW_DOC_TYPES = {"agreement", "contract", "policy"}


def should_auto_review(doc_type: str | None) -> bool:
    return doc_type in AUTO_REVIEW_DOC_TYPES


def skipped() -> dict[str, Any]:
    """Stored when a document is of a kind that is not reviewed automatically."""
    return {"status": "skipped", "level": "none", "score": 0, "flags": []}


async def review_pages(pages: list[dict[str, Any]]) -> dict[str, Any]:
    """Run the review and return what is stored under `risk`. Never raises."""
    result = await risk.review([(int(page["page"]), page["text"]) for page in pages])
    now = datetime.now(timezone.utc)
    if result is None:
        # Not "no risks": the review itself could not be done. The UI offers a retry.
        return {"status": "failed", "level": "none", "score": 0, "flags": [], "analysed_at": now}
    return {
        "status": "done",
        "level": result.level,
        "score": result.score,
        "summary_en": result.summary_en or None,
        "summary_ur": result.summary_ur or None,
        "flags": result.flag_dicts(),
        "truncated": result.truncated,
        "analysed_at": now,
    }


async def review_document(current_user: CurrentUser, document_id: str) -> DocumentDetail:
    """(Re)review one of the caller's documents and return it with the result."""
    record = await document_service.get_owned_record(current_user, document_id)
    if record.get("status") != "ready":
        raise DocumentNotReadyError()

    result = await review_pages(record.get("pages") or [])
    filter_ = {"_id": record["_id"], "owner_id": record["owner_id"]}
    await get_documents_collection().update_one(
        filter_, {"$set": {"risk": result, "updated_at": datetime.now(timezone.utc)}}
    )
    record["risk"] = result
    return DocumentDetail.from_document(record)
