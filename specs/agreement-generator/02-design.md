# Agreement Generator: Design

Read `01-requirements.md` first. This file says how those requirements are met.

## 1. Overview

```
 pick a template  ->  fill the form  ->  preview  ->  save  ->  export
                         ^
                         |  auto-fill
        +----------------+------------------+
        | documents the user uploaded       |
        | (Module 3: extracted fields+text) |
        +-----------------------------------+
```

The agreement text is never written by the AI. A template is ordinary code: a list
of fields and a list of clauses with `{placeholders}`. Rendering is plain string
substitution, so the same input always gives the same agreement (R7.2).

The AI has exactly one job here: when a form field cannot be filled from a
document's stored fields, look for the value in that document's text (R3.4). What
it returns is checked against the text before it is used (R3.5).

## 2. Where the code lives

One folder per side of the application. The file name says what the file does.

```
backend/app/agreements/
  router.py          HTTP routes only (thin)
  schemas.py         request and response shapes
  service.py         save, list, read, update, delete (always by owner)
  validation.py      field rules: required, CNIC, date, number
  autofill.py        fill form fields from uploaded documents
  renderer.py        template + values -> the agreement as structured text
  exporter.py        structured text -> .docx and .pdf bytes
  templates/
    base.py          the building blocks: Template, Section, Field, Clause
    registry.py      the list of available templates
    rent_agreement.py
    employment_contract.py
    service_agreement.py
    non_disclosure_agreement.py

backend/tests/agreements/
  test_templates_and_rendering.py
  test_autofill.py
  test_agreements_api.py
  test_export.py

frontend/src/features/agreements/
  api.ts                     calls to the backend + TypeScript types
  AgreementsPage.tsx         list of saved agreements + template picker
  AgreementEditorPage.tsx    the form, auto-fill, live preview, save, export
  components/
    TemplatePicker.tsx
    AgreementList.tsx
    AutofillPanel.tsx
    AgreementForm.tsx
    AgreementPreview.tsx
  agreements.css
  AgreementsPage.test.tsx
  AgreementEditorPage.test.tsx
```

Adding a fifth agreement type means adding one file under `templates/` and one line
in `registry.py`. Nothing else changes: the form, preview, auto-fill and export are
all driven by the template definition.

## 3. Template model (`templates/base.py`)

| Type | Holds |
|------|-------|
| `Field` | `key`, `label`, `label_ur`, `kind` (`text`, `textarea`, `date`, `number`, `money`, `cnic`), `required`, `section`, optional `party` (`party_1` or `party_2`), optional `source` (the document-field key that fills it, e.g. `full_name`), `hint` |
| `Section` | `key`, `title`, `title_ur` (groups fields on the form) |
| `Clause` | `heading`, `body` with `{field_key}` placeholders, `requires` (optional field keys; the clause is dropped if any is empty) |
| `Template` | `id`, titles and descriptions in both languages, the names of the two parties ("Landlord" / "Tenant"), `sections`, `fields`, `preamble`, `clauses`, `closing` |

`party` + `source` are what make auto-fill generic: "the `full_name` of whatever
document was chosen for `party_2`" needs no code per template.

## 4. Data model

MongoDB collection `agreements` (index: `owner_id` + `updated_at`).

| Field | Meaning |
|-------|---------|
| `owner_id` | The user who owns it. Present in every query (R5.3). |
| `template_id` | Which template, e.g. `rent_agreement` |
| `title` | Shown in the list; defaults to the template title plus the parties |
| `values` | `{field_key: text}` as typed or auto-filled |
| `sources` | `{field_key: {document_id, document_title, method}}` for auto-filled values (R3.6, R5.4) |
| `status` | `draft` or `final` |
| `created_at`, `updated_at` | Timestamps |

The rendered text is **not** stored. It is produced from `template_id` + `values`
whenever it is needed, so a saved agreement can never disagree with its own form.

## 5. API

All under `/api/v1/agreements`, all require a login token.

| Method | Path | Purpose | Requirements |
|--------|------|---------|--------------|
| GET | `/templates` | List templates (id, titles, descriptions) | R1.1, R1.2 |
| GET | `/templates/{id}` | One template with its sections and fields | R1.3, R2.1, R2.2 |
| POST | `/autofill` | Suggest values from chosen documents | R3 |
| POST | `/preview` | Render values without saving | R4 |
| POST | `` | Save a new agreement | R5.1 |
| GET | `` | List my agreements | R5.2 |
| GET | `/{id}` | One agreement with its rendered text | R5.1 |
| PUT | `/{id}` | Change title, values, sources, status | R2.4, R5.1 |
| DELETE | `/{id}` | Delete | R5.1 |
| GET | `/{id}/export?format=docx\|pdf` | Download the file | R6 |

