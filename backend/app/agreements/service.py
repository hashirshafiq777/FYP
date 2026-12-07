"""Saved agreements: create, list, read, update, delete, export.

Same ownership rule as documents and conversations: every query is built by
`_owned_filter`, which always names the owner, and another user's agreement is
a 404, never a 403 (R5.3).

Only the form values are stored. The agreement text is rendered from them each
time, so a saved agreement cannot disagree with its own form.
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import Any

from bson import ObjectId
from bson.errors import InvalidId
from pymongo import ReturnDocument

from app.agreements import exporter, renderer, validation
from app.agreements.schemas import (
    AgreementCreate,
    AgreementDetail,
    AgreementPublic,
    AgreementUpdate,
    FieldSource,
    PreviewResponse,
    Rendered,
    source_dicts,
)
from app.agreements.templates import Template, get_template
from app.api.deps import CurrentUser
from app.core.errors import AppError, ResourceNotFoundError
from app.db.mongo import get_agreements_collection

MAX_PAGE_SIZE = 100


class AgreementIncompleteError(AppError):
    """Marking an agreement final while required fields are empty or invalid (R2.4)."""

    status_code = 422
    code = "agreement_incomplete"
    message = "Fill every required field correctly before marking the agreement final."


def require_template(template_id: str) -> Template:
    template = get_template(template_id)
    if template is None:
        raise ResourceNotFoundError("Agreement template not found.")
    return template


def _owned_filter(current_user: CurrentUser, agreement_id: str | None = None) -> dict[str, Any]:
    query: dict[str, Any] = {"owner_id": ObjectId(current_user.id)}
    if agreement_id is not None:
        try:
            query["_id"] = ObjectId(agreement_id)
        except (InvalidId, TypeError):
            raise ResourceNotFoundError("Agreement not found.") from None
    return query


# --------------------------------------------------------------- conversions


def _public_fields(record: dict[str, Any], template: Template, missing_count: int) -> dict[str, Any]:
    return {
        "id": str(record["_id"]),
        "template_id": template.id,
        "template_title": template.title,
        "template_title_ur": template.title_ur,
        "title": record.get("title") or template.title,
        "status": record.get("status", "draft"),
        "missing_count": missing_count,
        "created_at": record["created_at"],
        "updated_at": record.get("updated_at", record["created_at"]),
    }


def _to_public(record: dict[str, Any]) -> AgreementPublic | None:
    """None for a record whose template no longer exists (it is left out of lists)."""
    template = get_template(record.get("template_id", ""))
    if template is None:
        return None
    missing = validation.missing_required(template, record.get("values") or {})
    return AgreementPublic(**_public_fields(record, template, len(missing)))


def _to_detail(record: dict[str, Any]) -> AgreementDetail:
    template = require_template(record.get("template_id", ""))
    values, errors = validation.clean_values(template, record.get("values") or {})
    valid = {key: value for key, value in values.items() if key not in errors}
    rendered = renderer.render(template, valid)
    return AgreementDetail(
        **_public_fields(record, template, len(rendered.missing)),
        values=values,
        sources={
            key: FieldSource(**source)
            for key, source in (record.get("sources") or {}).items()
            if key in values
        },
        errors=errors,
        rendered=Rendered.from_rendered(rendered),
    )


def _kept_sources(sources: dict[str, dict[str, Any]], values: dict[str, str]) -> dict[str, dict[str, Any]]:
    """A source note only makes sense for a field that still has a value."""
    return {key: source for key, source in sources.items() if values.get(key)}


# -------------------------------------------------------------------- preview


def preview(template_id: str, values: dict[str, str]) -> PreviewResponse:
    """Render without saving (R4.4). Invalid values are reported and shown as blanks."""
    template = require_template(template_id)
    cleaned, errors = validation.clean_values(template, values)
    valid = {key: value for key, value in cleaned.items() if key not in errors}
    return PreviewResponse(rendered=Rendered.from_rendered(renderer.render(template, valid)), errors=errors)


# ----------------------------------------------------------------------- CRUD


async def create_agreement(current_user: CurrentUser, payload: AgreementCreate) -> AgreementDetail:
    template = require_template(payload.template_id)
    values, _ = validation.clean_values(template, payload.values)
    now = datetime.now(timezone.utc)
    title = " ".join((payload.title or "").split())
    record: dict[str, Any] = {
        # Ownership comes from the session, never from the request body.
        "owner_id": ObjectId(current_user.id),
        "template_id": template.id,
        "title": title or renderer.default_title(template, values),
        # Replaced by a title built from the parties' names until the user sets one.
        "auto_title": not title,
        "values": values,
        "sources": _kept_sources(source_dicts(payload.sources), values),
        "status": "draft",
        "created_at": now,
        "updated_at": now,
    }
    result = await get_agreements_collection().insert_one(record)
    record["_id"] = result.inserted_id
    return _to_detail(record)


async def list_agreements(current_user: CurrentUser, *, limit: int = 50, skip: int = 0) -> tuple[list[AgreementPublic], int]:
    collection = get_agreements_collection()
    query = _owned_filter(current_user)
    capped = max(1, min(limit, MAX_PAGE_SIZE))
    cursor = collection.find(query).sort("updated_at", -1).skip(max(0, skip)).limit(capped)
    items = [item for item in [_to_public(record) async for record in cursor] if item is not None]
    total = await collection.count_documents(query)
    return items, total


async def _get_record(current_user: CurrentUser, agreement_id: str) -> dict[str, Any]:
    record = await get_agreements_collection().find_one(_owned_filter(current_user, agreement_id))
    if record is None:
        raise ResourceNotFoundError("Agreement not found.")
    return record


async def get_agreement(current_user: CurrentUser, agreement_id: str) -> AgreementDetail:
    return _to_detail(await _get_record(current_user, agreement_id))


async def update_agreement(current_user: CurrentUser, agreement_id: str, payload: AgreementUpdate) -> AgreementDetail:
    record = await _get_record(current_user, agreement_id)
    template = require_template(record["template_id"])

    changes: dict[str, Any] = {}
    values = record.get("values") or {}
    if payload.values is not None:
        values, _ = validation.clean_values(template, payload.values)
        changes["values"] = values
    sources = source_dicts(payload.sources) if payload.sources is not None else (record.get("sources") or {})
    changes["sources"] = _kept_sources(sources, values)

    if payload.title is not None:
        title = " ".join(payload.title.split())
        changes["title"] = title or renderer.default_title(template, values)
        changes["auto_title"] = not title
    elif record.get("auto_title", False) and payload.values is not None:
        changes["title"] = renderer.default_title(template, values)

    if payload.status == "final":
        _, errors = validation.clean_values(template, values)
        if errors or validation.missing_required(template, values):
            raise AgreementIncompleteError()
    if payload.status is not None:
        changes["status"] = payload.status
    elif payload.values is not None and record.get("status") == "final":
        # Editing a finalised agreement makes it a draft again: "final" must
        # always mean "checked as it now stands".
        _, errors = validation.clean_values(template, values)
        if errors or validation.missing_required(template, values):
            changes["status"] = "draft"

    changes["updated_at"] = datetime.now(timezone.utc)
    updated = await get_agreements_collection().find_one_and_update(
        _owned_filter(current_user, agreement_id), {"$set": changes}, return_document=ReturnDocument.AFTER
    )
    if updated is None:
        raise ResourceNotFoundError("Agreement not found.")
    return _to_detail(updated)


async def delete_agreement(current_user: CurrentUser, agreement_id: str) -> None:
    result = await get_agreements_collection().delete_one(_owned_filter(current_user, agreement_id))
    if result.deleted_count == 0:
        raise ResourceNotFoundError("Agreement not found.")


async def count_agreements_for_owner(current_user: CurrentUser) -> int:
    return await get_agreements_collection().count_documents(_owned_filter(current_user))


# --------------------------------------------------------------------- export


async def export_agreement(current_user: CurrentUser, agreement_id: str, fmt: str) -> tuple[bytes, str, str]:
    """(file bytes, MIME type, file name) for one of the caller's agreements."""
    record = await _get_record(current_user, agreement_id)
    template = require_template(record["template_id"])
    values, errors = validation.clean_values(template, record.get("values") or {})
    valid = {key: value for key, value in values.items() if key not in errors}
    # Building a Word file or a PDF is CPU work: keep the event loop free.
    data, mime = await asyncio.to_thread(exporter.export, renderer.render(template, valid), fmt)
    return data, mime, exporter.safe_filename(record.get("title") or template.title, fmt)
