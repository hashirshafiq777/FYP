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

---

# Phase 2 tasks (R9 to R15)

## Backend

- [x] **T13. Choice fields, witness fields, three new templates**
  - Files: `templates/base.py`, `templates/property_sale_agreement.py`, `vehicle_sale_agreement.py`, `loan_agreement.py`, `registry.py`, `validation.py`, `renderer.py`
  - Requirements: R9.1, R9.2, R9.3
  - Test: `tests/agreements/test_templates_and_rendering.py`

- [x] **T14. Risk rules and their evaluation**
  - Files: `risk_rules.py`, rules in each template file, `renderer.py`, `schemas.py`
  - Requirements: R10.1 to R10.7, R11.1 to R11.4
  - Test: `tests/agreements/test_risk_rules.py`

- [x] **T15. Party terms and consent**
  - Files: `templates/*.py` (terms), `renderer.py`, `service.py`, `router.py`
  - Requirements: R12.1 to R12.3
  - Test: `tests/agreements/test_signing.py`

- [x] **T16. Signatures, staleness rule, finalising conditions, export**
  - Files: `service.py`, `router.py`, `schemas.py`, `exporter.py`
  - Requirements: R13.1 to R13.5, R11.3
  - Test: `tests/agreements/test_signing.py`, `tests/agreements/test_export.py`

- [x] **T17. Automatic party detection in auto-fill**
  - Files: `autofill.py`
  - Requirements: R14.1, R14.2
  - Test: `tests/agreements/test_autofill.py`

- [x] **T18. Assistant**
  - Files: `assistant.py`, `router.py`, `schemas.py`
  - Requirements: R15.1 to R15.5
  - Test: `tests/agreements/test_assistant.py`

## Frontend

- [ ] **T19. Live risk panel with accept and "ask the chatbot"**
  - Files: `components/RiskPanel.tsx`, `AgreementEditorPage.tsx`, `pages/Chat.tsx`
  - Requirements: R10.3, R10.5, R10.6, R11.1

- [ ] **T20. Review and sign: party terms, tick boxes, signature pads, finalise**
  - Files: `components/ReviewAndSign.tsx`, `components/SignaturePad.tsx`, `AgreementEditorPage.tsx`
  - Requirements: R12, R13

- [ ] **T21. Choice fields, automatic document roles, assistant box**
  - Files: `components/AgreementForm.tsx`, `components/AutofillPanel.tsx`, `components/AssistantBox.tsx`
  - Requirements: R9.2, R14, R15

- [ ] **T22. Full test run, docs, tick this list**
