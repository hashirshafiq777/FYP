import { Link } from "react-router-dom";

import { AgreementsIcon, ArrowRightIcon } from "../../../components/icons";
import Skeleton from "../../../components/Skeleton";
import { useI18n } from "../../../i18n/useI18n";
import type { TemplateSummary } from "../api";

interface TemplatePickerProps {
  /** null while loading. */
  templates: TemplateSummary[] | null;
}

/** The agreement types on offer; each card opens the editor for that type (R1). */
export default function TemplatePicker({ templates }: TemplatePickerProps) {
  const { t, language } = useI18n();

  if (templates === null) {
    return (
      <ul className="template-grid" aria-busy="true">
        {Array.from({ length: 4 }, (_, index) => (
          <li className="template-card template-card--loading" key={index}>
            <Skeleton width="60%" height="1.1rem" />
            <Skeleton width="90%" height="0.8rem" style={{ marginBlockStart: "0.6rem" }} />
          </li>
        ))}
      </ul>
    );
  }

  return (
    <ul className="template-grid">
      {templates.map((template) => (
        <li key={template.id}>
          <Link className="template-card" to={`/agreements/new/${template.id}`}>
            <span className="template-card__icon" aria-hidden="true">
              <AgreementsIcon size={20} />
            </span>
            <span className="template-card__text">
              <span className="template-card__title">
                {language === "ur" ? template.title_ur : template.title}
              </span>
              <span className="template-card__body">
                {language === "ur" ? template.description_ur : template.description}
              </span>
            </span>
            <span className="template-card__go">
              <span>{t("agreements.picker.start")}</span>
              <ArrowRightIcon size={16} className="icon-directional" />
            </span>
          </Link>
        </li>
      ))}
    </ul>
  );
}
