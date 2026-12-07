"""The list of agreement templates the application offers.

To add an agreement type: write one file next to this one that defines a
`Template`, then add it to `_TEMPLATES`. The form, preview, auto-fill and
export all follow from the definition.
"""

from __future__ import annotations

from app.agreements.templates.base import Template
from app.agreements.templates.employment_contract import EMPLOYMENT_CONTRACT
from app.agreements.templates.loan_agreement import LOAN_AGREEMENT
from app.agreements.templates.non_disclosure_agreement import NON_DISCLOSURE_AGREEMENT
from app.agreements.templates.property_sale_agreement import PROPERTY_SALE_AGREEMENT
from app.agreements.templates.rent_agreement import RENT_AGREEMENT
from app.agreements.templates.service_agreement import SERVICE_AGREEMENT
from app.agreements.templates.vehicle_sale_agreement import VEHICLE_SALE_AGREEMENT

_TEMPLATES: tuple[Template, ...] = (
    RENT_AGREEMENT,
    PROPERTY_SALE_AGREEMENT,
    VEHICLE_SALE_AGREEMENT,
    LOAN_AGREEMENT,
    EMPLOYMENT_CONTRACT,
    SERVICE_AGREEMENT,
    NON_DISCLOSURE_AGREEMENT,
)

_BY_ID: dict[str, Template] = {template.id: template for template in _TEMPLATES}


def all_templates() -> tuple[Template, ...]:
    return _TEMPLATES


def get_template(template_id: str) -> Template | None:
    return _BY_ID.get(template_id)
