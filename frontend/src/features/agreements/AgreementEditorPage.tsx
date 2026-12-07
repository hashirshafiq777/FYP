import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";

import { ApiError } from "../../api/client";
import { listDocuments, type DocumentSummary } from "../../api/documents";
import Banner from "../../components/Banner";
import Button from "../../components/Button";
import Chip from "../../components/Chip";
import { ArrowLeftIcon, CheckCircleIcon, TrashIcon } from "../../components/icons";
import Skeleton from "../../components/Skeleton";
import useDocumentTitle from "../../hooks/useDocumentTitle";
import type { TranslationKey } from "../../i18n/en";
import { useI18n } from "../../i18n/useI18n";
import { apiErrorKey } from "../../lib/apiErrors";
import {
  autofillAgreement,
  createAgreement,
  deleteAgreement,
  downloadAgreement,
  fetchAgreement,
  fetchTemplate,
  previewAgreement,
  updateAgreement,
  type AgreementDetail,
  type AgreementStatus,
  type ExportFormat,
  type FieldSource,
  type RenderedAgreement,
  type SourceRole,
  type TemplateDetail,
} from "./api";
import AgreementForm from "./components/AgreementForm";
import AgreementPreview from "./components/AgreementPreview";
import AutofillPanel, { type AutofillOutcome } from "./components/AutofillPanel";

/** Wait this long after the last keystroke before asking for a new preview (R4.4). */
const PREVIEW_DELAY_MS = 400;

type Busy = "save" | "final" | "autofill" | "delete" | ExportFormat | null;

function isAbort(error: unknown): boolean {
  return error instanceof DOMException && error.name === "AbortError";
}

/**
 * The agreement editor: auto-fill, the form, a live preview, save and download.
 *
 * Opened either for a new agreement (`/agreements/new/:templateId`) or for a
 * saved one (`/agreements/:agreementId`). The form values are the only state
 * that matters: the preview is asked from the server whenever they change, so
 * what is shown is always what would be downloaded.
 *
 * Spec: `specs/agreement-generator/` (R2 to R8).
 */
