# Setup and running

How to install, configure and run LegalDocReader on a development machine.

## Prerequisites

| Tool    | Version                | Notes                                        |
| ------- | ---------------------- | -------------------------------------------- |
| Python  | 3.11 or newer          | Verified on 3.14.7.                          |
| Node.js | 20 or newer            | Verified on 24.14.1 with npm 11.11.0.        |
| MongoDB | 6.0 or newer, or Atlas | See below. The Atlas free tier (M0) is enough. |
| Git     | any recent version     |                                              |

## Quick start on a new machine

The law corpus and chat feature are included. To use Chat, provide your own Groq API key and
connect a local MongoDB installation or your own Atlas cluster. Install Python and Node.js as
listed under [Prerequisites](#prerequisites), then follow these steps:

1. **Get a free key** — go to <https://console.groq.com>, sign in, open
   **API Keys → Create API Key**, give it any name, copy the key (it starts with `gsk_`).
2. **Set up the backend:**

   ```powershell
   cd backend
   python -m venv .venv
   .venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```

   `backend/.env` is already in the repository with the address of the project's online
   database. Add your key to it as a new line, `GROQ_API_KEY=...`, and do not commit that line.
3. **Set up the frontend:**

   ```powershell
   cd frontend
   npm ci
   ```

4. **Run the app:** start the backend with `uvicorn app.main:app --reload` from `backend`, then run `npm run dev` from `frontend`. Open <http://localhost:5173> and sign in.

The laws, case summaries, and practical guides are already included in the repository. On first backend startup, the app downloads the local embedding model and builds its searchable index automatically; allow several minutes and keep the internet connected for this first run. No law files need to be added by hand and no manual index command is required.

If Groq says the key is invalid, create a new one and update `backend/.env`.
Full details: [Module 2 — setting up the chat](#module-2--setting-up-the-chat).

## MongoDB setup

Pick **one** of the three options, then put the resulting URI in `backend/.env`.

### Option A — MongoDB Atlas (no local install)

1. Create a free cluster at <https://www.mongodb.com/cloud/atlas>.
2. **Database Access** → add a database user with a password.
3. **Network Access** → add your current IP address (or `0.0.0.0/0` for development only).
4. **Connect** → *Drivers* → copy the connection string into `backend/.env`:

   ```ini
   MONGODB_URI=mongodb+srv://<user>:<password>@<cluster>.mongodb.net/?retryWrites=true&w=majority
   ```

   If the password contains any of `@ : / ? # [ ] %`, URL-encode it (for example `@` becomes `%40`).

### Option B — Docker (MongoDB only)

```bash
docker compose up -d        # from the repository root
```

```ini
MONGODB_URI=mongodb://localhost:27017
```

Stop with `docker compose down`, or `docker compose down -v` to delete the data too.

### Option C — Local install

Install MongoDB Community Server from
<https://www.mongodb.com/try/download/community>, make sure the service is running, then:

```ini
MONGODB_URI=mongodb://localhost:27017
```

> Collections (`users`, `revoked_tokens`) and their indexes are created automatically on
> application startup. There is no migration step.

## Backend

FastAPI + Pydantic v2 + PyMongo (async) + Argon2 + PyJWT.

### Setup

```bash
cd backend

python -m venv .venv
# Windows (PowerShell):
.venv\Scripts\Activate.ps1
# Windows (Git Bash):
source .venv/Scripts/activate
# macOS / Linux:
source .venv/bin/activate

pip install -r requirements-dev.txt    # requirements.txt alone for runtime only

cp .env.example .env                   # then edit .env
```

Generate a real `JWT_SECRET`:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

### Run

```bash
uvicorn app.main:app --reload
```

| URL                                  | What it is                                          |
| ------------------------------------ | --------------------------------------------------- |
| <http://localhost:8000/docs>          | Swagger UI (**Authorize** button for bearer tokens) |
| <http://localhost:8000/redoc>         | ReDoc                                               |
| <http://localhost:8000/openapi.json>  | OpenAPI schema                                      |
| <http://localhost:8000/api/v1/health> | Health check                                        |

To use Swagger against protected endpoints: call `POST /api/v1/auth/login`, copy the
`access_token`, click **Authorize**, paste the token, then call `/auth/me`.

### Test

```bash
cd backend
pytest                 # 264 tests
pytest -v              # per-test names
pytest tests/test_auth_flow.py::test_logout_revokes_the_token
```

Tests run against a **separate database** whose name must end in `_test`
(`TEST_MONGODB_DB_NAME`, default `legaldocreader_test`). They reuse the same `MONGODB_URI`
as the app, refuse to start if the name does not end in `_test`, and drop the database when
the run finishes. Your development data is never touched.

### Layout

```
backend/
├── app/
│   ├── main.py             App, CORS, gzip, lifespan (connect → indexes → serve → close)
│   ├── core/               config.py (settings), security.py (Argon2, JWT), errors.py
│   ├── db/                 mongo.py (connection, collections), indexes.py
│   ├── api/
│   │   ├── deps.py         get_current_user + require_admin
│   │   └── v1/             Routes only: auth, admin, documents, chat, dashboard, health
│   ├── schemas/            Request/response models: auth, user, document, chat, dashboard
│   ├── services/           All logic: auth, admin, document, document_processing,
│   │                       risk, chat, knowledge, dashboard
│   ├── ai/                 llm, vision (OCR), embeddings, vector_store, chunking, extraction,
│   │                       fields, risk, language, glossary, rewrite, prompts
│   └── agreements/         Agreement generator, self-contained (spec: specs/agreement-generator/)
│       ├── templates/      One file per agreement type + registry.py
│       ├── validation.py   autofill.py   renderer.py   exporter.py
│       └── service.py      schemas.py    router.py
├── scripts/                create_admin.py, promote_admin.py, fetch_laws.py, build_index.py
├── tests/                  One file per area; tests/agreements/ for the agreement generator
├── knowledge/              The shared knowledge base (committed): laws, cases, guides
└── data/                   Git-ignored: embedding model cache, ChromaDB, uploaded files
```


## Module 2 — setting up the chat

Everything below is free. Done once per machine, after the normal [Backend setup](#setup).

### 1. Language-model key (Groq, free)

Create a free account at https://console.groq.com, create an API key, then put it in the
ignored backend/.env file as GROQ_API_KEY=... . Never commit a real key. The default model
is openai/gpt-oss-20b. Optionally set GEMINI_API_KEY; it is used automatically if Groq fails.

### 2. Knowledge base

All statute text, case summaries, and practical guides are committed under backend/knowledge/.
On first backend startup, the app downloads the local embedding model and builds its searchable
index in the background from these sources. Keep the internet connected and allow several minutes
on first launch. The generated model and index stay in ignored backend/data/; users do not need
to add law files or run a separate indexing command. The app reports ready after indexing finishes.

Maintainers can refresh the local index with python -m scripts.build_index --reset. Add a case
or practical guide under knowledge/cases/ or knowledge/guides/; a changed source corpus is
automatically reindexed on the next backend launch.
### 3. Run and try it

Start the backend and frontend as usual, sign in, open **Chat**. `GET /api/v1/chat/status`
(with a token) reports `ready: true` when a key is set and the index is non-empty; the UI
shows a notice otherwise.

Questions the demo is tuned for (the answer comes back in the language you ask in):

- *What is the punishment for theft under the Pakistan Penal Code?*
- *Section 302 PPC ki saza kya hai?*
- *Khula lene ka tareeqa kya hai aur kitna waqt lagta hai?*
- *کیا پولیس بغیر وارنٹ کے گرفتار کر سکتی ہے؟*
- *What does Article 25 of the Constitution guarantee?*
- *Facebook par kisi ki photo bina ijazat lagane ki saza kya hai?* (PECA 2016)
- *Asia Bibi case mein Supreme Court ne kya faisla kiya?*
- *What did the Supreme Court decide in Asma Jilani about the doctrine of necessity?*

### How a question is answered

```
question -> detect language (en / ur / roman-ur)
         -> expand: Roman-Urdu glossary (khula -> "dissolution of marriage by wife") + optional LLM rewrite
         -> retrieve: dense (ChromaDB) + BM25 -> reciprocal-rank fusion -> section-number boost
         -> prompt: system rules + last 4 turns + [labelled passages] + question
         -> Groq (fallback Gemini) -> answer with [Statute s. N] citations
         -> store user + assistant messages (owner-scoped) -> response with `sources`
```

Guardrails: the system prompt forbids answering outside the retrieved passages and asks
the model to say so when the knowledge base does not cover a question; every answer ends
with a not-legal-advice line; sources are returned so the user can check the section.

## Frontend

React 19 + Vite + TypeScript + react-router + plain CSS. No UI kit, no icon library, no
CSS framework.

**See [`frontend/README.md`](../frontend/README.md)** for the design system, the i18n/RTL
layer, validation rules, error handling and how to swap the dashboard's placeholder data
for real endpoints. The essentials:

### Setup and run

```bash
cd frontend
npm install
npm run dev          # http://localhost:5173
```

The app calls the API at the **same origin** it was served from (`/api/v1`); the Vite dev
server proxies `/api` to `http://127.0.0.1:8000`. Nothing to configure for local work.

**Sharing a dev URL (VS Code port forwarding, ngrok, …): forward port 5173 only** — the
API comes through the same tunnel. Set that port's visibility to *Public* if someone else
must open it; a private tunnel answers with a sign-in page, which the app reports as a
network error. See [`frontend/README.md`](../frontend/README.md#port-forwarding--sharing-a-dev-url).

Set `VITE_API_BASE_URL` in `frontend/.env.local` only when the API is on a different host
(a deployed backend). Note that **Vite does not read `.env.example`** — copy it to
`.env.local` first.

### Other commands

```bash
npm run build        # tsc -b && vite build  → dist/
npm run typecheck    # TypeScript only
npm run lint         # oxlint
npm test             # vitest run (184 tests)
npm run preview      # serve the production build
```

### Routes

| Route | Page | Access |
| ----- | ---- | ------ |
| `/` | redirect | Any |
| `/login`, `/signup` | Login, Sign-Up | Public only |
| `/dashboard` | Dashboard (the user's real figures) | Protected |
| `/documents`, `/documents/:documentId` | Documents: upload, extracted text and details, risk review | Protected |
| `/chat`, `/chat/:conversationId` | Chat: Pakistani law, or an uploaded document | Protected |
| `/agreements` | Agreements: template picker and saved agreements | Protected |
| `/agreements/new/:templateId`, `/agreements/:agreementId` | Agreement editor | Protected |
| `/history` | History: conversations, documents and agreements in one list | Protected |
| `/premium` | Premium: a "coming soon" page for users | Protected |
| `/admin/login` | Administrator sign-in | Public |
| `/admin` | Admin panel: accounts, roles, permissions | Administrators |
| anything else | 404 | Any |

`/` goes to `/dashboard` when signed in and `/login` otherwise. Protected routes redirect
signed-out visitors to `/login`, remembering where they were headed; a revoked or expired
token sends them to `/login?reason=expired` with an explanatory banner.

Flow: **Sign-Up → confirmation banner on the Login page with the email pre-filled → Login
→ Dashboard**. Signup returns no token, so the app never pretends the user is signed in
after registering. Log out calls `POST /auth/logout` (which revokes the token server-side),
clears local state and returns to Login.

The UI is fully bilingual: an **English | اردو** toggle switches every string, sets
`<html lang>` and `<html dir>`, and mirrors the layout (the sidebar moves to the right).
The signed-in sections are loaded on demand, so the login page does not download them.

### Layout

```
frontend/src/
├── main.tsx                Fonts, stylesheets, I18nProvider → Router → AuthProvider
├── App.tsx                 Routes (sections are lazy-loaded), AuthGate, root redirect
├── api/                    client.ts (ApiError, timeout, 401, file download), auth, chat, documents
├── auth/                   Context, hook, AuthGate, Protected/PublicOnly routes
├── components/             Shared UI: buttons, fields, banners, chips, icons, skeletons
│   ├── chat/               Composer, MessageBubble, AnswerText, SourceList
│   ├── dashboard/          Stat cards, risk overview, recent lists
│   └── documents/          RiskReview
├── features/
│   └── agreements/         Agreement generator, self-contained (spec: specs/agreement-generator/)
│       ├── api.ts          AgreementsPage.tsx   AgreementEditorPage.tsx   agreements.css
│       └── components/     TemplatePicker, AgreementList, AutofillPanel, AgreementForm, AgreementPreview
├── pages/                  Login, SignUp, Dashboard, Documents, Chat, History, NotFound
├── data/                   dashboardData.ts: loads GET /dashboard (+ dev-only demo fixtures)
├── i18n/                   en.ts, ur.ts, provider, useI18n hook
├── layouts/                AuthLayout (brand panel), AppShell (sidebar/drawer/topbar)
├── lib/                    validation, API error mapping, document error mapping
├── styles/                 tokens.css + one stylesheet per area
└── test/                   Vitest setup and provider helper
```


## Environment variables

### `backend/.env` (copy from `backend/.env.example`)

| Variable                      | Required            | Default                     | Description                                                                                                                  |
| ----------------------------- | ------------------- | --------------------------- | ---------------------------------------------------------------------------------------------------------------------------- |
| `APP_ENV`                     | no                  | `dev`                       | `dev` \| `test` \| `prod`. Outside `dev` the JWT secret policy is enforced and exception details are hidden from responses.   |
| `MONGODB_URI`                 | yes                 | `mongodb://localhost:27017` | Local URI or Atlas `mongodb+srv://…`.                                                                                        |
| `MONGODB_DB_NAME`             | no                  | `legaldocreader`            | Application database.                                                                                                        |
| `JWT_SECRET`                  | **yes outside dev** | example value               | HMAC signing key. Must be at least 32 characters and not the example value when `APP_ENV` is not `dev`, or startup fails.     |
| `JWT_ALGORITHM`               | no                  | `HS256`                     | JWT signing algorithm.                                                                                                       |
| `ARGON2_TIME_COST`            | no                  | `3`                         | Argon2id iterations. Defaults sit above the OWASP minimum (m=19 MiB, t=2, p=1).                                              |
| `ARGON2_MEMORY_COST_KIB`      | no                  | `65536`                     | Argon2id memory in KiB (64 MiB). Raise if the server can afford it.                                                          |
| `ARGON2_PARALLELISM`          | no                  | `4`                         | Argon2id lanes. The test suite overrides all three with low values so it is not minutes of pure hashing.                     |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | no                  | `60`                        | Access token lifetime.                                                                                                       |
| `CORS_ORIGINS`                | no                  | `http://localhost:5173`     | Comma-separated allowed browser origins. Only matters when the browser calls the API cross-origin; the dev proxy makes it same-origin. |
| `TEST_MONGODB_DB_NAME`        | no                  | `legaldocreader_test`       | Database used by `pytest`. **Must end in `_test`.**                                                                          |

### `frontend/.env.local` (copy from `frontend/.env.example`)

| Variable            | Required | Default                        | Description                                                             |
| ------------------- | -------- | ------------------------------ | ----------------------------------------------------------------------- |
| `VITE_API_BASE_URL` | no       | `/api/v1` (same origin)        | Set only when the API is on a different host. Vite exposes only `VITE_`-prefixed variables, and does **not** read `.env.example`. |

> `.env` is git-ignored; `.env.example` is committed. Never commit real credentials.

## Running the whole thing

Two terminals:

```bash
# terminal 1
cd backend && uvicorn app.main:app --reload

# terminal 2
cd frontend && npm run dev
```

Open <http://localhost:5173>, then: create an account → you are sent to Login with a
confirmation banner and your email pre-filled → sign in → the Dashboard shows your name
and email → reload the page (the session survives) → switch to **اردو** and watch the
layout mirror → **Log out** → you are back on Login, and opening
<http://localhost:5173/dashboard> redirects you to Login again.
