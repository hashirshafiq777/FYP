import type { DocumentDetail, RiskFlag, RiskSeverity } from "../../api/documents";
import en, { type TranslationKey } from "../../i18n/en";
import { useI18n } from "../../i18n/useI18n";
import Banner from "../Banner";
import Button from "../Button";
import Chip from "../Chip";
import { RefreshIcon, ShieldIcon } from "../icons";
import { RiskIcon } from "../semanticIcons";

interface RiskReviewProps {
  document: DocumentDetail;
  /** A review is running right now. */
  busy: boolean;
  onReview: () => void;
}

const SEVERITY_LABEL: Record<RiskSeverity, TranslationKey> = {
  high: "risk.high",
  medium: "risk.medium",
  low: "risk.low",
};

function categoryKey(category: string): TranslationKey {
  const candidate = `documents.risk.category.${category}`;
  return candidate in en ? (candidate as TranslationKey) : "documents.risk.category.other";
}

/**
 * Clauses in the document that deserve a second look.
 *
 * Every flag shows the document's own words (the server only keeps a flag whose
 * quote is really in the text), then why it matters and what to ask for. The
 * four states are kept visibly different on purpose: "not checked", "could not
 * be checked" and "checked, nothing found" must never look alike.
 */
export default function RiskReview({ document, busy, onReview }: RiskReviewProps) {
  const { t, language } = useI18n();
  const status = document.risk_status ?? "none";
  const flags = document.risk_flags ?? [];
  const score = document.risk_score ?? 0;
  const level = document.risk_level ?? "none";

  /** Urdu text when the UI is in Urdu and the model supplied it; English otherwise. */
  const pick = (english: string | null | undefined, urdu: string | null | undefined): string =>
    (language === "ur" && urdu ? urdu : english) ?? "";

  const summary = pick(document.risk_summary_en, document.risk_summary_ur);
  const counts = flags.reduce<Record<RiskSeverity, number>>(
    (total, flag) => ({ ...total, [flag.severity]: total[flag.severity] + 1 }),
    { high: 0, medium: 0, low: 0 },
  );

  const reviewButton = (label: TranslationKey, variant: "primary" | "secondary" = "secondary") => (
    <Button
      size="sm"
      variant={variant}
      icon={variant === "primary" ? <ShieldIcon size={16} /> : <RefreshIcon size={16} />}
      loading={busy}
      loadingLabel={t("documents.risk.checking")}
      onClick={onReview}
    >
      {t(label)}
    </Button>
  );

  return (
    <section className="doc-detail__section risk-review" aria-labelledby="doc-risk-title">
      <div className="doc-detail__section-head">
        <h4 className="doc-detail__subtitle" id="doc-risk-title">
          {t("documents.risk.title")}
        </h4>
        {status === "done" ? reviewButton("documents.risk.recheck") : null}
      </div>

      {status === "failed" ? (
        <Banner tone="error" action={reviewButton("documents.detail.retry")}>
          {t("documents.risk.failed")}
        </Banner>
      ) : status !== "done" ? (
        <div className="risk-review__idle">
          <p className="doc-detail__muted">{t("documents.risk.notChecked")}</p>
          {reviewButton("documents.risk.check", "primary")}
        </div>
      ) : flags.length === 0 ? (
        <Banner tone="success">
          {t("documents.risk.none")}
          {summary ? (
            <span className="banner__detail" dir="auto">
              {summary}
            </span>
          ) : null}
        </Banner>
      ) : (
        <>
          <div className={`risk-review__overall risk-review__overall--${level}`}>
            <div className="risk-review__score" aria-hidden="true">
              <span className="risk-review__score-value">{score}</span>
              <span className="risk-review__score-max">/100</span>
            </div>
            <div className="risk-review__overall-text">
              <p className="risk-review__headline">
                {t("documents.risk.score", { score })}
              </p>
              <p className="risk-review__counts">
                {(["high", "medium", "low"] as const)
                  .filter((severity) => counts[severity] > 0)
                  .map((severity) => {
                    const Icon = RiskIcon[severity];
                    return (
                      <Chip key={severity} tone={severity} icon={<Icon size={13} />}>
                        {t(SEVERITY_LABEL[severity])}: {counts[severity]}
                      </Chip>
                    );
                  })}
              </p>
              {summary ? (
                <p className="risk-review__summary" dir="auto">
                  {summary}
                </p>
              ) : null}
            </div>
          </div>

          <ol className="risk-flags">
            {flags.map((flag: RiskFlag, index) => {
              const Icon = RiskIcon[flag.severity];
              const suggestion = pick(flag.suggestion_en, flag.suggestion_ur);
              return (
                <li className={`risk-flag risk-flag--${flag.severity}`} key={`${flag.page}-${index}`}>
                  <p className="risk-flag__head">
                    <Chip tone={flag.severity} icon={<Icon size={13} />}>
                      {t(SEVERITY_LABEL[flag.severity])}
                    </Chip>
                    <span className="risk-flag__category">{t(categoryKey(flag.category))}</span>
                    <span className="risk-flag__page">
                      {t("documents.detail.page", { page: flag.page })}
                    </span>
                  </p>
                  <blockquote className="risk-flag__quote" dir="auto">
                    {flag.quote}
                  </blockquote>
                  <p className="risk-flag__reason" dir="auto">
                    {pick(flag.reason_en, flag.reason_ur)}
                  </p>
                  {suggestion ? (
                    <p className="risk-flag__suggestion" dir="auto">
                      <strong>{t("documents.risk.advice")}</strong> {suggestion}
                    </p>
                  ) : null}
                </li>
              );
            })}
          </ol>
        </>
      )}

      {status === "done" && document.risk_truncated ? (
        <p className="doc-detail__muted">{t("documents.risk.truncated")}</p>
      ) : null}
      {status === "done" ? (
        <p className="doc-detail__muted">{t("documents.risk.disclaimer")}</p>
      ) : null}
    </section>
  );
}
