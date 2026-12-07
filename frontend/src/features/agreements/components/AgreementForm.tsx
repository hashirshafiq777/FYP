import { AlertCircleIcon } from "../../../components/icons";
import en, { type TranslationKey } from "../../../i18n/en";
import { useI18n } from "../../../i18n/useI18n";
import type { FieldSource, TemplateDetail, TemplateField } from "../api";

interface AgreementFormProps {
  template: TemplateDetail;
  values: Record<string, string>;
  /** field key -> error code from the server (`invalid_cnic` ...). */
  errors: Record<string, string>;
  /** Auto-filled fields and the document each value came from. */
  sources: Record<string, FieldSource>;
  disabled?: boolean;
  onChange: (key: string, value: string) => void;
}

function errorKey(code: string): TranslationKey {
  const candidate = `agreements.error.${code}`;
  return candidate in en ? (candidate as TranslationKey) : "error.validation";
}

/**
 * The guided form (R2): the template's fields, grouped into its sections.
 *
 * Which fields exist, their labels, types and whether they are required all
 * come from the template, so this component has no knowledge of any particular
 * agreement. A value that was auto-filled carries a "From: document" note until
 * the user edits it (R3.6).
 */
export default function AgreementForm({ template, values, errors, sources, disabled, onChange }: AgreementFormProps) {
  const { t, language } = useI18n();
  const pick = (english: string, urdu: string) => (language === "ur" && urdu ? urdu : english);

  const renderField = (field: TemplateField) => {
    const id = `agreement-${field.key}`;
    const value = values[field.key] ?? "";
    const error = errors[field.key];
    const source = sources[field.key];
    const hint = pick(field.hint, field.hint_ur);
    const describedBy =
      [error ? `${id}-error` : null, hint && !error ? `${id}-hint` : null, source ? `${id}-source` : null]
        .filter(Boolean)
        .join(" ") || undefined;

    const common = {
      id,
      value,
      disabled,
      "aria-invalid": error ? (true as const) : undefined,
      "aria-describedby": describedBy,
      "aria-required": field.required || undefined,
    };

    return (
      <div
        className={[
          "field",
          error ? "field--invalid" : "",
          source ? "field--autofilled" : "",
          field.kind === "textarea" || field.kind === "choice" ? "agreement-form__wide" : "",
        ]
          .filter(Boolean)
          .join(" ")}
        key={field.key}
      >
        <label className="field__label" htmlFor={id}>
          {pick(field.label, field.label_ur)}
          {field.required ? null : <span className="agreement-form__optional"> ({t("agreements.editor.optional")})</span>}
        </label>
        <div className="field__control">
          {field.kind === "choice" ? (
            // A question with fixed answers: only those answers can be given (R9.2).
            <select
              {...common}
              className="field__input agreement-form__select"
              value={value || field.default || ""}
              onChange={(event) => onChange(field.key, event.target.value)}
            >
              {(field.options ?? []).map((option) => (
                <option key={option.value} value={option.value}>
                  {pick(option.label, option.label_ur)}
                </option>
              ))}
            </select>
          ) : field.kind === "textarea" ? (
            <textarea
              {...common}
              className="field__input agreement-form__textarea"
              rows={3}
              dir="auto"
              onChange={(event) => onChange(field.key, event.target.value)}
            />
          ) : (
            <input
              {...common}
              className="field__input"
              type={field.kind === "date" ? "date" : "text"}
              inputMode={field.kind === "number" || field.kind === "money" ? "numeric" : undefined}
              // CNIC numbers, amounts and dates read left to right in both languages.
              dir={field.kind === "text" ? "auto" : "ltr"}
              autoComplete="off"
              onChange={(event) => onChange(field.key, event.target.value)}
            />
          )}
        </div>
        {error ? (
          <p className="field__error" id={`${id}-error`}>
            <AlertCircleIcon size={15} />
            <span>{t(errorKey(error))}</span>
          </p>
        ) : hint ? (
          <p className="field__hint" id={`${id}-hint`}>
            {hint}
          </p>
        ) : null}
        {source ? (
          <p className="agreement-form__source" id={`${id}-source`}>
            {t("agreements.autofill.from", { title: source.document_title })}
          </p>
        ) : null}
      </div>
    );
  };

  return (
    <form className="agreement-form" noValidate onSubmit={(event) => event.preventDefault()}>
      {template.sections.map((section) => {
        const fields = template.fields.filter((field) => field.section === section.key);
        if (fields.length === 0) return null;
        return (
          <fieldset className="card agreement-form__section" key={section.key}>
            <legend className="agreement-form__legend">{pick(section.title, section.title_ur)}</legend>
            <div className="agreement-form__grid">{fields.map(renderField)}</div>
          </fieldset>
        );
      })}
    </form>
  );
}
