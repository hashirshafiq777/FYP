"""Saved agreements: create, list, read, update, consent, sign, finalise, export.

Same ownership rule as documents and conversations: every query is built by
`_owned_filter`, which always names the owner, and another user's agreement is
a 404, never a 403 (R5.3).

Only the form values are stored. The agreement text is rendered from them each
time, so a saved agreement cannot disagree with its own form.

Phase 2 (design sections 13 and 14): an agreement also carries the risks its
parties accepted, their consents and their signatures. Consents and signatures
belong to one exact text, so any change to the values or to the accepted risks
clears them.
"""

from __future__ import annotations

import asyncio
import base64
import binascii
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
    ConsentRequest,
    FieldSource,
    PreviewResponse,
    Rendered,
    SignRequest,
    StoredSignature,
    source_dicts,
)
from app.agreements.templates import Template, get_template
from app.api.deps import CurrentUser
from app.core.errors import AppError, ResourceNotFoundError
from app.db.mongo import get_agreements_collection

MAX_PAGE_SIZE = 100
PNG_PREFIX = "data:image/png;base64,"
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
PARTIES = ("party_1", "party_2")


class AgreementIncompleteError(AppError):
    """Marking an agreement final while something still stands in the way (R2.4, R11.3, R12.2, R13.2)."""

    status_code = 422
    code = "agreement_incomplete"
    message = "This agreement cannot be marked final yet."

    def __init__(self, blockers: list[str]) -> None:
        # The first blocker is the code, so the page can say exactly what is left.
        super().__init__(f"Not ready to be final: {', '.join(blockers)}.", code=f"agreement_blocked_{blockers[0]}")
        self.blockers = blockers


class InvalidSignatureError(AppError):
    status_code = 422
    code = "invalid_signature"
    message = "The signature must be a drawn image with the signer's name."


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


# ----------------------------------------------------------------- rendering


def _render(template: Template, raw_values: dict[str, Any], accepted: list[str]):
    """(clean values, errors, rendered agreement) for stored or submitted values."""
    values, errors = validation.clean_values(template, raw_values)
    valid = {key: value for key, value in values.items() if key not in errors}
    return values, errors, renderer.render(template, valid, frozenset(accepted))


def _known_risks(template: Template, accepted: list[str]) -> list[str]:
    """Only ids of this template's acceptable rules; order kept, duplicates dropped."""
    allowed = {rule.id for rule in template.rules if rule.acceptance}
    return list(dict.fromkeys(risk for risk in accepted if risk in allowed))


def _blockers(rendered: renderer.RenderedAgreement, errors: dict[str, str], record: dict[str, Any]) -> list[str]:
    """What still stands between this agreement and "final", in the order to fix it."""
    blockers: list[str] = []
    if rendered.missing:
        blockers.append("missing_details")
    if errors:
        blockers.append("invalid_details")
    if rendered.risk_state == "open":
        blockers.append("open_risks")
    consents = record.get("consents") or {}
    signatures = record.get("signatures") or {}
    blockers += [f"consent_{party}" for party in PARTIES if not consents.get(party)]
    blockers += [f"signature_{party}" for party in PARTIES if party not in signatures]
    return blockers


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
    values, _ = validation.clean_values(template, record.get("values") or {})
    return AgreementPublic(**_public_fields(record, template, len(validation.missing_required(template, values))))


def _to_detail(record: dict[str, Any]) -> AgreementDetail:
    template = require_template(record.get("template_id", ""))
    accepted = _known_risks(template, record.get("accepted_risks") or [])
    values, errors, rendered = _render(template, record.get("values") or {}, accepted)
    consents = record.get("consents") or {}
    return AgreementDetail(
        **_public_fields(record, template, len(rendered.missing)),
        values=values,
        sources={
            key: FieldSource(**source)
            for key, source in (record.get("sources") or {}).items()
            if key in values
        },
        errors=errors,
        rendered=Rendered.from_rendered(rendered, template),
        accepted_risks=accepted,
        consents={party: consents.get(party) for party in PARTIES},
        signatures={
            role: StoredSignature(**signature)
            for role, signature in (record.get("signatures") or {}).items()
            if role in renderer.SIGNING_ROLES
        },
        blockers=_blockers(rendered, errors, record),
    )


def _kept_sources(sources: dict[str, dict[str, Any]], values: dict[str, str]) -> dict[str, dict[str, Any]]:
    """A source note only makes sense for a field that still has a value."""
    return {key: source for key, source in sources.items() if values.get(key)}


# -------------------------------------------------------------------- preview


def preview(template_id: str, values: dict[str, str], accepted_risks: list[str] | None = None) -> PreviewResponse:
    """Render without saving (R4.4). Invalid values are reported and shown as blanks."""
    template = require_template(template_id)
    _, errors, rendered = _render(template, values, _known_risks(template, accepted_risks or []))
    return PreviewResponse(rendered=Rendered.from_rendered(rendered, template), errors=errors)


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
        "accepted_risks": _known_risks(template, payload.accepted_risks),
        "consents": {},
        "signatures": {},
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
    # Signature images are not needed for a list entry.
    cursor = collection.find(query, {"signatures": 0}).sort("updated_at", -1).skip(max(0, skip)).limit(capped)
    items = [item for item in [_to_public(record) async for record in cursor] if item is not None]
    total = await collection.count_documents(query)
    return items, total


