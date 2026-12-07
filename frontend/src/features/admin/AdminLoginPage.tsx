import { useState, type FormEvent } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";

import { ApiError } from "../../api/client";
import { useAuth } from "../../auth/useAuth";
import Banner from "../../components/Banner";
import Button from "../../components/Button";
import PasswordField from "../../components/PasswordField";
import TextField from "../../components/TextField";
import useDocumentTitle from "../../hooks/useDocumentTitle";
import type { TranslationKey } from "../../i18n/en";
import { useI18n } from "../../i18n/useI18n";
import AuthLayout from "../../layouts/AuthLayout";
import { apiErrorKey } from "../../lib/apiErrors";

/**
 * The administrators' own sign-in page.
 *
 * It uses the same accounts and the same check as the normal login, then
 * requires the account to be an admin: anyone else is signed straight out and
 * told why. Being an admin is decided by the server on every request, so this
 * page is a front door, not the lock.
 */
export default function AdminLoginPage() {
  const { t } = useI18n();
  const { user, signIn, signOut } = useAuth();
  const navigate = useNavigate();
  useDocumentTitle(t("admin.login.title"));

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<TranslationKey | null>(null);

  // Already signed in as an admin: nothing to do here.
  if (user?.role === "admin" && !submitting) return <Navigate to="/admin" replace />;

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    if (!email.trim() || !password) {
      setError("error.validation");
      return;
    }
    setSubmitting(true);
    setError(null);
    try {
      const signedIn = await signIn(email.trim().toLowerCase(), password);
      if (signedIn.role !== "admin") {
        await signOut();
        setError("admin.login.notAdmin");
        setPassword("");
        return;
      }
      navigate("/admin", { replace: true });
    } catch (err: unknown) {
      setPassword("");
      setError(
        err instanceof ApiError && err.code === "account_disabled"
          ? "login.disabled"
          : err instanceof ApiError && err.status === 401
            ? "login.failed"
            : apiErrorKey(err),
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <AuthLayout
      title={t("admin.login.title")}
      subtitle={t("admin.login.subtitle")}
      footer={<Link to="/login">{t("admin.login.userLogin")}</Link>}
    >
      {error ? <Banner tone="error">{t(error)}</Banner> : null}
      <form className="form" noValidate onSubmit={(event) => void submit(event)}>
        <TextField
          id="admin-email"
          label={t("field.email")}
          type="email"
          value={email}
          autoComplete="username"
          required
          readOnly={submitting}
          onChange={(event) => setEmail(event.target.value)}
        />
        <PasswordField
          id="admin-password"
          label={t("field.password")}
          value={password}
          onChange={setPassword}
          autoComplete="current-password"
          required
          readOnly={submitting}
        />
        <Button type="submit" fullWidth loading={submitting} loadingLabel={t("login.submitting")}>
          {t("admin.login.submit")}
        </Button>
      </form>
    </AuthLayout>
  );
}
