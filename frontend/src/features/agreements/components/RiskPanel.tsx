import { Link } from "react-router-dom";

import Chip from "../../../components/Chip";
import { ChatIcon, CheckCircleIcon, ShieldIcon } from "../../../components/icons";
import { RiskIcon } from "../../../components/semanticIcons";
import type { TranslationKey } from "../../../i18n/en";
import { useI18n } from "../../../i18n/useI18n";
import type { RenderedAgreement, RiskFlag } from "../api";

interface RiskPanelProps {
  /** null until the first preview arrives. */
  rendered: RenderedAgreement | null;
  disabled?: boolean;
  /** The protected party accepts (true) or withdraws acceptance of (false) a flag. */
  onAccept: (flagId: string, accepted: boolean) => void;
}

const SEVERITY_LABEL: Record<RiskFlag["severity"], TranslationKey> = {
  high: "risk.high",
  medium: "risk.medium",
  low: "risk.low",
};

/**
 * The live risk check (R10, R11).
 *
 * Recalculated by the server with every preview, so a flag appears the moment
 * a term goes against a party and disappears when it is fixed. Green means
 * nothing was raised. Each flag says whom it protects, why it matters, what it
 * rests on, and what to do; the protected party may accept it knowingly, which
 * writes a signed acknowledgement into the agreement.
 */
export default function RiskPanel({ rendered, disabled, onAccept }: RiskPanelProps) {
  const { t, language } = useI18n();
  const pick = (english: string, urdu: string) => (language === "ur" && urdu ? urdu : english);

  const flags = rendered?.risks ?? [];
  const state = rendered?.risk_state ?? "clear";
  const open = flags.filter((flag) => flag.blocks).length;

  return (
    <section className={`card risk-panel risk-panel--${state}`} aria-labelledby="risk-panel-title" aria-live="polite">
      <header className="risk-panel__head">
        <span className="risk-panel__icon" aria-hidden="true">
          {state === "clear" ? <CheckCircleIcon size={20} /> : <ShieldIcon size={20} />}
        </span>
        <div>
          <h3 className="risk-panel__title" id="risk-panel-title">
            {t("agreements.risk.title")}
          </h3>
          <p className="risk-panel__state">
            {rendered === null
              ? `${t("common.loading")}…`
              : state === "clear"
                ? t("agreements.risk.clear")
                : state === "open"
                  ? t("agreements.risk.open", { count: open })
                  : t("agreements.risk.accepted")}
          </p>
        </div>
      </header>

      {flags.length > 0 ? (
        <ol className="risk-panel__list">
          {flags.map((flag) => {
            const Icon = RiskIcon[flag.severity];
            const party = pick(flag.protects_label, flag.protects_label_ur);
            return (
              <li className={`risk-item risk-item--${flag.severity} risk-item--${flag.status}`} key={flag.id}>
                <p className="risk-item__head">
                  <Chip tone={flag.severity} icon={<Icon size={13} />}>
                    {t(SEVERITY_LABEL[flag.severity])}
                  </Chip>
                  <Chip>{t("agreements.risk.protects", { party })}</Chip>
                  {flag.status === "accepted" ? (
                    <Chip tone="ready" icon={<CheckCircleIcon size={13} />}>
                      {t("agreements.risk.acceptedBy", { party })}
                    </Chip>
                  ) : null}
                </p>
                <p className="risk-item__title" dir="auto">
                  {pick(flag.title, flag.title_ur)}
                </p>
                <p className="risk-item__detail" dir="auto">
                  {pick(flag.detail, flag.detail_ur)}
                </p>
                <p className="risk-item__basis" dir="auto">
                  <strong>{t("agreements.risk.basis")}</strong> {pick(flag.basis, flag.basis_ur)}
                </p>
                <p className="risk-item__advice" dir="auto">
                  <strong>{t("documents.risk.advice")}</strong> {pick(flag.advice, flag.advice_ur)}
                </p>
                <div className="risk-item__actions">
                  {flag.can_accept ? (
                    <label className="risk-item__accept">
                      <input
                        type="checkbox"
                        checked={flag.status === "accepted"}
                        disabled={disabled}
                        onChange={(event) => onAccept(flag.id, event.target.checked)}
                      />
                      <span>{t("agreements.risk.accept", { party })}</span>
                    </label>
                  ) : flag.blocks ? (
                    <span className="risk-item__mustfix">{t("agreements.risk.mustFix")}</span>
                  ) : null}
                  {flag.question ? (
                    <Link className="risk-item__ask" to="/chat" state={{ draft: flag.question }}>
                      <ChatIcon size={15} />
                      <span>{t("agreements.risk.ask")}</span>
                    </Link>
                  ) : null}
                </div>
              </li>
            );
          })}
        </ol>
      ) : null}
      <p className="risk-panel__note">{t("agreements.risk.note")}</p>
    </section>
  );
}
