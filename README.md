# LegalDocReader

A bilingual (English / Urdu) AI-powered legal document analyzer, built as a web application.
Final-year project, BSCS, KIET.

A user signs in, uploads a legal document or a photo of one, and can then:

- **read it**: the text is extracted page by page (OCR for scans and photos), and key details
  such as names, CNIC numbers, dates and amounts are pulled out;
- **check it**: risky clauses are flagged with a severity, the exact words, why they matter and
  what to ask for;
- **ask about it**: a chat answers only from that document and cites the page; the same chat
  answers general questions about Pakistani law from a knowledge base of 104 statutes,
  40 judgment summaries and 10 practical guides, citing the section it used;
- **draft from it**: an agreement generator with seven agreement types used in Pakistan (rent,
  property sale, vehicle sale, loan, employment, service, NDA). It fills the form from the
  uploaded documents, checks the terms for risks while you type, makes each party read and
  accept its own terms, takes on-screen signatures from the parties and witnesses, and
  exports a Word file or PDF.

Administrators have their own sign-in page and a panel to manage every account.

Everything works in English, Urdu and Roman Urdu.

## Where things are

```
.
├── README.md               This file
├── docs/                   Setup, modules, API reference, design decisions, project proposal
├── specs/                  Specs written before the code (spec-driven development)
│   └── agreement-generator/    01-requirements.md, 02-design.md, 03-tasks.md
├── backend/                FastAPI + MongoDB REST API under /api/v1
│   ├── app/
│   │   ├── api/v1/         Routes only (thin)
│   │   ├── services/       All logic
│   │   ├── ai/             Models: chat, OCR, embeddings, retrieval, risk, field extraction
│   │   ├── agreements/     Agreement generator: one self-contained folder
│   │   ├── schemas/        Request and response models
│   │   ├── core/, db/      Settings, security, errors; MongoDB connection and indexes
│   ├── knowledge/          The law knowledge base (statutes, cases, guides)
│   ├── scripts/            Build the search index, fetch laws, promote an admin
│   └── tests/
├── frontend/               React + Vite + TypeScript web app
│   └── src/
│       ├── pages/          One file per page
│       ├── features/       agreements/: the agreement generator, self-contained
│       ├── components/     Shared UI, grouped by area (chat/, dashboard/, documents/)
│       ├── api/            Calls to the backend
│       └── i18n/, styles/, auth/, layouts/, lib/
└── docker-compose.yml      Optional: MongoDB only
```

## Documentation

| Read this | For |
| --------- | --- |
| [docs/setup.md](docs/setup.md) | Installing, configuring and running the project |
| [docs/modules.md](docs/modules.md) | What each module delivers, where its code is, how it is tested |
| [docs/api-reference.md](docs/api-reference.md) | Every API route |
| [docs/decisions.md](docs/decisions.md) | Design decisions, coding conventions, known hardening items |
| [specs/README.md](specs/README.md) | How we write specs, and the spec of each spec-driven feature |

## Modules

| # | Module | Status |
| - | ------ | ------ |
| 1 | Accounts: sign-up, login, logout, roles, private data per user | Done |
| 2 | Law chatbot: RAG over Pakistani law with citations, three languages | Done |
| 3 | Documents: upload, text extraction, OCR, extracted details, chat over a document | Done |
| 4 | Risk flagging: risky clauses with severity, quote, reason and advice | Done |
| 5 | Agreement generator: seven templates, auto-fill, live risk check, consent, e-signatures, assistant, Word/PDF export (spec-driven) | Done |
| 6 | Dashboard with real data, History, interface and performance finishing | Done |
| 7 | Administration: separate admin sign-in, accounts, roles, per-section permissions | Done |

## Run it on your own computer

Follow these steps in order. Steps 1 to 4 are done once; after that only step 5 is needed.

### 1. Install the tools (once)

| Tool | Version | Download |
| ---- | ------- | -------- |
| Python | 3.11 or newer | https://www.python.org/downloads/ (tick **Add python.exe to PATH** in the installer) |
| Node.js | 20 or newer | https://nodejs.org (the LTS version) |
| Git | any | https://git-scm.com/downloads |

### 2. Get the code (once)

```powershell
git clone https://github.com/hashirshafiq777/FYP.git
cd FYP
git checkout feature/agreement-generator
```

Already cloned? Then, inside the `FYP` folder:

```powershell
git fetch origin
git checkout feature/agreement-generator
git pull
```

### 3. Add the AI key (once)

The chatbot, the reading of photos and scans (OCR), the risk review of uploaded documents and
the agreement assistant all use one free key from Groq.

1. Open https://console.groq.com/keys and sign in (a Google account works).
2. Press **Create API Key**, give it any name, and copy the key. It starts with `gsk_`.
3. Open the file `backend/.env` in Notepad or VS Code and add this line at the end:

   ```
   GROQ_API_KEY=gsk_paste_your_key_here
   ```

4. Save the file. Do not commit or push this line: a key that reaches GitHub is cancelled by Groq.

Without the key the application still opens and everything else works, but those four AI
features answer "not configured".

### 4. Install the project (once)

Open PowerShell in the `FYP` folder.

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
cd ..\frontend
npm install
```

If PowerShell refuses `Activate.ps1` ("running scripts is disabled"), run this once and try again:
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`

### 5. Start it (every time)

Two PowerShell windows, both left open.

**Window 1, the backend:**

```powershell
cd FYP\backend
.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload
```

**Window 2, the frontend:**

```powershell
cd FYP\frontend
npm run dev
```

Then open **http://localhost:5173** in Chrome.

**The first start takes several minutes.** The backend downloads the search model and builds the
law search index by itself (keep the internet connected). The website opens straight away, but
the chatbot says "not ready" until this finishes. Later starts take a few seconds.

### 6. Sign in

| Who | Page | Account |
| --- | ---- | ------- |
| A user | http://localhost:5173/login | Press "Create an account", or an administrator creates one |
| An administrator | http://localhost:5173/admin/login | The administrator account already in the database. To make another, from `backend/`: `python -m scripts.create_admin you@example.com "Your Name"` |

The database is online (MongoDB Atlas) and its address is already in `backend/.env`, so the
accounts and documents are the same on every computer.

### If something does not work

| What you see | What to do |
| ------------ | ---------- |
| Chat says the assistant is not configured | The key is missing or mistyped in `backend/.env` (step 3). Save the file, then stop the backend with Ctrl+C and start it again. |
| Chat says the knowledge base is not ready | The first start is still building the index. Wait a few minutes and reload the page. |
| Login says it cannot reach the server | The backend window is not running, or it stopped with an error. Read the last lines in window 1. |
| The backend cannot connect to the database | The internet is off, or MongoDB Atlas does not allow this network. In Atlas open **Network Access** and add the current IP address. |
| `python` or `npm` is "not recognized" | Install the tool from step 1, then close and reopen PowerShell. |
| A photo or scan gives no text | The Groq key is missing (step 3), or the daily free limit of the key is used up; try again later. |
| Port 8000 or 5173 is already in use | An old window is still running. Close it, or restart the computer. |

More detail: [docs/setup.md](docs/setup.md).

## Tests

```bash
cd backend  && pip install -r requirements-dev.txt && python -m pytest   # 264 tests
cd frontend && npm run typecheck && npm run lint && npm test
```

## Important

LegalDocReader gives legal *information*, not legal advice. Answers, risk flags, extracted
details and generated agreements are produced by software and can be wrong; anything that
matters should be checked by a licensed advocate.