export default function AgreementEditorPage() {
  const { t, language } = useI18n();
  const navigate = useNavigate();
  const { templateId, agreementId } = useParams<{ templateId: string; agreementId: string }>();

  const [template, setTemplate] = useState<TemplateDetail | null>(null);
  const [savedId, setSavedId] = useState<string | null>(agreementId ?? null);
  const [status, setStatus] = useState<AgreementStatus>("draft");
  const [title, setTitle] = useState("");
  const [values, setValues] = useState<Record<string, string>>({});
  const [sources, setSources] = useState<Record<string, FieldSource>>({});
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [rendered, setRendered] = useState<RenderedAgreement | null>(null);
  const [previewing, setPreviewing] = useState(false);
  const [dirty, setDirty] = useState(false);
  const [documents, setDocuments] = useState<DocumentSummary[] | null>(null);
  const [outcome, setOutcome] = useState<AutofillOutcome | null>(null);
  const [busy, setBusy] = useState<Busy>(null);
  const [error, setError] = useState<TranslationKey | null>(null);
  const [loadFailed, setLoadFailed] = useState(false);
  const [confirmingDelete, setConfirmingDelete] = useState(false);

  useDocumentTitle(
    template ? (language === "ur" ? template.title_ur : template.title) : t("agreements.documentTitle"),
  );

  const applySaved = useCallback((agreement: AgreementDetail) => {
    setSavedId(agreement.id);
    setStatus(agreement.status);
    setTitle(agreement.title);
    setValues(agreement.values);
    setSources(agreement.sources);
    setErrors(agreement.errors);
    setRendered(agreement.rendered);
    setDirty(false);
  }, []);

  // ------------------------------------------------- load template / agreement
  useEffect(() => {
    const controller = new AbortController();
    const load = async () => {
      try {
        if (agreementId) {
          const agreement = await fetchAgreement(agreementId, controller.signal);
          const loaded = await fetchTemplate(agreement.template_id, controller.signal);
          setTemplate(loaded);
          applySaved(agreement);
        } else if (templateId) {
          setTemplate(await fetchTemplate(templateId, controller.signal));
        }
      } catch (err: unknown) {
        if (isAbort(err)) return;
        if (err instanceof ApiError && err.kind === "not_found") {
          navigate("/agreements", { replace: true });
          return;
        }
        setLoadFailed(true);
        setError(apiErrorKey(err));
      }
    };
    void load();
    return () => controller.abort();
    // A saved agreement is loaded once per id; saving a new one changes the URL
    // to its id, and `savedId` already matching means there is nothing to reload.
  }, [agreementId, templateId, navigate, applySaved]);

  // The user's ready documents, for the auto-fill panel.
  useEffect(() => {
    const controller = new AbortController();
    listDocuments(controller.signal)
      .then((result) => setDocuments(result.items.filter((item) => item.status === "ready")))
      .catch((err: unknown) => {
        if (!isAbort(err)) setDocuments([]);
      });
    return () => controller.abort();
  }, []);

  // ------------------------------------------------------------- live preview
  const templateKey = template?.id ?? null;
  useEffect(() => {
    if (!templateKey) return;
    const controller = new AbortController();
    const timer = setTimeout(() => {
      setPreviewing(true);
      previewAgreement(templateKey, values, controller.signal)
        .then((result) => {
          setRendered(result.rendered);
          setErrors(result.errors);
        })
        .catch(() => undefined) // The form stays usable; the next change retries.
        .finally(() => {
          if (!controller.signal.aborted) setPreviewing(false);
        });
    }, PREVIEW_DELAY_MS);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [templateKey, values]);

  // ------------------------------------------------------------------- editing
  const handleChange = useCallback((key: string, value: string) => {
    setValues((current) => ({ ...current, [key]: value }));
    // Once the user edits a value it is theirs, not the document's (R3.6).
    setSources((current) => {
      if (!(key in current)) return current;
      const { [key]: _removed, ...rest } = current;
      void _removed;
      return rest;
    });
    setDirty(true);
  }, []);

  const handleAutofill = useCallback(
    async (chosen: { document_id: string; role: SourceRole }[]) => {
      if (!template) return;
      setBusy("autofill");
      setError(null);
      setOutcome(null);
      try {
        const result = await autofillAgreement(template.id, chosen, values);
        const entries = Object.entries(result.values);
        if (entries.length > 0) {
          setValues((current) => {
            const next = { ...current };
            // The server already skipped filled fields; this guards against a
            // value typed while the request was in flight (R3.7).
            for (const [key, suggestion] of entries) if (!next[key]) next[key] = suggestion.value;
            return next;
          });
          setSources((current) => {
            const next = { ...current };
            for (const [key, { document_id, document_title, method }] of entries) {
              if (!values[key]) next[key] = { document_id, document_title, method };
            }
            return next;
          });
          setDirty(true);
        }
        setOutcome({ filled: entries.length, skipped: result.text_search === "skipped" });
      } catch (err: unknown) {
        setError(apiErrorKey(err));
      } finally {
        setBusy(null);
      }
    },
    [template, values],
  );

  // -------------------------------------------------------------------- saving
  const save = useCallback(
    async (nextStatus?: AgreementStatus): Promise<string | null> => {
      if (!template) return null;
      const payload = { title: title.trim(), values, sources };
      const saved = savedId
        ? await updateAgreement(savedId, { ...payload, ...(nextStatus ? { status: nextStatus } : {}) })
        : await createAgreement({ template_id: template.id, ...payload });
      // A new agreement cannot be created as final in one step.
      const finalised =
        !savedId && nextStatus === "final" ? await updateAgreement(saved.id, { status: "final" }) : saved;
      applySaved(finalised);
      if (!savedId) navigate(`/agreements/${finalised.id}`, { replace: true });
      return finalised.id;
    },
    [template, title, values, sources, savedId, applySaved, navigate],
  );

  const runSave = useCallback(
    async (kind: "save" | "final", nextStatus?: AgreementStatus) => {
      setBusy(kind);
      setError(null);
      try {
        await save(nextStatus);
      } catch (err: unknown) {
        setError(
          err instanceof ApiError && err.code === "agreement_incomplete"
            ? "agreements.error.incomplete"
            : apiErrorKey(err),
        );
      } finally {
        setBusy(null);
      }
    },
    [save],
  );

  const handleDownload = useCallback(
    async (format: ExportFormat) => {
      setBusy(format);
      setError(null);
      try {
        // What is downloaded must be what is on screen: save first if needed.
        const id = dirty || !savedId ? await save() : savedId;
        if (id) await downloadAgreement(id, format);
      } catch (err: unknown) {
        setError(apiErrorKey(err));
      } finally {
        setBusy(null);
      }
    },
    [dirty, savedId, save],
  );

  const handleDelete = useCallback(async () => {
    if (!savedId) {
      navigate("/agreements");
      return;
    }
    setBusy("delete");
    try {
      await deleteAgreement(savedId);
      navigate("/agreements", { replace: true });
    } catch (err: unknown) {
      setError(apiErrorKey(err));
      setBusy(null);
      setConfirmingDelete(false);
    }
  }, [savedId, navigate]);

  // Warn before closing the tab with unsaved work.
  const dirtyRef = useRef(dirty);
  useEffect(() => {
    dirtyRef.current = dirty;
  }, [dirty]);
  useEffect(() => {
    const onBeforeUnload = (event: BeforeUnloadEvent) => {
      if (dirtyRef.current) event.preventDefault();
    };
    window.addEventListener("beforeunload", onBeforeUnload);
    return () => window.removeEventListener("beforeunload", onBeforeUnload);
  }, []);

  // --------------------------------------------------------------------- view
  const back = (
    <Link className="editor__back" to="/agreements">
      <ArrowLeftIcon size={16} className="icon-directional" />
      <span>{t("agreements.editor.back")}</span>
    </Link>
  );

  if (!template) {
    return (
      <div className="editor">
        {back}
        {loadFailed && error ? (
          <Banner tone="error">{t(error)}</Banner>
        ) : (
          <div className="card" aria-busy="true">
            <Skeleton width="40%" height="1.4rem" />
            <Skeleton width="100%" height="8rem" style={{ marginBlockStart: "1rem" }} />
          </div>
        )}
      </div>
    );
  }

  const missingCount = rendered?.missing.length ?? 0;
  const hasErrors = Object.keys(errors).length > 0;
  const canFinalise = rendered !== null && missingCount === 0 && !hasErrors;
  const working = busy !== null;

  return (
    <div className="editor">
      {back}

      <header className="editor__head">
        <div className="editor__heading">
          <p className="editor__type">{language === "ur" ? template.title_ur : template.title}</p>
          <label className="visually-hidden" htmlFor="agreement-title">
            {t("agreements.editor.titleLabel")}
          </label>
          <input
            id="agreement-title"
            className="editor__title"
            value={title}
            placeholder={t("agreements.editor.titleLabel")}
            maxLength={200}
            dir="auto"
            onChange={(event) => {
              setTitle(event.target.value);
              setDirty(true);
            }}
          />
          <p className="editor__state">
            {status === "final" ? (
              <Chip tone="ready" icon={<CheckCircleIcon size={13} />}>
                {t("agreements.status.final")}
              </Chip>
            ) : (
              <Chip>{t("agreements.status.draft")}</Chip>
            )}
            {missingCount > 0 ? (
              <Chip tone="medium">{t("agreements.missing", { count: missingCount })}</Chip>
            ) : null}
            <span className="editor__saved" aria-live="polite">
              {dirty || !savedId ? t("agreements.editor.unsaved") : t("agreements.editor.saved")}
            </span>
          </p>
        </div>

        <div className="editor__actions">
          <Button
            variant="secondary"
            size="sm"
            loading={busy === "save"}
            loadingLabel={t("agreements.editor.saving")}
            disabled={working && busy !== "save"}
            onClick={() => void runSave("save")}
          >
            {t("agreements.editor.save")}
          </Button>
          {status === "final" ? (
            <Button
              variant="secondary"
              size="sm"
              loading={busy === "final"}
              disabled={working && busy !== "final"}
              onClick={() => void runSave("final", "draft")}
            >
              {t("agreements.editor.reopen")}
            </Button>
          ) : (
            <Button
              size="sm"
              icon={<CheckCircleIcon size={16} />}
              loading={busy === "final"}
              disabled={!canFinalise || (working && busy !== "final")}
              title={canFinalise ? undefined : t("agreements.editor.finaliseHint")}
              onClick={() => void runSave("final", "final")}
            >
              {t("agreements.editor.finalise")}
            </Button>
          )}
          <Button
            variant="secondary"
            size="sm"
            loading={busy === "docx"}
            disabled={working && busy !== "docx"}
            onClick={() => void handleDownload("docx")}
          >
            {t("agreements.editor.download.docx")}
          </Button>
          <Button
            variant="secondary"
            size="sm"
            loading={busy === "pdf"}
            disabled={working && busy !== "pdf"}
            onClick={() => void handleDownload("pdf")}
          >
            {t("agreements.editor.download.pdf")}
          </Button>
          {confirmingDelete ? (
            <>
              <Button
                variant="danger"
                size="sm"
                loading={busy === "delete"}
                onClick={() => void handleDelete()}
              >
                {t("documents.detail.confirmDelete")}
              </Button>
              <Button variant="ghost" size="sm" onClick={() => setConfirmingDelete(false)}>
                {t("documents.detail.cancel")}
              </Button>
            </>
          ) : (
            <Button
              variant="ghost"
              size="sm"
              icon={<TrashIcon size={16} />}
              disabled={working}
              onClick={() => setConfirmingDelete(true)}
            >
              {t("documents.detail.delete")}
            </Button>
          )}
        </div>
      </header>

      {error ? <Banner tone="error">{t(error)}</Banner> : null}

      <div className="editor__grid">
        <div className="editor__form">
          <AutofillPanel
            template={template}
            documents={documents}
            busy={busy === "autofill"}
            outcome={outcome}
            onRun={(chosen) => void handleAutofill(chosen)}
          />
          <AgreementForm
            template={template}
            values={values}
            errors={errors}
            sources={sources}
            disabled={busy === "autofill"}
            onChange={handleChange}
          />
        </div>
        <div className="editor__preview">
          <AgreementPreview rendered={rendered} updating={previewing} />
        </div>
      </div>
    </div>
  );
}
