import { useI18n } from "../../../i18n/useI18n";
import type { RenderedAgreement } from "../api";

interface AgreementPreviewProps {
  /** null until the first render arrives. */
  rendered: RenderedAgreement | null;
  /** A newer render has been requested. */
  updating: boolean;
}

/**
 * The agreement as it will be downloaded (R4).
 *
 * The text arrives from the server already rendered: this component only lays
 * it out. The agreement is English, so the sheet is always left-to-right even
 * when the rest of the screen is in Urdu.
 */
export default function AgreementPreview({ rendered, updating }: AgreementPreviewProps) {
  const { t } = useI18n();

  return (
    <section className="agreement-preview" aria-labelledby="agreement-preview-title">
      <header className="agreement-preview__head">
        <h3 className="agreement-preview__label" id="agreement-preview-title">
          {t("agreements.preview.title")}
        </h3>
        <span className="agreement-preview__state" aria-live="polite">
          {updating ? t("agreements.preview.updating") : ""}
        </span>
      </header>

      {rendered && rendered.missing.length > 0 ? (
        <p className="agreement-preview__missing" role="status">
          {t("agreements.preview.missing", { count: rendered.missing.length })}
        </p>
      ) : null}

      <article className="agreement-sheet" dir="ltr" lang="en" aria-busy={rendered === null}>
        {rendered === null ? (
          <p className="agreement-sheet__loading">{t("common.loading")}…</p>
        ) : (
          <>
            <h4 className="agreement-sheet__title">{rendered.title}</h4>
            <p>{rendered.preamble}</p>
            <ol className="agreement-sheet__clauses">
              {rendered.clauses.map((clause) => (
                <li key={clause.number} value={clause.number}>
                  <strong>{clause.heading}.</strong> {clause.text}
                </li>
              ))}
            </ol>
            <p>{rendered.closing}</p>
            <ul className="agreement-sheet__signatures">
              {rendered.signatures.map((signature) => (
                <li key={signature.role}>
                  <span className="agreement-sheet__line" aria-hidden="true" />
                  <strong>{signature.role}</strong>
                  <span>{signature.name || " "}</span>
                </li>
              ))}
            </ul>
            <p className="agreement-sheet__notice">{rendered.notice}</p>
          </>
        )}
      </article>
    </section>
  );
}
