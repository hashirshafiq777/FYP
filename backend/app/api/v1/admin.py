"""Admin-only routes.

Every route depends on `AdminUserDep` (= `get_current_user` + `require_admin`),
so a normal user's valid token is rejected with 403 no matter how the request is
made — including a direct call with a hand-crafted token, which is the case
M1-T5 is meant to guarantee.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Query, Response, status

from app.api.deps import AdminUserDep
from app.schemas.user import (
    AdminOverview,
    AdminUserCreate,
    AdminUserUpdate,
    RoleUpdate,
    UserList,
    UserPublic,
)
from app.services import admin_service

router = APIRouter(
    prefix="/admin",
    tags=["admin"],
    responses={
        401: {"description": "Missing, invalid, expired or revoked token."},
        403: {"description": "Authenticated, but not an admin."},
    },
)


@router.get(
    "/users",
    response_model=UserList,
    summary="List all accounts (admin only)",
)
async def list_users(
    _admin: AdminUserDep,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    skip: Annotated[int, Query(ge=0)] = 0,
) -> UserList:
    return await admin_service.list_users(limit=limit, skip=skip)


@router.get("/overview", response_model=AdminOverview, summary="System totals (admin only)")
async def overview(_admin: AdminUserDep) -> AdminOverview:
    return await admin_service.overview()


@router.post(
    "/users",
    response_model=UserPublic,
    status_code=status.HTTP_201_CREATED,
    summary="Create an account (admin only)",
    responses={409: {"description": "An account with this email already exists."}},
)
async def create_user(payload: AdminUserCreate, _admin: AdminUserDep) -> UserPublic:
    return await admin_service.create_user(payload)


@router.patch(
    "/users/{user_id}",
    response_model=UserPublic,
    summary="Change an account's name, role, active flag or permissions (admin only)",
    responses={404: {"description": "No such user."}},
)
async def update_user(user_id: str, payload: AdminUserUpdate, admin: AdminUserDep) -> UserPublic:
    return await admin_service.update_user(admin, user_id, payload)


@router.delete(
    "/users/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete an account and everything it owns (admin only)",
    responses={404: {"description": "No such user."}},
)
async def delete_user(user_id: str, admin: AdminUserDep) -> Response:
    await admin_service.delete_user(admin, user_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.patch(
    "/users/{user_id}/role",
    response_model=UserPublic,
    summary="Change an account's role (admin only)",
    responses={404: {"description": "No such user."}},
)
async def set_user_role(
    user_id: str,
    payload: RoleUpdate,
    admin: AdminUserDep,
) -> UserPublic:
    """Promote or demote another account. Admins cannot change their own role."""
    return await admin_service.set_user_role(admin, user_id, payload.role)
