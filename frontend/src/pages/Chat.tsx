import { useCallback, useEffect, useRef, useState } from "react";
import { useLocation, useNavigate, useParams } from "react-router-dom";

import {
  ask,
  deleteConversation,
  fetchChatStatus,
  fetchConversation,
  listConversations,
  type ChatMessage,
  type ChatStatus,
  type Conversation,
} from "../api/chat";
import { ApiError } from "../api/client";
import { uploadDocument, waitForDocument } from "../api/documents";
import Banner from "../components/Banner";
import Button from "../components/Button";
import Composer, { type Attachment } from "../components/chat/Composer";
import MessageBubble from "../components/chat/MessageBubble";
import {
  ChatIcon,
  CloseIcon,
  DocumentsIcon,
  DraftIcon,
  MenuIcon,
  ShieldIcon,
} from "../components/icons";
import Skeleton from "../components/Skeleton";
import useDocumentTitle from "../hooks/useDocumentTitle";
import type { TranslationKey } from "../i18n/en";
import { useI18n } from "../i18n/useI18n";
import { apiErrorKey } from "../lib/apiErrors";
import { documentErrorKey, uploadErrorKey, validateFile } from "../lib/documentErrors";

/** Starter questions, one per supported input language, so the demo shows all three. */
const SUGGESTIONS: TranslationKey[] = [
  "chat.suggest.1",
  "chat.suggest.2",
  "chat.suggest.3",
  "chat.suggest.4",
];

/** Starters for a thread that answers from an uploaded file. */
const DOCUMENT_SUGGESTIONS: TranslationKey[] = [
  "chat.suggest.document.1",
  "chat.suggest.document.2",
  "chat.suggest.document.3",
  "chat.suggest.document.4",
];

function isAbort(error: unknown): boolean {
  return error instanceof DOMException && error.name === "AbortError";
}

/** "Ask about this document" on the Documents page arrives here with the document attached. */
function attachmentFromNavigation(state: unknown): Attachment | null {
  if (state === null || typeof state !== "object") return null;
  const attach = (state as { attachDocument?: unknown }).attachDocument;
  if (attach === null || typeof attach !== "object") return null;
  const { id, title } = attach as { id?: unknown; title?: unknown };
  if (typeof id !== "string" || typeof title !== "string") return null;
  return { name: title, stage: "ready", documentId: id };
}

