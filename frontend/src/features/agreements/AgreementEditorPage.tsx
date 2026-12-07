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
  askAssistant,
  autofillAgreement,
  createAgreement,
  deleteAgreement,
  downloadAgreement,
  fetchAgreement,
  fetchTemplate,
  previewAgreement,
  setConsent,
  setSignature,
  updateAgreement,
  type AgreementDetail,
  type AgreementStatus,
  type ExportFormat,
  type FieldSource,
  type PartyRole,
  type RenderedAgreement,
  type SigningRole,
  type SourceRole,
  type TemplateDetail,
} from "./api";
import AgreementForm from "./components/AgreementForm";
import AgreementPreview from "./components/AgreementPreview";
import AssistantBox, { type AssistantTurn } from "./components/AssistantBox";
import AutofillPanel, { type AutofillOutcome } from "./components/AutofillPanel";
import ReviewAndSign from "./components/ReviewAndSign";
import RiskPanel from "./components/RiskPanel";

/** Wait this long after the last keystroke before asking for a new preview (R4.4). */
const PREVIEW_DELAY_MS = 400;

function isAbort(error: unknown): boolean {
  return error instanceof DOMException && error.name === "AbortError";
}

/** A refused "final" names what is still missing in its error code. */
function saveErrorKey(error: unknown): TranslationKey {
  if (error instanceof ApiError && error.code?.startsWith("agreement_blocked_")) {
    return "agreements.error.incomplete";
  }
  if (error instanceof ApiError && error.code === "invalid_signature") return "agreements.error.signature";
  return apiErrorKey(error);
}

/**
 * The agreement editor.
 *
 *   assistant + auto-fill  ->  form  ->  live preview and live risk check
 *                                         -> save -> review, consent, sign -> final -> download
 *
 * Opened for a new agreement (`/agreements/new/:templateId`) or a saved one
 * (`/agreements/:agreementId`). The form values and the accepted risks are the
 * only state that defines the text: the preview and the risk flags are asked
 * from the server whenever they change, so what is shown is always what would
 * be downloaded.
 *
 * Spec: `specs/agreement-generator/` (R2 to R15).
 */
