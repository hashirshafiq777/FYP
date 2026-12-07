import { Link } from "react-router-dom";

import Chip from "../../../components/Chip";
import { AgreementsIcon, CheckCircleIcon } from "../../../components/icons";
import Skeleton from "../../../components/Skeleton";
import { useI18n } from "../../../i18n/useI18n";
import type { AgreementSummary } from "../api";

interface AgreementListProps {
  /** null while loading. */
  agreements: AgreementSummary[] | null;
}

/** The user's saved agreements, newest first (R5.2). Each row opens the editor. */
export default function AgreementList({ agreements }: AgreementListProps) {
  const { t, language, formatRelativeTime } = useI18n();

  if (agreements === null) {
    return (
      <ul className="agreement-list" aria-busy="true">
        {Array.from({ length: 3 }, (_, index) => (
          <li className="agreement-row agreement-row--loading" key={index}>
            <Skeleton width="50%" height="1rem" />
            <Skeleton width="30%" height="0.75rem" style={{ marginBlockStart: "0.5rem" }} />
          </li>
        ))}
      </ul>
    );
  }

  if (agreements.length === 0) {
    return (
      <div className="empty">
        <span className="empty__icon" aria-hidden="true">
          <AgreementsIcon size={22} />
        </span>
        <p className="empty__title">{t("agreements.list.empty.title")}</p>
        <p className="empty__body">{t("agreements.list.empty.body")}</p>
      </div>
    );
  }

  return (
    <ul className="agreement-list">
      {agreements.map((agreement) => (
        <li key={agreement.id}>
          <Link className="agreement-row" to={`/agreements/${agreement.id}`}>
            <span className="agreement-row__main">
              <span className="agreement-row__title" dir="auto">
                {agreement.title}
              </span>
              <span className="agreement-row__meta">
                {language === "ur" ? agreement.template_title_ur : agreement.template_title}
                {" · "}
                {formatRelativeTime(agreement.updated_at)}
              </span>
            </span>
            <span className="agreement-row__chips">
              {agreement.missing_count > 0 ? (
                <Chip tone="medium">
                  {t("agreements.missing", { count: agreement.missing_count })}
                </Chip>
              ) : null}
              {agreement.status === "final" ? (
                <Chip tone="ready" icon={<CheckCircleIcon size={13} />}>
                  {t("agreements.status.final")}
                </Chip>
              ) : (
                <Chip>{t("agreements.status.draft")}</Chip>
              )}
            </span>
          </Link>
        </li>
      ))}
    </ul>
  );
}