export default function Chat() {
  const { t, formatRelativeTime } = useI18n();
  const navigate = useNavigate();
  const location = useLocation();
  const { conversationId } = useParams<{ conversationId: string }>();
  useDocumentTitle(t("chat.documentTitle"));

  const [status, setStatus] = useState<ChatStatus | null>(null);
  const [conversations, setConversations] = useState<Conversation[] | null>(null);
  // The loaded thread carries the conversation it belongs to, so `messages`
  // is derived: a thread for another id (or a not-yet-fetched one) reads as
  // "loading" instead of flashing stale messages while the fetch is in flight.
  const threadKey = conversationId ?? "new";
  const [thread, setThread] = useState<{ key: string; messages: ChatMessage[] }>({
    key: "new",
    messages: [],
  });
  // A blank conversation has nothing to fetch, so it never reads as loading.
  // The stale thread is left in state on purpose: router navigation lands in
  // a transition after the state update from a send, and resetting here would
  // wipe the answer that navigation is about to show.
  const messages: ChatMessage[] | null =
    thread.key === threadKey ? thread.messages : threadKey === "new" ? [] : null;
  const [sending, setSending] = useState(false);
  const [pendingQuestion, setPendingQuestion] = useState<string | null>(null);
  const [error, setError] = useState<TranslationKey | null>(null);
  // "Ask the chatbot about this" (a risk flag in the agreement editor) arrives
  // with the question already written, ready to send.
  const [draft, setDraft] = useState<string | undefined>(() => {
    const handed = (location.state as { draft?: unknown } | null)?.draft;
    return typeof handed === "string" && handed.trim() ? handed : undefined;
  });
  const [listOpen, setListOpen] = useState(false);
  // A file attached to the next question. It goes with that question only:
  // once it is sent, the conversation itself remembers the document.
  const [attachment, setAttachment] = useState<Attachment | null>(() =>
    attachmentFromNavigation(location.state),
  );
  const attachAbortRef = useRef<AbortController | null>(null);

  const threadWrapRef = useRef<HTMLDivElement>(null);

  const clearAttachment = useCallback(() => {
    attachAbortRef.current?.abort();
    attachAbortRef.current = null;
    setAttachment(null);
  }, []);

  // Stop polling a half-read file when the page goes away.
  useEffect(() => () => attachAbortRef.current?.abort(), []);

  const handleAttach = useCallback(async (file: File) => {
    attachAbortRef.current?.abort();
    const controller = new AbortController();
    attachAbortRef.current = controller;
    setError(null);

    const invalid = validateFile(file);
    if (invalid) {
      setAttachment({ name: file.name, stage: "failed", errorKey: invalid });
      return;
    }

    setAttachment({ name: file.name, stage: "uploading" });
    try {
      const uploaded = await uploadDocument(file, controller.signal);
      setAttachment({ name: file.name, stage: "reading", documentId: uploaded.id });
      const settled = await waitForDocument(uploaded.id, { signal: controller.signal });
      if (controller.signal.aborted) return;
      setAttachment(
        settled.status === "ready"
          ? { name: file.name, stage: "ready", documentId: settled.id }
          : {
              name: file.name,
              stage: "failed",
              documentId: settled.id,
              errorKey: documentErrorKey(settled.error),
            },
      );
    } catch (err: unknown) {
      if (isAbort(err) || controller.signal.aborted) return;
      setAttachment({ name: file.name, stage: "failed", errorKey: uploadErrorKey(err) });
    }
  }, []);

  // --- status + conversation list, once per mount
  useEffect(() => {
    const controller = new AbortController();
    fetchChatStatus(controller.signal)
      .then(setStatus)
      .catch(() => undefined); // The status strip is advisory; failing it must not block chat.
    listConversations(controller.signal)
      .then((result) => setConversations(result.items))
      .catch((err: unknown) => {
        if (!isAbort(err)) setConversations([]);
      });
    return () => controller.abort();
  }, []);

  // --- messages for the selected conversation (skipped when a send just
  // created this thread locally, so the first answer is not fetched twice)
  const loadedKey = thread.key;
  useEffect(() => {
    if (!conversationId || loadedKey === conversationId) return;
    const controller = new AbortController();
    fetchConversation(conversationId, controller.signal)
      .then((detail) => setThread({ key: conversationId, messages: detail.messages }))
      .catch((err: unknown) => {
        if (isAbort(err)) return;
        if (err instanceof ApiError && err.kind === "not_found") {
          navigate("/chat", { replace: true });
          return;
        }
        setThread({ key: conversationId, messages: [] });
        setError(apiErrorKey(err));
      });
    return () => controller.abort();
  }, [conversationId, loadedKey, navigate]);

  // Keep the newest message in view.
  useEffect(() => {
    // Scroll the conversation itself, never the page. With nothing to read yet
    // the view stays at the top, so the greeting is not scrolled out of sight.
    const wrap = threadWrapRef.current;
    if (!wrap) return;
    const hasContent = (messages?.length ?? 0) > 0 || pendingQuestion !== null;
    wrap.scrollTop = hasContent ? wrap.scrollHeight : 0;
  }, [messages?.length, pendingQuestion]);

  const upsertConversation = useCallback((conversation: Conversation) => {
    setConversations((current) => {
      const rest = (current ?? []).filter((item) => item.id !== conversation.id);
      return [conversation, ...rest];
    });
  }, []);

  const handleSend = useCallback(
    async (question: string) => {
      setSending(true);
      setError(null);
      setPendingQuestion(question);
      const documentId = attachment?.stage === "ready" ? (attachment.documentId ?? null) : null;
      try {
        const result = await ask(question, { conversationId: conversationId ?? null, documentId });
        setPendingQuestion(null);
        // Sent: the thread now carries the document, so the chip has done its job.
        if (documentId) clearAttachment();
        setThread((current) => ({
          key: result.conversation.id,
          messages: [
            ...(current.key === threadKey ? current.messages : []),
            result.question,
            result.answer,
          ],
        }));
        upsertConversation(result.conversation);
        if (!conversationId) {
          navigate(`/chat/${result.conversation.id}`, { replace: true });
        }
      } catch (err: unknown) {
        setPendingQuestion(null);
        setDraft(question); // Give the text back so a retry is one click.
        setError(
          err instanceof ApiError && err.code === "ai_unavailable"
            ? "chat.error.unavailable"
            : err instanceof ApiError && err.code === "document_not_ready"
              ? "chat.error.documentNotReady"
              : err instanceof ApiError && err.kind === "not_found"
                ? "chat.error.documentMissing"
                : apiErrorKey(err),
        );
      } finally {
        setSending(false);
      }
    },
    [conversationId, threadKey, navigate, upsertConversation, attachment, clearAttachment],
  );

  const handleDelete = useCallback(
    async (id: string) => {
      try {
        await deleteConversation(id);
        setConversations((current) => (current ?? []).filter((item) => item.id !== id));
        if (id === conversationId) navigate("/chat");
      } catch (err: unknown) {
        setError(apiErrorKey(err));
      }
    },
    [conversationId, navigate],
  );

  // Document mode: the open thread already answers from a file, or one is about to be sent.
  const currentConversation = (conversations ?? []).find((item) => item.id === conversationId);
  const pendingDocument = attachment?.stage === "ready" ? attachment.name : null;
  const documentTitle =
    pendingDocument ??
    (currentConversation?.mode === "document"
      ? (currentConversation.document_title ?? t("chat.mode.document"))
      : null);
  const documentMode = documentTitle !== null;

  // Only the language model is needed to read a document; the law index is not.
  const notReady =
    status !== null && !status.ready && !(documentMode && status.providers.length > 0);
  const loadingThread = messages === null;
  const emptyThread = messages !== null && messages.length === 0 && pendingQuestion === null;

  const conversationList = (
    <aside className={`chat__list${listOpen ? " is-open" : ""}`} aria-label={t("chat.list.label")}>
      <div className="chat__list-head">
        <Button
          size="sm"
          variant="secondary"
          icon={<DraftIcon size={16} />}
          onClick={() => {
            setListOpen(false);
            setDraft(undefined);
            clearAttachment();
            navigate("/chat");
          }}
        >
          {t("chat.new")}
        </Button>
        <button
          type="button"
          className="chat__list-close"
          aria-label={t("common.closeMenu")}
          onClick={() => setListOpen(false)}
        >
          <CloseIcon size={18} />
        </button>
      </div>

      {conversations === null ? (
        <ul className="chat__threads">
          {Array.from({ length: 4 }, (_, index) => (
            <li className="chat__thread" key={index}>
              <Skeleton width="70%" height="0.9rem" />
              <Skeleton width="40%" height="0.7rem" style={{ marginBlockStart: "0.4rem" }} />
            </li>
          ))}
        </ul>
      ) : conversations.length === 0 ? (
        <p className="chat__threads-empty">{t("chat.list.empty")}</p>
      ) : (
        <ul className="chat__threads">
          {conversations.map((conversation) => {
            const active = conversation.id === conversationId;
            return (
              <li className={`chat__thread${active ? " is-active" : ""}`} key={conversation.id}>
                <button
                  type="button"
                  className="chat__thread-open"
                  aria-current={active ? "page" : undefined}
                  onClick={() => {
                    setListOpen(false);
                    if (conversation.id !== conversationId) clearAttachment();
                    navigate(`/chat/${conversation.id}`);
                  }}
                >
                  <span className="chat__thread-title" dir="auto">
                    {conversation.title}
                  </span>
                  <span className="chat__thread-time">
                    {formatRelativeTime(conversation.updated_at)}
                  </span>
                </button>
                <button
                  type="button"
                  className="chat__thread-delete"
                  aria-label={t("chat.delete")}
                  title={t("chat.delete")}
                  onClick={() => void handleDelete(conversation.id)}
                >
                  <CloseIcon size={14} />
                </button>
              </li>
            );
          })}
        </ul>
      )}
    </aside>
  );

  return (
    <div className="chat">
      {listOpen ? (
        <button
          type="button"
          className="chat__backdrop"
          aria-label={t("common.closeMenu")}
          onClick={() => setListOpen(false)}
        />
      ) : null}
      {conversationList}

      <section className="chat__main" aria-label={t("nav.chat")}>
        <header className="chat__head">
          <button
            type="button"
            className="chat__list-toggle"
            aria-label={t("chat.list.label")}
            onClick={() => setListOpen(true)}
          >
            <MenuIcon size={20} />
          </button>
          <div className="chat__head-text">
            <h2 className="chat__title">
              {t(documentMode ? "chat.title.document" : "chat.title")}
            </h2>
            <p className="chat__sub">
              {t(documentMode ? "chat.subtitle.document" : "chat.subtitle")}
            </p>
          </div>
          {documentTitle !== null ? (
            <span
              className="chat__mode chat__mode--document"
              title={t("chat.mode.documentTitle", { title: documentTitle })}
            >
              <DocumentsIcon size={14} />
              <span className="chat__mode-name" dir="auto">
                {documentTitle}
              </span>
            </span>
          ) : (
            <span className="chat__mode" title={t("chat.mode.lawTitle")}>
              <ShieldIcon size={14} />
              <span>{t("chat.mode.law")}</span>
            </span>
          )}
        </header>

        {notReady ? (
          <Banner tone="info" className="chat__notice">
            {status?.providers.length === 0 ? t("chat.notReady.noKey") : t("chat.notReady.noIndex")}
          </Banner>
        ) : null}

        <div className="chat__thread-wrap" ref={threadWrapRef}>
          {loadingThread ? (
            <ul className="chat__messages" aria-busy="true">
              {Array.from({ length: 3 }, (_, index) => (
                <li className={`msg msg--${index % 2 ? "assistant" : "user"}`} key={index}>
                  <div className="msg__bubble">
                    <Skeleton width={index % 2 ? "90%" : "55%"} height="0.9rem" />
                    {index % 2 ? (
                      <Skeleton width="75%" height="0.9rem" style={{ marginBlockStart: "0.5rem" }} />
                    ) : null}
                  </div>
                </li>
              ))}
            </ul>
          ) : emptyThread ? (
            <div className="chat__welcome reveal">
              <span className="chat__welcome-icon" aria-hidden="true">
                <ChatIcon size={24} />
              </span>
              <h3 className="chat__welcome-title">
                {t(documentMode ? "chat.welcome.documentTitle" : "chat.welcome.title")}
              </h3>
              <p className="chat__welcome-body">
                {t(documentMode ? "chat.welcome.documentBody" : "chat.welcome.body")}
              </p>
              {documentMode ? null : (
                <p className="chat__welcome-hint">{t("chat.welcome.attachHint")}</p>
              )}
              <ul className="chat__suggestions">
                {(documentMode ? DOCUMENT_SUGGESTIONS : SUGGESTIONS).map((key) => (
                  <li key={key}>
                    <button
                      type="button"
                      className="chat__suggestion"
                      dir="auto"
                      onClick={() => setDraft(t(key))}
                    >
                      {t(key)}
                    </button>
                  </li>
                ))}
              </ul>
            </div>
          ) : (
            <ul className="chat__messages">
              {(messages ?? []).map((message) => (
                <MessageBubble key={message.id} message={message} />
              ))}
              {pendingQuestion !== null ? (
                <>
                  <li className="msg msg--user">
                    <div className="msg__meta">
                      <span className="msg__who">{t("chat.you")}</span>
                    </div>
                    <div className="msg__bubble">
                      <p className="msg__text" dir="auto">
                        {pendingQuestion}
                      </p>
                    </div>
                  </li>
                  <li className="msg msg--assistant msg--thinking" aria-live="polite">
                    <div className="msg__meta">
                      <span className="msg__who">{t("chat.assistant")}</span>
                    </div>
                    <div className="msg__bubble">
                      <span className="msg__dots" aria-hidden="true">
                        <i />
                        <i />
                        <i />
                      </span>
                      <span className="visually-hidden">
                        {t(documentMode ? "chat.thinking.document" : "chat.thinking")}
                      </span>
                    </div>
                  </li>
                </>
              ) : null}
            </ul>
          )}
        </div>

        {error ? (
          <Banner tone="error" className="chat__notice">
            {t(error)}
          </Banner>
        ) : null}

        <Composer
          disabled={loadingThread}
          sending={sending}
          onSend={handleSend}
          draft={draft}
          attachment={attachment}
          onAttach={(file) => void handleAttach(file)}
          onRemoveAttachment={clearAttachment}
          documentMode={documentMode}
        />
        <p className="chat__disclaimer">{t("app.disclaimer")}</p>
      </section>
    </div>
  );
}
