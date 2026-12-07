import { useCallback, useEffect, useState, type FormEvent } from "react";

import { ApiError } from "../../api/client";
import { useAuth } from "../../auth/useAuth";
import Banner from "../../components/Banner";
import Button from "../../components/Button";
import Chip from "../../components/Chip";
import { TrashIcon } from "../../components/icons";
import Skeleton from "../../components/Skeleton";
import useDocumentTitle from "../../hooks/useDocumentTitle";
import type { TranslationKey } from "../../i18n/en";
import { useI18n } from "../../i18n/useI18n";
import { apiErrorKey } from "../../lib/apiErrors";
import {
  createUser,
  deleteUser,
  fetchOverview,
  listUsers,
  updateUser,
  type AdminOverview,
  type Feature,
  type ManagedUser,
} from "./api";

const FEATURES: { key: Feature; labelKey: TranslationKey }[] = [
  { key: "documents", labelKey: "nav.documents" },
  { key: "chat", labelKey: "nav.chat" },
  { key: "agreements", labelKey: "nav.agreements" },
];

const STATS: { key: keyof AdminOverview; labelKey: TranslationKey }[] = [
  { key: "users", labelKey: "admin.stat.users" },
  { key: "admins", labelKey: "admin.stat.admins" },
  { key: "disabled_users", labelKey: "admin.stat.disabled" },
  { key: "documents", labelKey: "admin.stat.documents" },
  { key: "conversations", labelKey: "admin.stat.conversations" },
  { key: "agreements", labelKey: "admin.stat.agreements" },
];

function isAbort(error: unknown): boolean {
  return error instanceof DOMException && error.name === "AbortError";
}

/**
 * The admin panel: every account, and what each may do.
 *
 * An admin can create an account, make it an admin or a normal user, disable or
 * enable it, switch its sections on or off, and delete it with everything it
 * owns. The admin's own row cannot be demoted, disabled or deleted (the server
 * refuses too), so the system can never be left without an administrator.
 *
 * Admins see totals, never the content of anyone's documents or chats.
 */
