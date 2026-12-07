import { useState, type FormEvent } from "react";

import Button from "../../../components/Button";
import { ChatIcon } from "../../../components/icons";
import { useI18n } from "../../../i18n/useI18n";
import type { AssistantChange } from "../api";

export interface AssistantTurn {
  /** What the assistant said it did, in the user's language. */
  reply: string;
  changes: AssistantChange[];
}

interface AssistantBoxProps {
  busy: boolean;
  /** The result of the last instruction; null before the first one. */
  last: AssistantTurn | null;
  onAsk: (message: string) => void;
}

/**
 * Tell the form what you want in your own words (R15).
 *
 *   "seller ka naam Ali Raza hai aur gawah Usman Tariq"
 *
 * The assistant only fills fields of this agreement and can add a special
 * term. Every change it made is listed, so nothing happens out of sight. It
 * cannot accept a risk, tick a consent box or sign.
 */
export default function AssistantBox({ busy, last, onAsk }: AssistantBoxProps) {
  const { t, language } = useI18n();
  const [message, setMessage] = useState("");

  const submit = (event: FormEvent) => {
    event.preventDefault();
    const text = message.trim();
    if (!text || busy) return;
    onAsk(text);
    setMessage("");
  };

  return (
    <section className="card assistant" aria-labelledby="assistant-title">
      <header className="assistant__head">
        <span className="assistant__icon" aria-hidden="true">
          <ChatIcon size={20} />
        </span>
        <div>
          <h3 className="assistant__title" id="assistant-title">
            {t("agreements.assistant.title")}
          </h3>
          <p className="assistant__body">{t("agreements.assistant.body")}</p>
        </div>
      </header>

      <form className="assistant__form" onSubmit={submit}>
        <label className="visually-hidden" htmlFor="assistant-message">
          {t("agreements.assistant.label")}
        </label>
        <textarea
          id="assistant-message"
          className="assistant__input"
          rows={2}
          maxLength={1500}
          value={message}
          placeholder={t("agreements.assistant.placeholder")}
          dir="auto"
          disabled={busy}
          onChange={(event) => setMessage(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) submit(event);
          }}
        />
        <Button
          type="submit"
          size="sm"
          loading={busy}
          loadingLabel={t("agreements.assistant.working")}
          disabled={message.trim().length === 0}
        >
          {t("agreements.assistant.send")}
        </Button>
      </form>

      {last ? (
        <div className="assistant__result" role="status">
          {last.reply ? (
            <p className="assistant__reply" dir="auto">
              {last.reply}
            </p>
          ) : null}
          {last.changes.length === 0 ? (
            <p className="assistant__none">{t("agreements.assistant.none")}</p>
          ) : (
            <ul className="assistant__changes">
              {last.changes.map((change) => (
                <li key={change.field}>
                  <span className="assistant__field">{language === "ur" ? change.label_ur : change.label}</span>
                  <span className="assistant__value" dir="auto">
                    {change.value}
                  </span>
                  {change.source === "document" && change.document_title ? (
                    <span className="assistant__source">
                      {t("agreements.autofill.from", { title: change.document_title })}
                    </span>
                  ) : null}
                </li>
              ))}
            </ul>
          )}
        </div>
      ) : null}
    </section>
  );
}
