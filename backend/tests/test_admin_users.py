"""Admin control of accounts: create, change, disable, restrict sections, delete."""

from __future__ import annotations

from datetime import datetime, timezone

import httpx
import pytest
from bson import ObjectId

PASSWORD = "S3cure-pass!"


async def signup_login(client: httpx.AsyncClient, api: str, email: str, name: str) -> dict:
    signup = await client.post(f"{api}/auth/signup", json={"full_name": name, "email": email, "password": PASSWORD})
    assert signup.status_code == 201, signup.text
    login = await client.post(f"{api}/auth/login", json={"email": email, "password": PASSWORD})
    account = signup.json()
    account["headers"] = {"Authorization": f"Bearer {login.json()['access_token']}"}
    return account


@pytest.fixture
async def admin(client: httpx.AsyncClient, api: str) -> dict:
    from app.db.mongo import get_users_collection

    account = await signup_login(client, api, "admin@example.com", "Site Admin")
    await get_users_collection().update_one({"_id": ObjectId(account["id"])}, {"$set": {"role": "admin"}})
    return account


@pytest.fixture
async def user(client: httpx.AsyncClient, api: str) -> dict:
    return await signup_login(client, api, "user@example.com", "Plain User")


async def test_admin_creates_accounts_and_sees_totals(client: httpx.AsyncClient, api: str, admin: dict, user: dict) -> None:
    created = await client.post(
        f"{api}/admin/users",
        headers=admin["headers"],
        json={"full_name": "New Lawyer", "email": "Lawyer@Example.com", "password": PASSWORD, "role": "admin"},
    )
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["email"] == "lawyer@example.com" and body["role"] == "admin"
    assert body["is_active"] is True
    assert body["permissions"] == {"documents": True, "chat": True, "agreements": True}
    assert "password" not in created.text.lower().replace("password_hash", "")

    # The new account can sign in with the password the admin set.
    assert (await client.post(f"{api}/auth/login", json={"email": "lawyer@example.com", "password": PASSWORD})).status_code == 200
    # A duplicate email is refused.
    again = await client.post(
        f"{api}/admin/users", headers=admin["headers"], json={"full_name": "X", "email": "lawyer@example.com", "password": PASSWORD}
    )
    assert again.status_code == 409

    overview = (await client.get(f"{api}/admin/overview", headers=admin["headers"])).json()
    assert overview["users"] == 3 and overview["admins"] == 2 and overview["disabled_users"] == 0


async def test_only_admins_reach_the_admin_routes(client: httpx.AsyncClient, api: str, admin: dict, user: dict) -> None:
    payload = {"full_name": "X Y", "email": "x@example.com", "password": PASSWORD}
    for call in (
        client.post(f"{api}/admin/users", headers=user["headers"], json=payload),
        client.get(f"{api}/admin/overview", headers=user["headers"]),
        client.patch(f"{api}/admin/users/{admin['id']}", headers=user["headers"], json={"is_active": False}),
        client.delete(f"{api}/admin/users/{admin['id']}", headers=user["headers"]),
    ):
        assert (await call).status_code == 403
    assert (await client.get(f"{api}/admin/overview")).status_code == 401
    # Sign-up still cannot create an admin, whatever the body says.
    sneaky = await client.post(f"{api}/auth/signup", json={**payload, "role": "admin"})
    assert sneaky.status_code == 422 or sneaky.json().get("role") == "user"


async def test_disabling_an_account_locks_it_out_at_once_and_enabling_restores_it(
    client: httpx.AsyncClient, api: str, admin: dict, user: dict
) -> None:
    assert (await client.get(f"{api}/auth/me", headers=user["headers"])).status_code == 200

    disabled = await client.patch(f"{api}/admin/users/{user['id']}", headers=admin["headers"], json={"is_active": False})
    assert disabled.status_code == 200 and disabled.json()["is_active"] is False

    # The token the user already holds stops working immediately...
    assert (await client.get(f"{api}/auth/me", headers=user["headers"])).status_code == 401
    # ...and signing in again is refused with a clear reason (only to someone who knows the password).
    login = await client.post(f"{api}/auth/login", json={"email": "user@example.com", "password": PASSWORD})
    assert login.status_code == 403 and login.json()["error"]["code"] == "account_disabled"
    wrong = await client.post(f"{api}/auth/login", json={"email": "user@example.com", "password": "wrong-password"})
    assert wrong.status_code == 401 and wrong.json()["error"]["code"] == "invalid_credentials"

    await client.patch(f"{api}/admin/users/{user['id']}", headers=admin["headers"], json={"is_active": True})
    assert (await client.post(f"{api}/auth/login", json={"email": "user@example.com", "password": PASSWORD})).status_code == 200