Errors use the application's existing envelope. A value that fails validation
returns `422` with the field key; marking an incomplete agreement final returns
`422` with every offending field (R2.3, R2.4).

## 6. Auto-fill (`autofill.py`)

Input: template id, the values already in the form, and the chosen documents with
their role (`party_1`, `party_2`, `general`).

Each document is loaded through `document_service.get_owned_record`, the same
owner-filtered lookup the rest of the application uses, so another user's document
is a plain "not found" (R3.9). It must be `ready`.

Two passes, cheapest first:

**Pass 1: stored fields (no AI, instant).** Module 3 already stored labelled fields
for each document.

- A **party** document fills the fields of that party: for each template field
  with `party == role` and a `source`, take the document field with that key.
  Addresses try `current_address`, then `permanent_address`, then `address`.
- A **general** document fills any template field whose key equals a document
  field key (`property_address`, `monthly_rent`, `start_date` ...). If it is an
  older agreement it also fills party fields from `first_party`, `second_party`,
  `first_party_cnic`, `second_party_cnic`.

**Pass 2: search the text (one AI call per document, only if fields are still
empty).** The model is given the document's text and the list of still-empty
fields (key, label, which party), and returns JSON `{key: value}`.

Each returned value is then **verified**: after normalising spaces, case and
quote marks, the value must occur in the document's text. If it does not, it is
dropped (R3.5). CNIC, date and number values must also pass `validation.py`.

Rules applied to both passes:

- A field the user already filled is never touched (R3.7).
- The first document to supply a value wins; later documents do not overwrite it.
- Every value is returned with `document_id`, `document_title` and `method`
  (`fields` or `text`) (R3.6).
- If the AI is unavailable, pass 1's result is returned with
  `text_search: "skipped"` (R3.8).

## 7. Rendering (`renderer.py`)

`render(template, values) -> RenderedAgreement`:

```
title
preamble            (one paragraph naming the parties)
clauses[]           number, heading, text
closing             ("IN WITNESS WHEREOF ...")
signatures[]        the two parties (+ two witness lines)
notice              the draft / not-legal-advice line (R7.1)
missing[]           keys of required fields still empty
```

- Empty **required** value -> `__________` in the text and the key in `missing` (R4.2).
- Clause with an empty **optional** dependency (`requires`) -> dropped; numbering is
  assigned after dropping, so it stays 1, 2, 3 (R4.3).
- Dates are shown as `1 January 2026`; money as `Rs. 45,000`.

The frontend preview and both export formats are built from this one structure,
which is what guarantees R6.2 ("the file says what the preview says").

## 8. Export (`exporter.py`)

| Format | Library | Notes |
|--------|---------|-------|
| `.docx` | python-docx (already used by Module 3) | Title, numbered clauses, signature table |
| `.pdf` | PyMuPDF (already used by Module 3) | Built from the same structure through an HTML story |

No new dependency is added. The file name is `slug(title).docx|pdf`, ASCII letters,
digits and hyphens only (R6.3). The notice (R7.1) is the last paragraph of both.

## 9. Frontend

- **`/agreements`**: template picker on top, the user's saved agreements below.
- **`/agreements/new/:templateId`** and **`/agreements/:agreementId`**: the editor.
  Left: auto-fill panel and the form, section by section. Right: live preview
  (below the form on narrow screens).
- The preview calls `POST /preview` 400 ms after the last keystroke (R4.4).
- A field that was auto-filled shows a small "from *document title*" note until
  the user edits it (R3.6).
- Labels come from the template (English/Urdu); all other text from the
  application's dictionaries (R8.1).
- Download: the file is fetched with the login token and saved through a
  temporary link, because a plain link cannot carry the token.

## 10. Decisions and their reasons

| Decision | Reason |
|----------|--------|
| Templates in code, not AI-written text | A legal document must be the same every time and must have been read by a person. |
| Rendered text is not stored | One source of truth; no stale copies. |
| Verify AI values against the document | The same rule as risk flagging: nothing enters the user's agreement that is not in the user's own document. |
| Stored fields before text search | Free and instant in the common case (ID cards); the AI is used only for what is left. |
| English agreement text | Agreements in Pakistan are normally executed in English; Urdu wording would need its own legal review. |
| Feature folders on both sides | A reader can find the whole feature by its name without knowing the rest of the codebase. |
