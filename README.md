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

## Quick start

```bash
# backend
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1          # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python -m scripts.build_index --reset   # once: builds the law search index (~8 minutes)
uvicorn app.main:app --reload

# frontend (second terminal)
cd frontend
npm install
npm run dev                            # http://localhost:5173
```

The backend needs `backend/.env` with a MongoDB address and a free Groq API key:

```
GROQ_API_KEY=gsk_your_key_here        # free, from https://console.groq.com/keys
```

Without the key the application still runs, but the chatbot, OCR of photos and the agreement
assistant answer "unavailable". Full instructions: [docs/setup.md](docs/setup.md).

### Signing in

| Who | Page | How to get an account |
| --- | ---- | --------------------- |
| A user | http://localhost:5173/login | "Create an account" on the login page, or an administrator creates one |
| An administrator | http://localhost:5173/admin/login | Once, from `backend/`: `python -m scripts.create_admin you@example.com "Your Name"` (asks for a password). After that, administrators are made in the admin panel. |

## Tests

```bash
cd backend  && python -m pytest        # API, pipeline, risk, agreements, dashboard
cd frontend && npm run typecheck && npm run lint && npm test
```

## Important

LegalDocReader gives legal *information*, not legal advice. Answers, risk flags, extracted
details and generated agreements are produced by software and can be wrong; anything that
matters should be checked by a licensed advocate.
