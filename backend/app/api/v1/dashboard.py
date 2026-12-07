"""Dashboard summary route. Thin: the work is in `dashboard_service`."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.deps import CurrentUserDep
from app.schemas.dashboard import DashboardSummary
from app.services import dashboard_service

router = APIRouter(
    prefix="/dashboard",
    tags=["dashboard"],
    responses={401: {"description": "Missing, invalid, expired or revoked token."}},
)


@router.get("", response_model=DashboardSummary, summary="Your own figures and recent activity")
async def dashboard(current_user: CurrentUserDep) -> DashboardSummary:
    return await dashboard_service.summary(current_user)
