/** Admin API. Mirrors `backend/app/api/v1/admin.py`. Every call needs an admin's token. */

import type { User } from "../../api/auth";
import { request } from "../../api/client";

export type Permissions = { documents: boolean; chat: boolean; agreements: boolean };
export type Feature = keyof Permissions;

/** What the admin routes return for an account: always with these two fields. */
export interface ManagedUser extends User {
  is_active: boolean;
  permissions: Permissions;
}

export interface AdminOverview {
  users: number;
  admins: number;
  disabled_users: number;
  documents: number;
  conversations: number;
  agreements: number;
}

export function fetchOverview(signal?: AbortSignal): Promise<AdminOverview> {
  return request<AdminOverview>("/admin/overview", { auth: true, signal });
}

export function listUsers(signal?: AbortSignal): Promise<{ items: ManagedUser[]; total: number }> {
  return request<{ items: ManagedUser[]; total: number }>("/admin/users?limit=100", { auth: true, signal });
}

export function createUser(payload: {
  full_name: string;
  email: string;
  password: string;
  role: "user" | "admin";
}): Promise<ManagedUser> {
  return request<ManagedUser>("/admin/users", { method: "POST", auth: true, body: payload });
}

export function updateUser(
  id: string,
  changes: { role?: "user" | "admin"; is_active?: boolean; permissions?: Permissions },
): Promise<ManagedUser> {
  return request<ManagedUser>(`/admin/users/${encodeURIComponent(id)}`, {
    method: "PATCH",
    auth: true,
    body: changes,
  });
}

export function deleteUser(id: string): Promise<void> {
  return request<void>(`/admin/users/${encodeURIComponent(id)}`, { method: "DELETE", auth: true });
}