async def _get_record(current_user: CurrentUser, agreement_id: str) -> dict[str, Any]:
    record = await get_agreements_collection().find_one(_owned_filter(current_user, agreement_id))
    if record is None:
        raise ResourceNotFoundError("Agreement not found.")
    return record


async def _save(current_user: CurrentUser, agreement_id: str, changes: dict[str, Any]) -> AgreementDetail:
    changes["updated_at"] = datetime.now(timezone.utc)
    updated = await get_agreements_collection().find_one_and_update(
        _owned_filter(current_user, agreement_id), {"$set": changes}, return_document=ReturnDocument.AFTER
    )
    if updated is None:
        raise ResourceNotFoundError("Agreement not found.")
    return _to_detail(updated)


async def get_agreement(current_user: CurrentUser, agreement_id: str) -> AgreementDetail:
    return _to_detail(await _get_record(current_user, agreement_id))


async def update_agreement(current_user: CurrentUser, agreement_id: str, payload: AgreementUpdate) -> AgreementDetail:
    record = await _get_record(current_user, agreement_id)
    template = require_template(record["template_id"])

    changes: dict[str, Any] = {}
    old_values, _ = validation.clean_values(template, record.get("values") or {})
    old_accepted = _known_risks(template, record.get("accepted_risks") or [])
    values = old_values
    accepted = old_accepted
    if payload.values is not None:
        values, _ = validation.clean_values(template, payload.values)
        changes["values"] = values
    if payload.accepted_risks is not None:
        accepted = _known_risks(template, payload.accepted_risks)
        changes["accepted_risks"] = accepted
    sources = source_dicts(payload.sources) if payload.sources is not None else (record.get("sources") or {})
    changes["sources"] = _kept_sources(sources, values)

    # Consents and signatures were given for one exact text. If the text can
    # have changed, they no longer mean anything (R13.4).
    text_changed = values != old_values or accepted != old_accepted
    if text_changed:
        changes["consents"] = {}
        changes["signatures"] = {}
        record = {**record, "consents": {}, "signatures": {}}

    if payload.title is not None:
        title = " ".join(payload.title.split())
        changes["title"] = title or renderer.default_title(template, values)
        changes["auto_title"] = not title
    elif record.get("auto_title", False) and payload.values is not None:
        changes["title"] = renderer.default_title(template, values)

    _, errors, rendered = _render(template, values, accepted)
    blockers = _blockers(rendered, errors, record)
    if payload.status == "final" and blockers:
        raise AgreementIncompleteError(blockers)
    if payload.status is not None:
        changes["status"] = payload.status
    elif blockers and record.get("status") == "final":
        # "Final" must always mean "complete, consented and signed as it now stands".
        changes["status"] = "draft"

    return await _save(current_user, agreement_id, changes)


async def set_consent(current_user: CurrentUser, agreement_id: str, payload: ConsentRequest) -> AgreementDetail:
    """One party ticks or unticks "I have read and accept" (R12.2)."""
    record = await _get_record(current_user, agreement_id)
    consents = dict(record.get("consents") or {})
    if payload.accepted:
        consents[payload.party] = datetime.now(timezone.utc)
    else:
        consents.pop(payload.party, None)
    changes: dict[str, Any] = {"consents": consents}
    if not payload.accepted and record.get("status") == "final":
        changes["status"] = "draft"
    return await _save(current_user, agreement_id, changes)


def _check_png(image: str) -> None:
    """The image must really be a PNG data URL, not arbitrary text labelled as one."""
    if not image.startswith(PNG_PREFIX):
        raise InvalidSignatureError()
    try:
        data = base64.b64decode(image[len(PNG_PREFIX) :], validate=True)
    except (binascii.Error, ValueError):
        raise InvalidSignatureError() from None
    if not data.startswith(PNG_MAGIC) or len(data) < 100:
        raise InvalidSignatureError()


async def set_signature(current_user: CurrentUser, agreement_id: str, payload: SignRequest) -> AgreementDetail:
    """Store or remove one signature (R13.1)."""
    record = await _get_record(current_user, agreement_id)
    signatures = dict(record.get("signatures") or {})
    changes: dict[str, Any] = {}
    if payload.image is None:
        signatures.pop(payload.role, None)
        if payload.role in PARTIES and record.get("status") == "final":
            changes["status"] = "draft"
    else:
        name = " ".join(payload.name.split())
        if not name:
            raise InvalidSignatureError("Type the signer's name.")
        _check_png(payload.image)
        signatures[payload.role] = {"name": name, "image": payload.image, "signed_at": datetime.now(timezone.utc)}
    changes["signatures"] = signatures
    return await _save(current_user, agreement_id, changes)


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
    accepted = _known_risks(template, record.get("accepted_risks") or [])
    _, _, rendered = _render(template, record.get("values") or {}, accepted)
    signing = exporter.Signing(
        signatures={
            role: exporter.SignatureImage(
                name=signature["name"],
                png=base64.b64decode(signature["image"][len(PNG_PREFIX) :]),
                signed_at=signature["signed_at"],
            )
            for role, signature in (record.get("signatures") or {}).items()
            if role in renderer.SIGNING_ROLES
        },
        consents={party: when for party, when in (record.get("consents") or {}).items() if when and party in PARTIES},
        status=record.get("status", "draft"),
    )
    # Building a Word file or a PDF is CPU work: keep the event loop free.
    data, mime = await asyncio.to_thread(exporter.export, rendered, fmt, signing)
    return data, mime, exporter.safe_filename(record.get("title") or template.title, fmt)