async def test_permissions_switch_sections_off_per_account(client: httpx.AsyncClient, api: str, admin: dict, user: dict) -> None:
    updated = await client.patch(
        f"{api}/admin/users/{user['id']}",
        headers=admin["headers"],
        json={"permissions": {"documents": True, "chat": False, "agreements": False}},
    )
    assert updated.status_code == 200
    assert updated.json()["permissions"] == {"documents": True, "chat": False, "agreements": False}

    # The user is told which sections they have, and the API enforces it.
    me = (await client.get(f"{api}/auth/me", headers=user["headers"])).json()
    assert me["permissions"]["chat"] is False
    chat = await client.get(f"{api}/chat/conversations", headers=user["headers"])
    assert chat.status_code == 403 and chat.json()["error"]["code"] == "feature_disabled"
    assert (await client.get(f"{api}/agreements/templates", headers=user["headers"])).status_code == 403
    assert (await client.get(f"{api}/documents", headers=user["headers"])).status_code == 200
    # The dashboard is always available.
    assert (await client.get(f"{api}/dashboard", headers=user["headers"])).status_code == 200
    # An admin is never locked out of a section.
    assert (await client.get(f"{api}/chat/conversations", headers=admin["headers"])).status_code == 200


async def test_admin_cannot_demote_disable_or_delete_themselves(client: httpx.AsyncClient, api: str, admin: dict) -> None:
    assert (await client.patch(f"{api}/admin/users/{admin['id']}", headers=admin["headers"], json={"role": "user"})).status_code == 403
    assert (await client.patch(f"{api}/admin/users/{admin['id']}", headers=admin["headers"], json={"is_active": False})).status_code == 403
    assert (await client.delete(f"{api}/admin/users/{admin['id']}", headers=admin["headers"])).status_code == 403
    # Changing their own name is fine.
    renamed = await client.patch(f"{api}/admin/users/{admin['id']}", headers=admin["headers"], json={"full_name": "Chief Admin"})
    assert renamed.status_code == 200 and renamed.json()["full_name"] == "Chief Admin"


async def test_deleting_an_account_removes_everything_it_owned(
    client: httpx.AsyncClient, api: str, admin: dict, user: dict, tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.core.config import settings
    from app.db.mongo import (
        get_agreements_collection,
        get_conversations_collection,
        get_documents_collection,
        get_messages_collection,
    )

    monkeypatch.setattr(type(settings), "uploads_dir", property(lambda self: tmp_path))
    folder = tmp_path / user["id"]
    folder.mkdir()
    (folder / "file.pdf").write_bytes(b"%PDF-1.7")

    owner, other, now = ObjectId(user["id"]), ObjectId(admin["id"]), datetime.now(timezone.utc)
    for collection in (get_documents_collection(), get_conversations_collection(), get_messages_collection(), get_agreements_collection()):
        await collection.insert_many([{"owner_id": owner, "created_at": now}, {"owner_id": other, "created_at": now}])

    deleted = await client.delete(f"{api}/admin/users/{user['id']}", headers=admin["headers"])
    assert deleted.status_code == 204

    for collection in (get_documents_collection(), get_conversations_collection(), get_messages_collection(), get_agreements_collection()):
        assert await collection.count_documents({"owner_id": owner}) == 0
        assert await collection.count_documents({"owner_id": other}) == 1  # nobody else's data was touched
    assert not folder.exists()
    # The deleted user's token is dead, and the account cannot sign in.
    assert (await client.get(f"{api}/auth/me", headers=user["headers"])).status_code == 401
    assert (await client.post(f"{api}/auth/login", json={"email": "user@example.com", "password": PASSWORD})).status_code == 401
    assert (await client.delete(f"{api}/admin/users/{user['id']}", headers=admin["headers"])).status_code == 404
    assert (await client.delete(f"{api}/admin/users/not-an-id", headers=admin["headers"])).status_code == 404