export default function AgreementEditorPage() {
  const { t, language } = useI18n();
  const navigate = useNavigate();
  const { templateId, agreementId } = useParams<{ templateId: string; agreementId: string }>();

  const [template, setTemplate] = useState<TemplateDetail | null>(null);
  /** The agreement as last saved: consents, signatures and blockers live here. */
  const [saved, setSaved] = useState<AgreementDetail | null>(null);
  const [title, setTitle] = useState("");
  const [values, setValues] = useState<Record<string, string>>({});
  const [sources, setSources] = useState<Record<string, FieldSource>>({});
  const [acceptedRisks, setAcceptedRisks] = useState<string[]>([]);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [rendered, setRendered] = useState<RenderedAgreement | null>(null);
  const [previewing, setPreviewing] = useState(false);
  const [dirty, setDirty] = useState(false);
  const [documents, setDocuments] = useState<DocumentSummary[] | null>(null);
  const [outcome, setOutcome] = useState<AutofillOutcome | null>(null);
  const [assistantTurn, setAssistantTurn] = useState<AssistantTurn | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<TranslationKey | null>(null);
  const [loadFailed, setLoadFailed] = useState(false);
  const [confirmingDelete, setConfirmingDelete] = useState(false);

  const savedId = saved?.id ?? null;
  const status: AgreementStatus = saved?.status ?? "draft";

  useDocumentTitle(
    template ? (language === "ur" ? template.title_ur : template.title) : t("agreements.documentTitle"),
  );

  /** Take everything from the server's copy (after a load or a save). */
  const applySaved = useCallback((agreement: AgreementDetail) => {
    setSaved(agreement);
    setTitle(agreement.title);
    setValues(agreement.values);
    setSources(agreement.sources);
    setAcceptedRisks(agreement.accepted_risks ?? []);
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

  // ----------------------------------------------- live preview and risk check
  const templateKey = template?.id ?? null;
  useEffect(() => {
    if (!templateKey) return;
    const controller = new AbortController();
    const timer = setTimeout(() => {
      setPreviewing(true);
      previewAgreement(templateKey, values, controller.signal, acceptedRisks)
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
  }, [templateKey, values, acceptedRisks]);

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

  const handleAcceptRisk = useCallback((flagId: string, accepted: boolean) => {
    setAcceptedRisks((current) =>
      accepted ? [...current.filter((id) => id !== flagId), flagId] : current.filter((id) => id !== flagId),
    );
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
        setOutcome({
          filled: entries.length,
          skipped: result.text_search === "skipped",
          unassigned: (result.unassigned ?? []).map((item) => item.document_title),
        });
      } catch (err: unknown) {
        setError(apiErrorKey(err));
      } finally {
        setBusy(null);
      }
    },
    [template, values],
  );

  const handleAssistant = useCallback(
    async (message: string) => {
      if (!template) return;
      setBusy("assistant");
      setError(null);
      try {
        const result = await askAssistant(template.id, message, values);
        if (result.changes.length > 0) {
          setValues((current) => {
            const next = { ...current };
            for (const change of result.changes) next[change.field] = change.value;
            return next;
          });
          setSources((current) => {
            const next = { ...current };
            for (const change of result.changes) {
              if (change.source === "document" && change.document_id) {
                next[change.field] = {
                  document_id: change.document_id,
                  document_title: change.document_title ?? "",
                  method: "fields",
                };
              } else {
                delete next[change.field];
              }
            }
            return next;
          });
          setDirty(true);
        }
        setAssistantTurn(result);
      } catch (err: unknown) {
        setError(
          err instanceof ApiError && err.code === "ai_unavailable" ? "chat.error.unavailable" : apiErrorKey(err),
        );
      } finally {
        setBusy(null);
      }
    },
    [template, values],
  );

  // -------------------------------------------------------------------- saving
  const save = useCallback(
    async (nextStatus?: AgreementStatus): Promise<AgreementDetail | null> => {
      if (!template) return null;
      const payload = { title: title.trim(), values, sources, accepted_risks: acceptedRisks };
      const result = savedId
        ? await updateAgreement(savedId, { ...payload, ...(nextStatus ? { status: nextStatus } : {}) })
        : await createAgreement({ template_id: template.id, ...payload });
      applySaved(result);
      if (!savedId) navigate(`/agreements/${result.id}`, { replace: true });
      return result;
    },
    [template, title, values, sources, acceptedRisks, savedId, applySaved, navigate],
  );

  /** Run one action with the busy flag and one place for its error. */
  const run = useCallback(async (name: string, action: () => Promise<unknown>) => {
    setBusy(name);
    setError(null);
    try {
      await action();
    } catch (err: unknown) {
      setError(saveErrorKey(err));
    } finally {
      setBusy(null);
    }
  }, []);

  const handleDownload = (format: ExportFormat) =>
    run(format, async () => {
      // What is downloaded must be what is on screen: save first if needed.
      const id = dirty || !savedId ? (await save())?.id : savedId;
      if (id) await downloadAgreement(id, format);
    });

  const handleConsent = (party: PartyRole, accepted: boolean) =>
    run(`consent_${party}`, async () => {
      if (savedId) applySaved(await setConsent(savedId, party, accepted));
    });

  const handleSign = (role: SigningRole, name: string, image: string | null) =>
    run(`sign_${role}`, async () => {
      if (savedId) applySaved(await setSignature(savedId, role, name, image));
    });

  const handleStatus = (next: AgreementStatus) =>
    run("final", async () => {
      if (savedId) applySaved(await updateAgreement(savedId, { status: next }));
    });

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
  const working = busy !== null;
  // A final agreement is read-only until it is reopened: its consents and
  // signatures were given for exactly this text.
  const locked = status === "final";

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
            size="sm"
            loading={busy === "save"}
            loadingLabel={t("agreements.editor.saving")}
            disabled={working && busy !== "save"}
            onClick={() => void run("save", () => save())}
          >
            {t("agreements.editor.save")}
          </Button>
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
              <Button variant="danger" size="sm" loading={busy === "delete"} onClick={() => void handleDelete()}>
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
      {locked ? <Banner tone="info">{t("agreements.editor.locked")}</Banner> : null}

      <div className="editor__grid">
        <div className="editor__form">
          {locked ? null : (
            <>
              <AssistantBox
                busy={busy === "assistant"}
                last={assistantTurn}
                onAsk={(message) => void handleAssistant(message)}
              />
              <AutofillPanel
                template={template}
                documents={documents}
                busy={busy === "autofill"}
                outcome={outcome}
                onRun={(chosen) => void handleAutofill(chosen)}
              />
            </>
          )}
          <AgreementForm
            template={template}
            values={values}
            errors={errors}
            sources={sources}
            disabled={locked || busy === "autofill" || busy === "assistant"}
            onChange={handleChange}
          />
        </div>
        <div className="editor__preview">
          <RiskPanel rendered={rendered} disabled={locked || working} onAccept={handleAcceptRisk} />
          <AgreementPreview rendered={rendered} updating={previewing} signatures={dirty ? {} : (saved?.signatures ?? {})} />
        </div>
      </div>

      <ReviewAndSign
        template={template}
        agreement={saved}
        dirty={dirty}
        busy={busy}
        onConsent={(party, accepted) => void handleConsent(party, accepted)}
        onSign={(role, name, image) => void handleSign(role, name, image)}
        onRemoveSignature={(role) => void handleSign(role, "", null)}
        onFinalise={() => void handleStatus("final")}
        onReopen={() => void handleStatus("draft")}
      />
    </div>
  );
}
