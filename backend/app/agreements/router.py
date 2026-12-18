"""Agreement generator routes. Thin: the work is in the modules next to this file.

Every route needs a login token, and every stored agreement is reached only
through its owner (see `service.py`).
"""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Query, Response, status
from pydantic import BaseModel

from app.agreements import assistant as assistant_module
from app.agreements import autofill as autofill_module
from app.agreements import service, validation
from app.agreements.schemas import (
    AgreementCreate,
    AgreementDetail,
    AgreementPublic,
    AgreementUpdate,
    AssistantChange,
    AssistantRequest,
    AssistantResponse,
    AutofillRequest,
    AutofillResponse,
    AutofillSuggestion,
    ConsentRequest,
    SignRequest,
    UnassignedDocument,
    PreviewRequest,
    PreviewResponse,
    TemplateDetail,
    TemplateSummary,
)
from app.agreements.templates import all_templates
from app.api.deps import CurrentUserDep, require_feature

router = APIRouter(
    prefix="/agreements",
    tags=["agreements"],
    # An admin can switch this section off for an account.
    dependencies=[require_feature("agreements")],
    responses={401: {"description": "Missing, invalid, expired or revoked token."}},
)


class AgreementList(BaseModel):
    items: list[AgreementPublic]
    total: int


# ------------------------------------------------------------------ templates


@router.get("/templates", response_model=list[TemplateSummary], summary="Agreement types you can create")
async def list_templates(_: CurrentUserDep) -> list[TemplateSummary]:
    return [TemplateSummary.from_template(template) for template in all_templates()]


@router.get(
    "/templates/{template_id}",
    response_model=TemplateDetail,
    summary="One agreement type with the fields its form asks for",
    responses={404: {"description": "No such template."}},
)
async def get_template(template_id: str, _: CurrentUserDep) -> TemplateDetail:
    return TemplateDetail.from_template(service.require_template(template_id))


# ------------------------------------------------------- autofill and preview


@router.post(
    "/autofill",
    response_model=AutofillResponse,
    summary="Suggest form values from your uploaded documents",
    responses={
        404: {"description": "No such template, or a document is not yours."},
        409: {"description": "A chosen document is still being read."},
    },
)
async def autofill(payload: AutofillRequest, current_user: CurrentUserDep) -> AutofillResponse:
    template = service.require_template(payload.template_id)
    existing, _ = validation.clean_values(template, payload.values)
    result = await autofill_module.autofill(
        current_user,
        template,
        [autofill_module.Source(document_id=s.document_id, role=s.role) for s in payload.sources],
        existing,
    )
    return AutofillResponse(
        values={
            key: AutofillSuggestion(
                value=suggestion.value,
                document_id=suggestion.document_id,
                document_title=suggestion.document_title,
                method=suggestion.method,
            )
            for key, suggestion in result.values.items()
        },
        text_search=result.text_search,
        unassigned=[
            UnassignedDocument(document_id=item.document_id, document_title=item.document_title)
            for item in result.unassigned
        ],
    )


@router.post(
    "/assistant",
    response_model=AssistantResponse,
    summary="Fill or change the form from an instruction in the user's own words",
    responses={
        404: {"description": "No such template."},
        503: {"description": "The language model could not answer right now."},
    },
)
async def assistant(payload: AssistantRequest, current_user: CurrentUserDep) -> AssistantResponse:
    template = service.require_template(payload.template_id)
    values, _ = validation.clean_values(template, payload.values)
    result = await assistant_module.run(current_user, template, values, payload.message)
    return AssistantResponse(
        reply=result.reply,
        changes=[
            AssistantChange(
                field=change.field,
                label=change.label,
                label_ur=change.label_ur,
                value=change.value,
                source=change.source,  # type: ignore[arg-type]
                document_id=change.document_id,
                document_title=change.document_title,
            )
            for change in result.changes
        ],
    )


@router.post(
    "/preview",
    response_model=PreviewResponse,
    summary="Render the agreement text from form values, without saving",
    responses={404: {"description": "No such template."}},
)
async def preview(payload: PreviewRequest, _: CurrentUserDep) -> PreviewResponse:
    return service.preview(payload.template_id, payload.values, payload.accepted_risks)


# ----------------------------------------------------------------------- CRUD


@router.post("", response_model=AgreementDetail, status_code=status.HTTP_201_CREATED, summary="Save a new agreement")
async def create_agreement(payload: AgreementCreate, current_user: CurrentUserDep) -> AgreementDetail:
    return await service.create_agreement(current_user, payload)


@router.get("", response_model=AgreementList, summary="List your agreements, newest first")
async def list_agreements(
    current_user: CurrentUserDep,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    skip: Annotated[int, Query(ge=0)] = 0,
) -> AgreementList:
    items, total = await service.list_agreements(current_user, limit=limit, skip=skip)
    return AgreementList(items=items, total=total)


@router.get(
    "/{agreement_id}",
    response_model=AgreementDetail,
    summary="One of your agreements, with its text",
    responses={404: {"description": "No such agreement, or it belongs to someone else."}},
)
async def get_agreement(agreement_id: str, current_user: CurrentUserDep) -> AgreementDetail:
    return await service.get_agreement(current_user, agreement_id)


@router.put(
    "/{agreement_id}",
    response_model=AgreementDetail,
    summary="Change an agreement's title, values or status",
    responses={
        404: {"description": "No such agreement, or it belongs to someone else."},
        422: {"description": "Marked final while required fields are empty or invalid."},
    },
)
async def update_agreement(
    agreement_id: str, payload: AgreementUpdate, current_user: CurrentUserDep
) -> AgreementDetail:
    return await service.update_agreement(current_user, agreement_id, payload)


@router.post(
    "/{agreement_id}/consent",
    response_model=AgreementDetail,
    summary="A party ticks or unticks 'I have read and accept'",
    responses={404: {"description": "No such agreement, or it belongs to someone else."}},
)
async def set_consent(agreement_id: str, payload: ConsentRequest, current_user: CurrentUserDep) -> AgreementDetail:
    return await service.set_consent(current_user, agreement_id, payload)


@router.post(
    "/{agreement_id}/signatures",
    response_model=AgreementDetail,
    summary="Store or remove the signature of a party or a witness",
    responses={
        404: {"description": "No such agreement, or it belongs to someone else."},
        422: {"description": "The signature is not a drawn PNG image with a name."},
    },
)
async def set_signature(agreement_id: str, payload: SignRequest, current_user: CurrentUserDep) -> AgreementDetail:
    return await service.set_signature(current_user, agreement_id, payload)


@router.delete(
    "/{agreement_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete one of your agreements",
    responses={404: {"description": "No such agreement, or it belongs to someone else."}},
)
async def delete_agreement(agreement_id: str, current_user: CurrentUserDep) -> Response:
    await service.delete_agreement(current_user, agreement_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/{agreement_id}/export",
    summary="Download an agreement as a Word file or a PDF",
    responses={
        200: {"content": {"application/pdf": {}, "application/vnd.openxmlformats-officedocument.wordprocessingml.document": {}}},
        404: {"description": "No such agreement, or it belongs to someone else."},
    },
)
async def export_agreement(
    agreement_id: str,
    current_user: CurrentUserDep,
    format: Annotated[Literal["docx", "pdf"], Query(description="File type")] = "docx",  # noqa: A002
) -> Response:
    data, mime, filename = await service.export_agreement(current_user, agreement_id, format)
    return Response(
        content=data,
        media_type=mime,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
