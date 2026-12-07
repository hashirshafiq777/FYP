# Agreement Generator: Tasks

The work, in the order it is done. Each task lists the files it creates or changes,
the requirements it satisfies, and the test that proves it. A box is ticked only
when the code is written **and** its test passes.

## Backend

- [x] **T1. Template building blocks and the four templates**
  - Files: `backend/app/agreements/templates/base.py`, `registry.py`, `rent_agreement.py`, `employment_contract.py`, `service_agreement.py`, `non_disclosure_agreement.py`
  - Requirements: R1.1, R1.2, R2.1, R2.2
  - Test: `tests/agreements/test_templates_and_rendering.py` (every template is well formed: unique keys, every placeholder has a field, every field has both labels)

- [x] **T2. Schemas and the template routes**
  - Files: `backend/app/agreements/schemas.py`, `router.py`, `backend/app/api/v1/router.py`
  - Requirements: R1.1, R1.2, R1.3
  - Test: `tests/agreements/test_agreements_api.py` (list templates, read one, unknown id is 404)

- [x] **T3. Field validation**
  - Files: `backend/app/agreements/validation.py`
  - Requirements: R2.3, R2.4
  - Test: `tests/agreements/test_templates_and_rendering.py` (CNIC, date, number, required)

- [x] **T4. Renderer**
  - Files: `backend/app/agreements/renderer.py`
  - Requirements: R4.1, R4.2, R4.3, R7.1, R7.2
  - Test: `tests/agreements/test_templates_and_rendering.py` (blanks for missing required values, optional clauses dropped, numbering has no gaps, notice present)

- [x] **T5. Auto-fill**
  - Files: `backend/app/agreements/autofill.py`
  - Requirements: R3.1 to R3.9
  - Test: `tests/agreements/test_autofill.py` (party document, general document, text search, invented value rejected, user's values kept, AI down, another user's document)

- [x] **T6. Storage, export and the remaining routes**
  - Files: `backend/app/agreements/service.py`, `exporter.py`, `router.py`, `backend/app/db/mongo.py`, `backend/app/db/indexes.py`
  - Requirements: R5.1 to R5.4, R6.1 to R6.3, R7.1
  - Tests: `tests/agreements/test_agreements_api.py` (create, list, read, update, finalise, delete, isolation), `tests/agreements/test_export.py` (docx and pdf contain the preview text and the notice)

## Frontend

- [x] **T7. API client, routes and navigation**
  - Files: `frontend/src/features/agreements/api.ts`, `frontend/src/App.tsx`, `frontend/src/i18n/en.ts`, `ur.ts`
  - Requirements: R1, R5.2, R8.1

- [x] **T8. Agreements page: template picker and saved list**
  - Files: `AgreementsPage.tsx`, `components/TemplatePicker.tsx`, `components/AgreementList.tsx`, `agreements.css`
  - Requirements: R1.1, R1.2, R5.1, R5.2, R8.2
  - Test: `AgreementsPage.test.tsx`

- [x] **T9. Auto-fill panel**
  - Files: `components/AutofillPanel.tsx`
  - Requirements: R3.1, R3.6, R3.8, R8.3
  - Test: `AgreementEditorPage.test.tsx`

- [x] **T10. Form and live preview**
  - Files: `AgreementEditorPage.tsx`, `components/AgreementForm.tsx`, `components/AgreementPreview.tsx`
  - Requirements: R2.1 to R2.4, R4.1 to R4.4, R7.1
  - Test: `AgreementEditorPage.test.tsx`

- [x] **T11. Save, finalise, delete, download**
  - Files: `AgreementEditorPage.tsx`
  - Requirements: R5.1, R6.1, R8.3
  - Test: `AgreementEditorPage.test.tsx`

## Finishing

- [x] **T12. Full test run, README entry, tick this list**
  - Backend `pytest`, frontend `tsc`, `oxlint`, `vitest`
