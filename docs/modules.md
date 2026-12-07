# Modules

What each module delivers, where its code lives and how it is checked.

## Module 1 status

| Task | Scope | Where it lives | Completion check |
| ---- | ----- | -------------- | ---------------- |
| **M1-T1** Project Setup | Frontend/backend folders, config, test database, both apps run locally | `backend/`, `frontend/`, `backend/app/core/config.py` | Both start; `GET /api/v1/health` returns `{"status":"ok","database":"ok"}` |
| **M1-T2** User Registration | Name/email/password form, duplicate email rejected, password hashed | `api/v1/auth.py`, `services/auth_service.py`, `pages/SignUp.tsx` | `201` on valid; `409` on duplicate (case-insensitive); `422` on invalid |
| **M1-T3** User Login | Login form, hashed-password verification, session, redirect | `api/v1/auth.py`, `auth/AuthContext.tsx`, `pages/Login.tsx` | Valid login opens the dashboard; bad credentials give one generic `401` |
| **M1-T4** Logout & Session Handling | Logout endpoint, protected routes and APIs, expiry clears state | `api/deps.py`, `revoked_tokens` TTL index, `auth/ProtectedRoute.tsx` | After logout the same token gets `401`; protected URLs redirect to `/login?reason=expired` |
| **M1-T5** User Roles | user/admin permissions enforced in APIs | `api/deps.py` (`require_admin`), `api/v1/admin.py`, `scripts/promote_admin.py` | A normal user's valid token gets `403` on every admin route, by direct request |
| **M1-T7** User Data Isolation | `owner_id` on private records, queries filtered by caller | `services/document_service.py`, `api/v1/documents.py` | Account A cannot read, modify or delete account B's records (`404`) |
| **M1-T6** User Workspace | Dashboard navigation, four sections, loading and empty states | `layouts/AppShell.tsx`, `pages/Dashboard.tsx`, `pages/ComingSoon.tsx` | All four sections reachable with consistent navigation |

**Working checkpoint** — register, log in and log out with two accounts; private data stays
isolated; the workspace opens. Covered by `backend/tests/test_data_isolation.py` and
`backend/tests/test_roles.py` (93 backend tests, 148 frontend tests at the end of Module 1).

> Document upload, OCR, extraction, indexing, RAG, drafting and export are **not** in
> Module 1. The `documents` endpoints store metadata only; `status` already carries the
> pipeline states a later module will set.

## Module 2 status

| Task | Scope | Where it lives | Completion check |
| ---- | ----- | -------------- | ---------------- |
| **M2-T1** Knowledge base | 104 federal / ICT statutes fetched from pakistancode.gov.pk and converted to text; 40 landmark-case summaries; 10 practical guides for common citizen legal problems | `backend/scripts/fetch_laws.py`, `backend/knowledge/laws/text/`, `backend/knowledge/cases/`, `backend/knowledge/guides/` | `knowledge/laws/manifest.json` lists 104 statutes; 40 case summaries and 10 practical guides |
| **M2-T2** Chunking & vector store | Section-aware chunking, multilingual embeddings (local, ONNX), ChromaDB | `app/ai/chunking.py`, `app/ai/embeddings.py`, `app/ai/vector_store.py`, `scripts/build_index.py` | First backend launch builds the local index from the committed corpus (~8,700 chunks) |
| **M2-T3** Hybrid retrieval | Dense + BM25 with reciprocal-rank fusion, section-number boost, Roman-Urdu glossary, optional LLM query rewrite | `services/knowledge_service.py`, `app/ai/glossary.py`, `app/ai/rewrite.py` | "Section 302 PPC ki saza kya hai?" returns PPC s. 302 first |
| **M2-T4** Grounded answers | Groq (free) with Gemini fallback; answers only from retrieved passages, cite `[Statute s. N]`, reply in the user's language | `app/ai/llm.py`, `app/ai/prompts.py`, `app/ai/language.py`, `services/chat_service.py` | Answer contains citations that match the returned `sources` |
| **M2-T5** Conversations | Owner-scoped threads and messages in MongoDB, history sent to the model, 404 for other users' threads | `api/v1/chat.py`, `schemas/chat.py`, `services/chat_service.py` | `tests/test_chat.py` (20 tests) |
| **M2-T6** Chat UI | Conversation list, thread, sources panel, typing state, English/Urdu UI, RTL | `frontend/src/pages/Chat.tsx`, `components/chat/`, `styles/chat.css` | `/chat` works; `Chat.test.tsx` (4 tests) |

