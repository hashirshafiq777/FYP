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

---

# Phase 2 design: a safe agreement (R9 to R15)

## 11. More templates and choice fields

New files under `backend/app/agreements/templates/`: `property_sale_agreement.py`,
`vehicle_sale_agreement.py`, `loan_agreement.py`. `Field` gains the kind `choice`
with a fixed list of `options` (value + English and Urdu label) and a `default`.
A choice value is shown in the agreement by its label ("the Purchaser"), never by
its stored value. Every template gets `witness_1_*` and `witness_2_*` fields
(one witness per party) through a shared helper in `base.py`.

## 12. Risk rules (`risk_rules.py` + rules next to each template)

```
values ──> template.rules ──> [RiskFlag]   (pure functions, no AI, no I/O)
```

A `Rule` is data plus one small predicate:

| Part | Meaning |
|------|---------|
| `id` | Stable name, e.g. `stamp_duty_on_seller` |
| `severity` | `high`, `medium` or `low` |
| `protects` | `party_1` or `party_2`: whose interest the flag guards |
| `when(values)` | True when the risk is present |
| `title`, `detail`, `advice` | Plain words, English and Urdu |
| `basis` | The provision it rests on, or "common practice" when there is none we can cite with confidence (R10.4) |
| `question` | A ready question for the chatbot (R10.6) |
| `fields` | Form fields involved, so the UI can point at them |
| `acceptance` | The sentence added to the agreement if the protected party accepts (R11.2); absent for a flag that cannot be accepted and must be fixed |

`evaluate(template, values, accepted)` returns each raised flag with a status:
`open`, or `accepted` when its id is in `accepted`. The overall state is
`clear` (no flag), `accepted` (only accepted or low flags) or `open`.

Rules cite only provisions we are sure of: Stamp Act 1899 s. 29(c) (stamp duty
on a conveyance is borne by the purchaser unless agreed otherwise), Income Tax
Ordinance 2001 ss. 236C and 236K (advance tax collected from the seller and from
the purchaser respectively), the Standing Orders Ordinance 1968 (three months'
probation, one month's notice) and the Factories Act 1934 s. 49-B (fourteen days'
annual leave). Everything else is labelled as common practice.

The preview response carries the flags, so they update on every keystroke
together with the text (R10.5). Because rules are code they cost nothing to run.

## 13. Acceptance clauses, special terms and consent

- An accepted flag becomes a clause "Acknowledgement by the Seller: ..." with
  `sign: ["party_1"]`; the renderer places it before the governing-law clause.
- The special-terms clause gets `sign: ["party_1", "party_2"]` (R11.4).
- `terms`: each template lists, per party, the obligations to show on the
  consent screen, as sentences with placeholders (`party_1_terms`,
  `party_2_terms`). They are rendered with the same substitution as clauses, so
  they always match the agreement (R12.1).
- `consents: {party_1: time | null, party_2: time | null}` on the stored record.

## 14. Signatures

`signatures: {role: {name, image, signed_at}}` with roles `party_1`, `party_2`,
`witness_1`, `witness_2`. `image` is a PNG data URL drawn on a canvas, limited to
200 KB and checked to be a real PNG. The exporter places each image above the
signer's line and prints "Signed electronically on <date> at <time> UTC".

**Staleness rule (R13.4):** an update that changes `values` or `accepted_risks`
clears `consents` and `signatures` and returns the agreement to `draft`.

**Finalising** requires, in this order: no missing or invalid required value,
no open high or medium flag, both consents, both party signatures. The response
names the first unmet condition so the page can say exactly what is left.

## 15. Whose document is whose (`autofill.py`)

A source may now have the role `auto`. For such a document:

1. It carries `first_party`/`second_party` fields, or is not an identity
   document → `general`.
2. Its `full_name` matches a party name already in the form (compared after
   lower-casing and removing titles such as "Mr", "Muhammad" is kept) → that party.
3. Otherwise it is returned in `unassigned` and nothing is taken from it (R14.2).

Matching is deliberately strict: every word of the shorter name must appear in
the longer one. A wrong guess would put one person's CNIC under another's name.

## 16. Assistant (`assistant.py`)

`POST /agreements/assistant` with the template id, the current values and the
user's message. One model call returns JSON:

```json
{"set": {"party_1_name": "Ali Raza"}, "add_special_term": "", "reply": "..."}
```

The reply is then treated as untrusted:

- keys not in the template are dropped; `choice` values must be one of the options;
  every value goes through `validation.normalise` (R15.4);
- the assistant cannot touch accepted risks, consents or signatures, because the
  endpoint does not accept or return them (R15.5);
- for each party name it set, the user's ready identity documents are searched
  by name (section 15) and that party's remaining details are filled from the
  match, exactly as auto-fill would (R15.3).

The response lists every change (`field`, `value`, `source`) so the page can show
what was done. If the model is unavailable the endpoint answers 503 and the form
is untouched.
