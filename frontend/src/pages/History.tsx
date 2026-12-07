import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";

import { listConversations } from "../api/chat";
import { listDocuments } from "../api/documents";
import Banner from "../components/Banner";
import { AgreementsIcon, ChatIcon, DocumentsIcon, HistoryIcon } from "../components/icons";
import Skeleton from "../components/Skeleton";
import { listAgreements } from "../features/agreements/api";
import useDocumentTitle from "../hooks/useDocumentTitle";
import type { TranslationKey } from "../i18n/en";
import { useI18n } from "../i18n/useI18n";

type Kind = "conversation" | "document" | "agreement";

interface Entry {
  kind: Kind;
  id: string;
  title: string;
  /** ISO time of the last change; the list is sorted by it. */
  when: string;
  to: string;
}

const FILTERS: { key: Kind | "all"; labelKey: TranslationKey }[] = [
  { key: "all", labelKey: "history.filter.all" },
  { key: "conversation", labelKey: "history.filter.conversations" },
  { key: "document", labelKey: "history.filter.documents" },
  { key: "agreement", labelKey: "history.filter.agreements" },
];

const KIND_LABEL: Record<Kind, TranslationKey> = {
  conversation: "history.kind.conversation",
  document: "history.kind.document",
  agreement: "history.kind.agreement",
};

const KIND_ICON = { conversation: ChatIcon, document: DocumentsIcon, agreement: AgreementsIcon } as const;

/**
 * History: everything the user has asked, uploaded and drafted, newest first,
 * in one searchable list. Each row opens the item where it lives.
 *
 * Built from the three lists the application already has; a list that fails to
 * load is reported, and the other two are still shown.
 */
export default function History() {
  const { t, formatRelativeTime } = useI18n();
  useDocumentTitle(t("nav.history"));

  const [entries, setEntries] = useState<Entry[] | null>(null);
  const [partial, setPartial] = useState(false);
  const [filter, setFilter] = useState<Kind | "all">("all");
  const [query, setQuery] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;
    void Promise.allSettled([listConversations(signal), listDocuments(signal), listAgreements(signal)]).then(
      ([conversations, documents, agreements]) => {
        if (signal.aborted) return;
        const merged: Entry[] = [];
        if (conversations.status === "fulfilled") {
          for (const item of conversations.value.items) {
            merged.push({ kind: "conversation", id: item.id, title: item.title, when: item.updated_at, to: `/chat/${item.id}` });
          }
        }
        if (documents.status === "fulfilled") {
          for (const item of documents.value.items) {
            merged.push({ kind: "document", id: item.id, title: item.title, when: item.created_at, to: `/documents/${item.id}` });
          }
        }
        if (agreements.status === "fulfilled") {
          for (const item of agreements.value.items) {
            merged.push({ kind: "agreement", id: item.id, title: item.title, when: item.updated_at, to: `/agreements/${item.id}` });
          }
        }
        merged.sort((a, b) => b.when.localeCompare(a.when));
        setEntries(merged);
        setPartial([conversations, documents, agreements].some((result) => result.status === "rejected"));
      },
    );
    return () => controller.abort();
  }, []);

  const shown = useMemo(() => {
    const needle = query.trim().toLowerCase();
    return (entries ?? []).filter(
      (entry) =>
        (filter === "all" || entry.kind === filter) &&
        (needle === "" || entry.title.toLowerCase().includes(needle)),
    );
  }, [entries, filter, query]);

  return (
    <div className="history">
      <header className="page-head">
        <h2 className="page-head__title">{t("history.title")}</h2>
        <p className="page-head__subtitle">{t("history.subtitle")}</p>
      </header>

      {partial ? <Banner tone="error">{t("history.partial")}</Banner> : null}

      <section className="card history__card" aria-labelledby="history-list-title">
        <div className="history__controls">
          <div className="history__filters" role="group" aria-label={t("history.filter.label")}>
            {FILTERS.map((item) => (
              <button
                key={item.key}
                type="button"
                className={`history__filter${filter === item.key ? " is-active" : ""}`}
                aria-pressed={filter === item.key}
                onClick={() => setFilter(item.key)}
              >
                {t(item.labelKey)}
              </button>
            ))}
          </div>
          <label className="history__search">
            <span className="visually-hidden" id="history-list-title">
              {t("history.search")}
            </span>
            <input
              type="search"
              value={query}
              placeholder={t("history.search")}
              dir="auto"
              onChange={(event) => setQuery(event.target.value)}
            />
          </label>
        </div>

        {entries === null ? (
          <ul className="history__list" aria-busy="true">
            {Array.from({ length: 5 }, (_, index) => (
              <li className="history__row history__row--loading" key={index}>
                <Skeleton width="55%" height="1rem" />
                <Skeleton width="25%" height="0.75rem" style={{ marginBlockStart: "0.45rem" }} />
              </li>
            ))}
          </ul>
        ) : shown.length === 0 ? (
          <div className="empty">
            <span className="empty__icon" aria-hidden="true">
              <HistoryIcon size={22} />
            </span>
            <p className="empty__title">
              {t(entries.length === 0 ? "history.empty.title" : "history.noMatch")}
            </p>
            {entries.length === 0 ? <p className="empty__body">{t("history.empty.body")}</p> : null}
          </div>
        ) : (
          <ul className="history__list">
            {shown.map((entry) => {
              const Icon = KIND_ICON[entry.kind];
              return (
                <li key={`${entry.kind}-${entry.id}`}>
                  <Link className="history__row" to={entry.to}>
                    <span className={`history__icon history__icon--${entry.kind}`} aria-hidden="true">
                      <Icon size={18} />
                    </span>
                    <span className="history__text">
                      <span className="history__title" dir="auto">
                        {entry.title}
                      </span>
                      <span className="history__meta">
                        {t(KIND_LABEL[entry.kind])}
                        {" · "}
                        {formatRelativeTime(entry.when)}
                      </span>
                    </span>
                  </Link>
                </li>
              );
            })}
          </ul>
        )}
      </section>
    </div>
  );
}
