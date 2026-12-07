import { Link } from "react-router-dom";

import { ArrowLeftIcon, CheckCircleIcon, ShieldIcon } from "../components/icons";
import useDocumentTitle from "../hooks/useDocumentTitle";
import type { TranslationKey } from "../i18n/en";
import { useI18n } from "../i18n/useI18n";

const PLANNED: TranslationKey[] = [
  "premium.point.1",
  "premium.point.2",
  "premium.point.3",
  "premium.point.4",
];

/**
 * Premium: announced, not built. The page says so plainly and lists what is
 * planned, rather than showing a price or a button that does nothing.
 */
export default function Premium() {
  const { t } = useI18n();
  useDocumentTitle(t("nav.premium"));

  return (
    <div className="premium">
      <div className="premium__card reveal">
        <span className="premium__icon" aria-hidden="true">
          <ShieldIcon size={26} />
        </span>
        <span className="premium__badge">{t("common.comingSoon")}</span>
        <h2 className="premium__title">{t("premium.title")}</h2>
        <p className="premium__body">{t("premium.body")}</p>
        <ul className="premium__list">
          {PLANNED.map((key) => (
            <li key={key}>
              <CheckCircleIcon size={16} />
              <span>{t(key)}</span>
            </li>
          ))}
        </ul>
        <p className="premium__note">{t("premium.note")}</p>
        <Link className="premium__back" to="/dashboard">
          <ArrowLeftIcon size={16} className="icon-directional" />
          <span>{t("common.backToDashboard")}</span>
        </Link>
      </div>
    </div>
  );
}
