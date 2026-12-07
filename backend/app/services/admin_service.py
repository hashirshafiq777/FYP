"""Admin-only operations.

Every function here is reached through the `require_admin` dependency, which
re-reads the caller's role from the database on each request. Nothing in this
module re-checks the role itself: the single gate is the dependency, so there is
one place to audit rather than a check scattered through each handler.
"""

from __future__ import annotations

from typing import Any

from bson import ObjectId
from bson.errors import InvalidId
from pymongo import ReturnDocument

import asyncio
import logging
import shutil

from app.api.deps import CurrentUser
from app.core.config import settings
from app.core.errors import ForbiddenError, ResourceNotFoundError
from app.core.security import hash_password
from app.db.mongo import (
    get_agreements_collection,
    get_conversations_collection,
    get_documents_collection,
    get_messages_collection,
    get_users_collection,
)
from app.schemas.user import AdminOverview, AdminUserCreate, AdminUserUpdate, Role, UserList, UserPublic
from app.services import auth_service

logger = logging.getLogger("app.admin")

MAX_PAGE_SIZE = 100

# Never select password_hash, so it cannot reach a response by accident.
SAFE_PROJECTION = {
    "full_name": 1,
    "email": 1,
    "role": 1,
    "is_active": 1,
    "permissions": 1,
    "created_at": 1,
}


def _object_id(user_id: str) -> ObjectId:
    try:
        return ObjectId(user_id)
    except (InvalidId, TypeError):
        raise ResourceNotFoundError("User not found.") from None


async def overview() -> AdminOverview:
    """Totals only. An admin manages accounts; users' private content stays private."""
    users = get_users_collection()
    total, admins, disabled, documents, conversations, agreements = await asyncio.gather(
        users.count_documents({}),
        users.count_documents({"role": "admin"}),
        users.count_documents({"is_active": False}),
        get_documents_collection().count_documents({}),
        get_conversations_collection().count_documents({}),
        get_agreements_collection().count_documents({}),
    )
    return AdminOverview(
        users=total,
        admins=admins,
        disabled_users=disabled,
        documents=documents,
        conversations=conversations,
        agreements=agreements,
    )


async def create_user(payload: AdminUserCreate) -> UserPublic:
    """Create an account on someone's behalf, with the role the admin chose."""
    created = await auth_service.register_user(payload)
    if payload.role == "user":
        return created
    document = await get_users_collection().find_one_and_update(
        {"_id": ObjectId(created.id)},
        {"$set": {"role": payload.role}},
        projection=SAFE_PROJECTION,
        return_document=ReturnDocument.AFTER,
    )
    return UserPublic.from_document(document)


async def update_user(admin: CurrentUser, user_id: str, payload: AdminUserUpdate) -> UserPublic:
    """Change a name, role, active flag or permissions.

    An admin cannot demote or disable their own account: that is how a system
    ends up with nobody able to administer it.
    """
    changes: dict[str, Any] = {}
    if payload.full_name is not None:
        changes["full_name"] = payload.full_name.strip()
    if payload.role is not None:
        changes["role"] = payload.role
    if payload.is_active is not None:
        changes["is_active"] = payload.is_active
    if payload.permissions is not None:
        changes["permissions"] = payload.permissions.model_dump()

    if user_id == admin.id and (changes.get("role") == "user" or changes.get("is_active") is False):
        raise ForbiddenError("You cannot demote or disable your own account.")

    users = get_users_collection()
    object_id = _object_id(user_id)
    if not changes:
        document = await users.find_one({"_id": object_id}, projection=SAFE_PROJECTION)
    else:
        document = await users.find_one_and_update(
            {"_id": object_id}, {"$set": changes}, projection=SAFE_PROJECTION, return_document=ReturnDocument.AFTER
        )
    if document is None:
        raise ResourceNotFoundError("User not found.")
    return UserPublic.from_document(document)


def _remove_user_files(user_id: str) -> None:
    """Uploaded originals and search chunks of a deleted account. Best-effort."""
    shutil.rmtree(settings.uploads_dir / user_id, ignore_errors=True)
    try:
        from app.ai import vector_store

        if vector_store.count(vector_store.USER_DOCS_COLLECTION):
            vector_store.delete_where(vector_store.USER_DOCS_COLLECTION, {"owner_id": user_id})
    except Exception:  # noqa: BLE001
        logger.warning("Could not remove indexed chunks of deleted user %s", user_id)


async def delete_user(admin: CurrentUser, user_id: str) -> None:
    """Delete an account and everything it owns. An admin cannot delete themselves."""
    if user_id == admin.id:
        raise ForbiddenError("You cannot delete your own account.")
    object_id = _object_id(user_id)
    result = await get_users_collection().delete_one({"_id": object_id})
    if result.deleted_count == 0:
        raise ResourceNotFoundError("User not found.")
    # The account is gone, so its tokens are dead; now remove what it owned.
    owned = {"owner_id": object_id}
    await asyncio.gather(
        get_documents_collection().delete_many(owned),
        get_conversations_collection().delete_many(owned),
        get_messages_collection().delete_many(owned),
        get_agreements_collection().delete_many(owned),
    )
    await asyncio.to_thread(_remove_user_files, user_id)


async def list_users(*, limit: int = 50, skip: int = 0) -> UserList:
    """All accounts, newest first. Password hashes are never selected."""
    users = get_users_collection()
    capped = max(1, min(limit, MAX_PAGE_SIZE))

    cursor = (
        users.find({}, projection=SAFE_PROJECTION)
        .sort("created_at", -1)
        .skip(max(0, skip))
        .limit(capped)
    )
    items = [UserPublic.from_document(doc) async for doc in cursor]
    total = await users.count_documents({})
    return UserList(items=items, total=total)


async def set_user_role(
    admin: CurrentUser, user_id: str, role: Role
) -> UserPublic:
    """Promote or demote an account.

    An admin cannot change their *own* role. Without that guard a sole admin can
    demote themselves and leave the system with no way back in through the API —
    recoverable only by editing the database by hand.
    """
    if user_id == admin.id:
        raise ForbiddenError("You cannot change your own role.")

    try:
        object_id = ObjectId(user_id)
    except (InvalidId, TypeError):
        raise ResourceNotFoundError("User not found.") from None

    document: dict[str, Any] | None = await get_users_collection().find_one_and_update(
        {"_id": object_id},
        {"$set": {"role": role}},
        projection=SAFE_PROJECTION,
        return_document=ReturnDocument.AFTER,
    )
    if document is None:
        raise ResourceNotFoundError("User not found.")

    return UserPublic.from_document(document)
