import { useState } from "react";
import { Link } from "react-router-dom";

import type { DocumentSummary } from "../../../api/documents";
import Banner from "../../../components/Banner";
import Button from "../../../components/Button";
import { DocumentsIcon, UploadIcon } from "../../../components/icons";
import { useI18n } from "../../../i18n/useI18n";
import type { SourceRole, TemplateDetail } from "../api";

export interface AutofillOutcome {
  /** How many form fields were filled by the last run. */
  filled: number;
  /** The deeper text search was skipped because the assistant was unavailable. */
  skipped: boolean;
  /** Identity documents that matched neither party's name: nothing was taken from them. */
  unassigned?: string[];
}

interface AutofillPanelProps {
  template: TemplateDetail;
  /** The user's ready documents; null while loading. */
  documents: DocumentSummary[] | null;
  busy: boolean;
  outcome: AutofillOutcome | null;
  onRun: (sources: { document_id: string; role: SourceRole }[]) => void;
}

/**
 * Choose which uploaded documents fill the form (R3.1).
 *
 * One document per party (usually an ID card) and any number of others (an
 * older agreement, a letter, a bill). The result line says how many details
 * were filled, so the user knows to go and check them (R3.6).
 */
export default function AutofillPanel({ template, documents, busy, outcome, onRun }: AutofillPanelProps) {
  const { t, language } = useI18n();
  const [partyOne, setPartyOne] = useState("");
  const [partyTwo, setPartyTwo] = useState("");
  const [others, setOthers] = useState<string[]>([]);

  const partyOneName = language === "ur" ? template.party_1_ur : template.party_1;
  const partyTwoName = language === "ur" ? template.party_2_ur : template.party_2;

  const sources: { document_id: string; role: SourceRole }[] = [
    ...(partyOne ? [{ document_id: partyOne, role: "party_1" as const }] : []),
    ...(partyTwo ? [{ document_id: partyTwo, role: "party_2" as const }] : []),
    ...others
      .filter((id) => id !== partyOne && id !== partyTwo)
      // The server works out whose these are: an ID card by the name on it,
      // anything else as general background (R14).
      .map((id) => ({ document_id: id, role: "auto" as const })),
  ];

  const toggleOther = (id: string) =>
    setOthers((current) => (current.includes(id) ? current.filter((x) => x !== id) : [...current, id]));

  return (
    <section className="card autofill" aria-labelledby="autofill-title">
      <header className="autofill__head">
        <span className="autofill__icon" aria-hidden="true">
          <DocumentsIcon size={20} />
        </span>
        <div>
          <h3 className="autofill__title" id="autofill-title">
            {t("agreements.autofill.title")}
          </h3>
          <p className="autofill__body">{t("agreements.autofill.body")}</p>
        </div>
      </header>

      {documents === null ? (
        <p className="autofill__muted" aria-busy="true">
          {t("common.loading")}…
        </p>
      ) : documents.length === 0 ? (
        <div className="autofill__empty">
          <p className="autofill__muted">{t("agreements.autofill.noDocuments")}</p>
          <Link className="autofill__upload" to="/documents">
            <UploadIcon size={16} />
            <span>{t("agreements.autofill.upload")}</span>
          </Link>
        </div>
      ) : (
        <>
          <div className="autofill__parties">
            <label className="autofill__select">
              <span>{t("agreements.autofill.party", { party: partyOneName })}</span>
              <select value={partyOne} disabled={busy} onChange={(event) => setPartyOne(event.target.value)}>
                <option value="">{t("agreements.autofill.none")}</option>
                {documents.map((document) => (
                  <option key={document.id} value={document.id}>
                    {document.title}
                  </option>
                ))}
              </select>
            </label>
            <label className="autofill__select">
              <span>{t("agreements.autofill.party", { party: partyTwoName })}</span>
              <select value={partyTwo} disabled={busy} onChange={(event) => setPartyTwo(event.target.value)}>
                <option value="">{t("agreements.autofill.none")}</option>
                {documents.map((document) => (
                  <option key={document.id} value={document.id}>
                    {document.title}
                  </option>
                ))}
              </select>
            </label>
          </div>

          <fieldset className="autofill__others" disabled={busy}>
            <legend>{t("agreements.autofill.others")}</legend>
            <ul>
              {documents.map((document) => (
                <li key={document.id}>
                  <label>
                    <input
                      type="checkbox"
                      checked={others.includes(document.id)}
                      onChange={() => toggleOther(document.id)}
                    />
                    <span dir="auto">{document.title}</span>
                  </label>
                </li>
              ))}
            </ul>
          </fieldset>

          <div className="autofill__actions">
            <Button
              loading={busy}
              loadingLabel={t("agreements.autofill.running")}
              disabled={sources.length === 0}
              onClick={() => onRun(sources)}
            >
              {t("agreements.autofill.run")}
            </Button>
          </div>
        </>
      )}

      {outcome ? (
        <Banner tone={outcome.filled > 0 ? "success" : "info"} className="autofill__result">
          {outcome.filled > 0
            ? t("agreements.autofill.result", { count: outcome.filled })
            : t("agreements.autofill.resultNone")}
          {outcome.skipped ? (
            <span className="banner__detail">{t("agreements.autofill.skipped")}</span>
          ) : null}
          {outcome.unassigned && outcome.unassigned.length > 0 ? (
            <span className="banner__detail">
              {t("agreements.autofill.unassigned", { titles: outcome.unassigned.join(", ") })}
            </span>
          ) : null}
        </Banner>
      ) : null}
    </section>
  );
}
