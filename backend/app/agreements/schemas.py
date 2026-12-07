"""Request and response shapes of the agreement generator (design section 5)."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.agreements import renderer
from app.agreements.templates.base import Template

AgreementStatus = Literal["draft", "final"]
# "auto": let the server work out whose document it is (design section 15).
SourceRole = Literal["party_1", "party_2", "general", "auto"]
SigningRole = Literal["party_1", "party_2", "witness_1", "witness_2"]
PartyRole = Literal["party_1", "party_2"]

# A drawn signature: a PNG data URL, small enough to store with the agreement.
MAX_SIGNATURE_CHARS = 280_000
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


class TemplateOption(BaseModel):
    value: str
    label: str
    label_ur: str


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
    # For kind="choice": the allowed answers and the one used until the user picks.
    options: list[TemplateOption] = []
    default: str = ""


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
                    options=[TemplateOption(value=o.value, label=o.label, label_ur=o.label_ur) for o in f.options],
                    default=f.default,
                )
                for f in template.fields
            ],
        )


# ------------------------------------------------------------------- rendered


class RenderedClause(BaseModel):
    number: int
    heading: str
    text: str
    # Roles that sign directly under this clause.
    sign: list[str] = []


class RenderedSignature(BaseModel):
    role: str
    label: str
    name: str


class RiskFlagOut(BaseModel):
    """One risk raised by the current form values (design section 12)."""

    id: str
    severity: Literal["high", "medium", "low"]
    # The party this flag protects, and that party's name in this agreement.
    protects: PartyRole
    protects_label: str
    protects_label_ur: str
    status: Literal["open", "accepted"]
    # An open high or medium flag stops the agreement being finalised.
    blocks: bool
    # The protected party may accept it knowingly; otherwise it must be fixed.
    can_accept: bool
    title: str
    title_ur: str
    detail: str
    detail_ur: str
    advice: str
    advice_ur: str
    basis: str
    basis_ur: str
    question: str
    fields: list[str]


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
    # clear: nothing raised. accepted: only accepted or low flags. open: something blocks.
    risk_state: Literal["clear", "accepted", "open"] = "clear"
    risks: list[RiskFlagOut] = []
    # What each party undertakes, for the consent screen.
    party_1_terms: list[str] = []
    party_2_terms: list[str] = []

    @classmethod
    def from_rendered(cls, rendered: renderer.RenderedAgreement, template: Template) -> "Rendered":
        labels = {
            "party_1": (template.party_1, template.party_1_ur),
            "party_2": (template.party_2, template.party_2_ur),
        }
        return cls(
            title=rendered.title,
            preamble=rendered.preamble,
            clauses=[
                RenderedClause(number=c.number, heading=c.heading, text=c.text, sign=c.sign) for c in rendered.clauses
            ],
            closing=rendered.closing,
            signatures=[RenderedSignature(role=s.role, label=s.label, name=s.name) for s in rendered.signatures],
            notice=rendered.notice,
            missing=rendered.missing,
            risk_state=rendered.risk_state,
            risks=[
                RiskFlagOut(
                    id=flag.rule.id,
                    severity=flag.rule.severity,
                    protects=flag.rule.protects,
                    protects_label=labels[flag.rule.protects][0],
                    protects_label_ur=labels[flag.rule.protects][1],
                    status=flag.status,
                    blocks=flag.blocks,
                    can_accept=bool(flag.rule.acceptance),
                    title=flag.rule.title,
                    title_ur=flag.rule.title_ur,
                    detail=flag.rule.detail,
                    detail_ur=flag.rule.detail_ur,
                    advice=flag.rule.advice,
                    advice_ur=flag.rule.advice_ur,
                    basis=flag.rule.basis,
                    basis_ur=flag.rule.basis_ur,
                    question=flag.rule.question,
                    fields=list(flag.rule.fields),
                )
                for flag in rendered.flags
            ],
            party_1_terms=rendered.party_1_terms,
            party_2_terms=rendered.party_2_terms,
        )


class PreviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    template_id: str
    values: Values = {}
    # Risks the protected party has accepted knowingly.
    accepted_risks: Annotated[list[str], Field(max_length=40)] = []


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


class UnassignedDocument(BaseModel):
    """An identity document that matched neither party: the user must choose (R14.2)."""

    document_id: str
    document_title: str


class AutofillResponse(BaseModel):
    values: dict[str, AutofillSuggestion]
    # Documents sent with role "auto" whose owner could not be worked out.
    unassigned: list[UnassignedDocument] = []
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
    accepted_risks: Annotated[list[str], Field(max_length=40)] = []


class AgreementUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Annotated[str, Field(max_length=200)] | None = None
    values: Values | None = None
    sources: dict[str, FieldSource] | None = None
    accepted_risks: Annotated[list[str], Field(max_length=40)] | None = None
    status: AgreementStatus | None = None


class ConsentRequest(BaseModel):
    """One party ticking (or unticking) "I have read and accept" (R12.2)."""

    model_config = ConfigDict(extra="forbid")

    party: PartyRole
    accepted: bool


class SignRequest(BaseModel):
    """One signature. `image: null` removes it."""

    model_config = ConfigDict(extra="forbid")

    role: SigningRole
    name: Annotated[str, Field(max_length=120)] = ""
    image: Annotated[str, Field(max_length=MAX_SIGNATURE_CHARS)] | None = None


class StoredSignature(BaseModel):
    name: str
    image: str
    signed_at: datetime


class AssistantRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    template_id: str
    message: Annotated[str, Field(min_length=1, max_length=1500)]
    values: Values = {}


class AssistantChange(BaseModel):
    field: str
    label: str
    label_ur: str
    value: str
    # "assistant": taken from the message. Otherwise where auto-fill found it.
    source: Literal["assistant", "document"]
    document_id: str | None = None
    document_title: str | None = None


class AssistantResponse(BaseModel):
    reply: str
    changes: list[AssistantChange]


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
    accepted_risks: list[str] = []
    # When each party ticked "I have read and accept"; null until they do.
    consents: dict[str, datetime | None] = {}
    signatures: dict[str, StoredSignature] = {}
    # What still stands between this agreement and "final", in order:
    # missing_details, invalid_details, open_risks, consent_party_1, consent_party_2,
    # signature_party_1, signature_party_2. Empty when it can be finalised.
    blockers: list[str] = []


def source_dicts(sources: dict[str, FieldSource]) -> dict[str, dict[str, Any]]:
    return {key: source.model_dump() for key, source in sources.items()}