Asking about an **uploaded** document is now live — see Module 3 below. Risk flagging is
Module 4.

## Module 3 status

Document upload, text extraction and OCR, on branch `feature/document-upload-ocr`.

| Task | Scope | Where it lives | Completion check |
| ---- | ----- | -------------- | ---------------- |
| **M3-T1** Upload | PDF, JPG/PNG/WEBP, DOCX, TXT up to 15 MB; type judged from the bytes, not the name; file kept under the git-ignored `backend/data/uploads/<owner>/<id>.<ext>` | `api/v1/documents.py` (`POST /documents/upload`), `services/document_service.py` | `201` with `status: "queued"`; an `.exe` renamed `.pdf` gets `415`; an oversized file `413` |
| **M3-T2** Text extraction | Page-by-page text from PDF (PyMuPDF), Word (python-docx) and text files, as a background task that moves `status` through `extracting → ocr → indexing → ready \| failed` | `app/ai/extraction.py`, `services/document_processing.py` | `GET /documents/{id}` returns `pages[]` with the text of each page |
| **M3-T3** OCR | A photo, or a PDF page with no text layer, is read by a **vision model** (Groq, Gemini fallback). English and Urdu | `app/ai/vision.py` | A scanned page comes back with `method: "ocr"`; without a key the document fails with `error: "ocr_unavailable"` and can be retried |
| **M3-T4** Field extraction | Name, father's name, CNIC number, dates, addresses, parties, amounts… pulled out as `fields[]` with stable keys, ready to pre-fill agreements later | `app/ai/fields.py` | An uploaded CNIC shows its details on the Documents page |
| **M3-T5** Chat over a document | Attach a file in the chat (paperclip) or press "Ask about this document"; answers come only from that document and cite `[p. N]`. Short documents are sent whole, long ones through owner-filtered vector retrieval | `services/chat_service.py`, `services/knowledge_service.py` | `tests/test_document_upload.py` (20 tests) |
| **M3-T6** Documents page | Upload box, list with live status, extracted details and text, retry, delete; English/Urdu, RTL | `frontend/src/pages/Documents.tsx`, `components/chat/Composer.tsx`, `styles/documents.css` | `Documents.test.tsx` (7 tests), `Chat.test.tsx` |

**Setup for this module:** `pip install -r requirements.txt` (adds PyMuPDF, python-docx,
python-multipart, Pillow). OCR and field extraction use the same `GROQ_API_KEY` as the chat,
with `GROQ_VISION_MODEL` (default `qwen/qwen3.8-27b`) for images; text PDFs, DOCX and TXT
are read without any key.

**Privacy note:** scans and photos are sent to the vision provider to be read. The
Documents page says so next to the upload button. Text PDFs, DOCX and TXT are read locally;
their extracted text goes to the language model only for field extraction and when the user
asks a question about them.

Not in this module: agreement generation (the extracted `fields` are stored for it), risk
flagging, and editing an extracted field by hand.

## Module 4 status

Risk flagging of contract clauses, on branch `feature/risk-flagging` (branched from
`feature/document-upload-ocr`, because it needs uploaded documents).

| Task | Scope | Where it lives | Completion check |
| ---- | ----- | -------------- | ---------------- |
| **M4-T1** Risk review | One model call per ~11,000 characters returns flags as JSON: category, severity (high/medium/low), page, the quoted clause, why it matters and what to ask for, in English and Urdu | `app/ai/risk.py` | `tests/test_risk_review.py` |
| **M4-T2** Grounding | A flag is kept only if its quote is really in the document; the page number is corrected from where the words are found. Invented clauses are dropped | `risk.locate_quote`, `risk.parse` | A flag quoting text that is not in the document does not appear |
| **M4-T3** Score and level | Level = worst flag. Score 0-100 = 30 per high + 15 per medium + 5 per low, capped | `risk.Review` | A lease with one high, one medium and one low flag scores 50 |
| **M4-T4** When it runs | Automatically at upload for contracts, agreements and policies; on request for anything else (`POST /documents/{id}/risk-review`). A failed review is stored as `failed`, never as "no risks" | `services/risk_service.py`, `services/document_processing.py` | An ID card is `skipped`; pressing the button reviews it |
| **M4-T5** Risk section in the UI | Score, counts per severity, each flag with its quote, reason and advice; risk chip in the document list; English/Urdu | `components/documents/RiskReview.tsx` | `RiskReview.test.tsx` |