export default function AdminPanelPage() {
  const { t, formatDate } = useI18n();
  const { user: me } = useAuth();
  useDocumentTitle(t("admin.title"));

  const [overview, setOverview] = useState<AdminOverview | null>(null);
  const [users, setUsers] = useState<ManagedUser[] | null>(null);
  const [error, setError] = useState<TranslationKey | null>(null);
  const [notice, setNotice] = useState<TranslationKey | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null);

  const [form, setForm] = useState({ full_name: "", email: "", password: "", role: "user" as "user" | "admin" });
  const [creating, setCreating] = useState(false);

  const refreshOverview = useCallback((signal?: AbortSignal) => {
    fetchOverview(signal)
      .then(setOverview)
      .catch(() => undefined); // The totals are a convenience; the table is the page.
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    refreshOverview(controller.signal);
    listUsers(controller.signal)
      .then((result) => setUsers(result.items))
      .catch((err: unknown) => {
        if (isAbort(err)) return;
        setUsers([]);
        setError(apiErrorKey(err));
      });
    return () => controller.abort();
  }, [refreshOverview]);

  /** Apply one change to one account and put the server's answer in the table. */
  const change = async (target: ManagedUser, changes: Parameters<typeof updateUser>[1]) => {
    setBusyId(target.id);
    setError(null);
    setNotice(null);
    try {
      const updated = await updateUser(target.id, changes);
      setUsers((current) => (current ?? []).map((item) => (item.id === updated.id ? updated : item)));
      refreshOverview();
    } catch (err: unknown) {
      setError(err instanceof ApiError && err.kind === "forbidden" ? "admin.error.self" : apiErrorKey(err));
    } finally {
      setBusyId(null);
    }
  };

  const remove = async (target: ManagedUser) => {
    setBusyId(target.id);
    setError(null);
    setNotice(null);
    try {
      await deleteUser(target.id);
      setUsers((current) => (current ?? []).filter((item) => item.id !== target.id));
      setNotice("admin.deleted");
      refreshOverview();
    } catch (err: unknown) {
      setError(err instanceof ApiError && err.kind === "forbidden" ? "admin.error.self" : apiErrorKey(err));
    } finally {
      setBusyId(null);
      setConfirmDeleteId(null);
    }
  };

  const create = async (event: FormEvent) => {
    event.preventDefault();
    setError(null);
    setNotice(null);
    if (form.full_name.trim().length < 2 || !form.email.includes("@") || form.password.length < 8) {
      setError("admin.error.form");
      return;
    }
    setCreating(true);
    try {
      const created = await createUser({ ...form, full_name: form.full_name.trim(), email: form.email.trim() });
      setUsers((current) => [created, ...(current ?? [])]);
      setForm({ full_name: "", email: "", password: "", role: "user" });
      setNotice("admin.created");
      refreshOverview();
    } catch (err: unknown) {
      setError(
        err instanceof ApiError && err.kind === "conflict"
          ? "error.emailTaken"
          : err instanceof ApiError && err.kind === "validation"
            ? "admin.error.form"
            : apiErrorKey(err),
      );
    } finally {
      setCreating(false);
    }
  };

  return (
    <div className="admin">
      <header className="page-head">
        <h2 className="page-head__title">{t("admin.title")}</h2>
        <p className="page-head__subtitle">{t("admin.subtitle")}</p>
      </header>

      <ul className="admin__stats" aria-label={t("admin.stats")}>
        {STATS.map((stat) => (
          <li className="admin__stat" key={stat.key}>
            <span className="admin__stat-label">{t(stat.labelKey)}</span>
            <span className="admin__stat-value">{overview ? overview[stat.key] : "–"}</span>
          </li>
        ))}
      </ul>

      {error ? <Banner tone="error">{t(error)}</Banner> : null}
      {notice ? <Banner tone="success">{t(notice)}</Banner> : null}

      <section className="card" aria-labelledby="admin-create-title">
        <header className="card__head">
          <h3 className="card__title" id="admin-create-title">
            {t("admin.create.title")}
          </h3>
        </header>
        <form className="admin__create" noValidate onSubmit={(event) => void create(event)}>
          <label className="admin__input">
            <span>{t("field.fullName")}</span>
            <input
              value={form.full_name}
              maxLength={100}
              dir="auto"
              autoComplete="off"
              onChange={(event) => setForm((current) => ({ ...current, full_name: event.target.value }))}
            />
          </label>
          <label className="admin__input">
            <span>{t("field.email")}</span>
            <input
              type="email"
              value={form.email}
              dir="ltr"
              autoComplete="off"
              onChange={(event) => setForm((current) => ({ ...current, email: event.target.value }))}
            />
          </label>
          <label className="admin__input">
            <span>{t("admin.create.password")}</span>
            <input
              type="password"
              value={form.password}
              dir="ltr"
              autoComplete="new-password"
              onChange={(event) => setForm((current) => ({ ...current, password: event.target.value }))}
            />
          </label>
          <label className="admin__input">
            <span>{t("admin.role")}</span>
            <select
              value={form.role}
              onChange={(event) => setForm((current) => ({ ...current, role: event.target.value as "user" | "admin" }))}
            >
              <option value="user">{t("admin.role.user")}</option>
              <option value="admin">{t("admin.role.admin")}</option>
            </select>
          </label>
          <Button type="submit" loading={creating}>
            {t("admin.create.submit")}
          </Button>
        </form>
      </section>

      <section className="card" aria-labelledby="admin-users-title">
        <header className="card__head">
          <h3 className="card__title" id="admin-users-title">
            {t("admin.users.title")}
          </h3>
          {users ? <span className="card__count">{users.length}</span> : null}
        </header>

        {users === null ? (
          <div aria-busy="true">
            <Skeleton width="100%" height="3rem" />
            <Skeleton width="100%" height="3rem" style={{ marginBlockStart: "0.5rem" }} />
          </div>
        ) : (
          <ul className="admin__users">
            {users.map((item) => {
              const isMe = item.id === me?.id;
              const busy = busyId === item.id;
              return (
                <li className={`admin-user${item.is_active ? "" : " admin-user--disabled"}`} key={item.id}>
                  <div className="admin-user__who">
                    <p className="admin-user__name" dir="auto">
                      {item.full_name}
                      {isMe ? <Chip>{t("admin.you")}</Chip> : null}
                      {item.role === "admin" ? <Chip tone="processing">{t("admin.role.admin")}</Chip> : null}
                      {item.is_active ? null : <Chip tone="failed">{t("admin.disabled")}</Chip>}
                    </p>
                    <p className="admin-user__meta" dir="ltr">
                      {item.email} · {formatDate(item.created_at)}
                    </p>
                  </div>

                  <fieldset className="admin-user__features" disabled={busy || item.role === "admin"}>
                    <legend>{t("admin.permissions")}</legend>
                    {FEATURES.map((feature) => (
                      <label key={feature.key}>
                        <input
                          type="checkbox"
                          // An admin always has every section, whatever is stored.
                          checked={item.role === "admin" || item.permissions[feature.key]}
                          onChange={(event) =>
                            void change(item, {
                              permissions: { ...item.permissions, [feature.key]: event.target.checked },
                            })
                          }
                        />
                        <span>{t(feature.labelKey)}</span>
                      </label>
                    ))}
                  </fieldset>

                  <div className="admin-user__actions">
                    <label className="visually-hidden" htmlFor={`role-${item.id}`}>
                      {t("admin.role")}
                    </label>
                    <select
                      id={`role-${item.id}`}
                      value={item.role}
                      disabled={busy || isMe}
                      onChange={(event) => void change(item, { role: event.target.value as "user" | "admin" })}
                    >
                      <option value="user">{t("admin.role.user")}</option>
                      <option value="admin">{t("admin.role.admin")}</option>
                    </select>
                    <Button
                      size="sm"
                      variant="secondary"
                      disabled={busy || isMe}
                      onClick={() => void change(item, { is_active: !item.is_active })}
                    >
                      {t(item.is_active ? "admin.disable" : "admin.enable")}
                    </Button>
                    {confirmDeleteId === item.id ? (
                      <>
                        <Button size="sm" variant="danger" loading={busy} onClick={() => void remove(item)}>
                          {t("documents.detail.confirmDelete")}
                        </Button>
                        <Button size="sm" variant="ghost" onClick={() => setConfirmDeleteId(null)}>
                          {t("documents.detail.cancel")}
                        </Button>
                      </>
                    ) : (
                      <Button
                        size="sm"
                        variant="ghost"
                        icon={<TrashIcon size={16} />}
                        disabled={busy || isMe}
                        onClick={() => setConfirmDeleteId(item.id)}
                      >
                        {t("documents.detail.delete")}
                      </Button>
                    )}
                  </div>
                </li>
              );
            })}
          </ul>
        )}
        <p className="admin__note">{t("admin.note")}</p>
      </section>
    </div>
  );
}
