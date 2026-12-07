import { useEffect, useState } from "react";

import Banner from "../../components/Banner";
import useDocumentTitle from "../../hooks/useDocumentTitle";
import type { TranslationKey } from "../../i18n/en";
import { useI18n } from "../../i18n/useI18n";
import { apiErrorKey } from "../../lib/apiErrors";
import { listAgreements, listTemplates, type AgreementSummary, type TemplateSummary } from "./api";
import AgreementList from "./components/AgreementList";
import TemplatePicker from "./components/TemplatePicker";

function isAbort(error: unknown): boolean {
  return error instanceof DOMException && error.name === "AbortError";
}

/**
 * Agreements: start a new one from a template, or reopen a saved one.
 * Spec: `specs/agreement-generator/` (R1, R5.2).
 */
export default function AgreementsPage() {
  const { t } = useI18n();
  useDocumentTitle(t("agreements.documentTitle"));

  const [templates, setTemplates] = useState<TemplateSummary[] | null>(null);
  const [agreements, setAgreements] = useState<AgreementSummary[] | null>(null);
  const [error, setError] = useState<TranslationKey | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    // The two lists are independent: one failing must not blank the other.
    listTemplates(controller.signal)
      .then(setTemplates)
      .catch((err: unknown) => {
        if (isAbort(err)) return;
        setTemplates([]);
        setError(apiErrorKey(err));
      });
    listAgreements(controller.signal)
      .then((result) => setAgreements(result.items))
      .catch((err: unknown) => {
        if (isAbort(err)) return;
        setAgreements([]);
        setError(apiErrorKey(err));
      });
    return () => controller.abort();
  }, []);

  return (
    <div className="agreements">
      <header className="page-head">
        <h2 className="page-head__title">{t("agreements.title")}</h2>
        <p className="page-head__subtitle">{t("agreements.subtitle")}</p>
      </header>

      {error ? <Banner tone="error">{t(error)}</Banner> : null}

      <section className="card" aria-labelledby="agreements-new-title">
        <header className="card__head">
          <h3 className="card__title" id="agreements-new-title">
            {t("agreements.picker.title")}
          </h3>
        </header>
        <TemplatePicker templates={templates} />
      </section>

      <section className="card" aria-labelledby="agreements-list-title">
        <header className="card__head">
          <h3 className="card__title" id="agreements-list-title">
            {t("agreements.list.title")}
          </h3>
          {agreements && agreements.length > 0 ? (
            <span className="card__count">{agreements.length}</span>
          ) : null}
        </header>
        <AgreementList agreements={agreements} />
      </section>
    </div>
  );
}