The risk review uses the same `GROQ_API_KEY` as the chat. It is an AI check: it can miss or
misjudge a clause, the page says so, and it is not legal advice.

## Module 5 status

Agreement generator, built spec-first. The spec is in [`specs/agreement-generator/`](../specs/agreement-generator/):
requirements, design and a task list that maps every task to its files, requirements and tests.

| Area | Where it lives |
| ---- | -------------- |
| Templates (rent agreement, employment contract, service agreement, NDA) | `backend/app/agreements/templates/` |
| Field rules (CNIC, date, number, money) | `backend/app/agreements/validation.py` |
| Auto-fill from uploaded documents (stored fields, then a verified search of the text) | `backend/app/agreements/autofill.py` |
| Template + values → numbered clauses | `backend/app/agreements/renderer.py` |
| Word and PDF export | `backend/app/agreements/exporter.py` |
| Saving, listing, finalising (owner-scoped) and the routes | `backend/app/agreements/service.py`, `router.py`, `schemas.py` |
| Template picker, saved list, editor with live preview | `frontend/src/features/agreements/` |
| Tests | `backend/tests/agreements/` (50), `frontend/src/features/agreements/*.test.tsx` (11) |

The agreement wording comes only from the templates in the code. The language model is used
only to find values in the user's own documents, and a value is kept only if it is really
in the document's text.

## Module 6 status

Dashboard with real data, History, and finishing work.

| Area | What changed | Where it lives |
| ---- | ------------ | -------------- |
| Dashboard | Shows the user's own counts, risk breakdown, most-flagged categories and recent items from one request (`GET /dashboard`); the sample data is now a dev-only demo mode | `services/dashboard_service.py`, `api/v1/dashboard.py`, `frontend/src/data/dashboardData.ts` |
| History | One searchable, filterable list of conversations, documents and agreements | `frontend/src/pages/History.tsx` |
| Chat layout | The chat fills the window: the question box is always on screen and the greeting is never scrolled away | `styles/chat.css`, `styles/shell.css`, `pages/Chat.tsx` |
| Performance | Sections are loaded on demand; API responses are gzip-compressed; a document is indexed while the model calls run; prompts no longer send the document text twice | `App.tsx`, `main.py`, `services/document_processing.py` |
| Fix | Reloading an inner page in development no longer bounces to the dashboard | `auth/AuthContext.tsx` |

### Module 5, phase 2: a safe agreement

| Area | Where it lives |
| ---- | -------------- |
| Seven templates: rent, property sale, vehicle sale, loan, employment, service, NDA | `backend/app/agreements/templates/` |
| Risk rules, checked on every preview without AI (for example: stamp duty put on the seller, possession before full payment, cash payment, missing witnesses) | `backend/app/agreements/risk_rules.py`, rules beside each template |
| Accepting a risk knowingly: a clause signed by that party; special terms signed by both | `renderer.py` |
| Each party's own terms, consent tick boxes, drawn signatures for parties and witnesses, and what "final" requires | `service.py`, `frontend/src/features/agreements/components/ReviewAndSign.tsx`, `SignaturePad.tsx` |
| Working out whose document is whose, strictly by name | `autofill.py` |
| Assistant: fill or change the form from an instruction in English, Urdu or Roman Urdu | `assistant.py`, `components/AssistantBox.tsx` |
| Live risk panel with "ask the chatbot about this" | `components/RiskPanel.tsx` |

## Module 7 status

Administration.

| Area | What it does | Where it lives |
| ---- | ------------ | -------------- |
| Admin sign-in | A separate page, `/admin/login`; only an administrator gets in | `frontend/src/features/admin/AdminLoginPage.tsx`, `AdminRoute.tsx` |
| Admin panel | System totals; create an account; make it a user or an administrator; disable or enable it; switch Documents, Chat and Agreements on or off for it; delete it with everything it owns | `frontend/src/features/admin/AdminPanelPage.tsx`, `backend/app/services/admin_service.py`, `backend/app/api/v1/admin.py` |
| Enforcement | A disabled account is locked out at once; a switched-off section returns 403 on the server and disappears from the sidebar | `backend/app/api/deps.py` |
| First administrator | `python -m scripts.create_admin you@example.com "Your Name"` | `backend/scripts/create_admin.py` |
| Premium | A "coming soon" page for normal users, under History in the sidebar | `frontend/src/pages/Premium.tsx` |
