"""Request and response shapes of the agreement generator (design section 5)."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.agreements import renderer
from app.agreements.templates.base import Template

AgreementStatus = Literal["draft", "final"]
SourceRole = Literal["party_1", "party_2", "general"]
FillMethod = Literal["fields", "text"]

# Form values arrive as text; the template decides how each one is checked.
Values = dict[Annotated[str, Field(max_length=60)], Annotated[str, Field(max_length=4000)]]


# ------------------------------------------------------------------ templates


class TemplateSummary(BaseModel):
    id: str
    title: str
    title_ur: str
    description: str
    description_ur: str

    @classmethod
    def from_template(cls, template: Template) -> "TemplateSummary":
        return cls(
            id=template.id,
            title=template.title,
            title_ur=template.title_ur,
            description=template.description,
            description_ur=template.description_ur,
        )


class TemplateSection(BaseModel):
    key: str
    title: str
    title_ur: str


class TemplateField(BaseModel):
    key: str
    label: str
    label_ur: str
    section: str
    kind: str
    required: bool
    party: str | None = None
    hint: str = ""
    hint_ur: str = ""


class TemplateDetail(TemplateSummary):
    party_1: str
    party_1_ur: str
    party_2: str
    party_2_ur: str
    sections: list[TemplateSection]
    fields: list[TemplateField]

    @classmethod
    def from_template(cls, template: Template) -> "TemplateDetail":
        return cls(
            **TemplateSummary.from_template(template).model_dump(),
            party_1=template.party_1,
            party_1_ur=template.party_1_ur,
            party_2=template.party_2,
            party_2_ur=template.party_2_ur,
            sections=[TemplateSection(key=s.key, title=s.title, title_ur=s.title_ur) for s in template.sections],
            fields=[
                TemplateField(
                    key=f.key,
                    label=f.label,
                    label_ur=f.label_ur,
                    section=f.section,
                    kind=f.kind,
                    required=f.required,
                    party=f.party,
                    hint=f.hint,
                    hint_ur=f.hint_ur,
                )
                for f in template.fields
            ],
        )


# ------------------------------------------------------------------- rendered


class RenderedClause(BaseModel):
    number: int
    heading: str
    text: str


class RenderedSignature(BaseModel):
    role: str
    name: str


class Rendered(BaseModel):
    """The agreement text. The preview and both export formats come from this."""

    title: str
    preamble: str
    clauses: list[RenderedClause]
    closing: str
    signatures: list[RenderedSignature]
    notice: str
    # Required fields still empty; they appear as blanks in the text.
    missing: list[str]

    @classmethod
    def from_rendered(cls, rendered: renderer.RenderedAgreement) -> "Rendered":
        return cls(
            title=rendered.title,
            preamble=rendered.preamble,
            clauses=[RenderedClause(number=c.number, heading=c.heading, text=c.text) for c in rendered.clauses],
            closing=rendered.closing,
            signatures=[RenderedSignature(role=s.role, name=s.name) for s in rendered.signatures],
            notice=rendered.notice,
            missing=rendered.missing,
        )


class PreviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    template_id: str
    values: Values = {}


class PreviewResponse(BaseModel):
    rendered: Rendered
    # field key -> error code, for values that are not valid for their field.
    errors: dict[str, str] = {}


# ------------------------------------------------------------------- autofill


class AutofillSource(BaseModel):
    model_config = ConfigDict(extra="forbid")

    document_id: str
    role: SourceRole


class AutofillRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    template_id: str
    sources: Annotated[list[AutofillSource], Field(min_length=1, max_length=6)]
    # What is already in the form; these fields are left alone.
    values: Values = {}


class FieldSource(BaseModel):
    """Where an auto-filled value came from."""

    document_id: str
    document_title: str
    method: FillMethod


class AutofillSuggestion(FieldSource):
    value: str


class AutofillResponse(BaseModel):
    values: dict[str, AutofillSuggestion]
    # done: the documents' text was searched. skipped: the AI was unavailable, so
    # only stored fields were used. not_needed: stored fields covered everything.
    text_search: Literal["done", "skipped", "not_needed"]


# --------------------------------------------------------------------- stored


class AgreementCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    template_id: str
    title: Annotated[str, Field(max_length=200)] | None = None
    values: Values = {}
    sources: dict[str, FieldSource] = {}


class AgreementUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Annotated[str, Field(max_length=200)] | None = None
    values: Values | None = None
    sources: dict[str, FieldSource] | None = None
    status: AgreementStatus | None = None


class AgreementPublic(BaseModel):
    """List entry. `owner_id` is never exposed: the caller is always the owner."""

    id: str
    template_id: str
    template_title: str
    template_title_ur: str
    title: str
    status: AgreementStatus
    # How many required fields are still empty.
    missing_count: int
    created_at: datetime
    updated_at: datetime


class AgreementDetail(AgreementPublic):
    values: dict[str, str]
    sources: dict[str, FieldSource]
    errors: dict[str, str]
    rendered: Rendered


def source_dicts(sources: dict[str, FieldSource]) -> dict[str, dict[str, Any]]:
    return {key: source.model_dump() for key, source in sources.items()}
