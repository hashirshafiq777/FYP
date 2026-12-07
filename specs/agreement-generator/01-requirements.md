# Agreement Generator: Requirements

**Feature folder:** `specs/agreement-generator/`
**Status:** Implemented. Every task in `03-tasks.md` is ticked and its test passes.
**Depends on:** Module 1 (accounts, private data), Module 3 (uploaded documents and their extracted fields)

## 1. Purpose

A user who needs a simple agreement (for example a rent agreement) should not have
to start from a blank page or retype details that are already in documents they
uploaded. They pick an agreement type, the form fills itself from their uploaded
documents (ID cards, older agreements, any document), they correct what is needed,
and they download a clean draft.

## 2. Who uses it

A signed-in user of LegalDocReader. Not a lawyer. May prefer Urdu for the screen
text. Has usually uploaded one or more documents already (Module 3).

## 3. Out of scope

- Legal advice, or a promise that the draft is valid for a particular case.
- Agreement text written freely by the AI. The wording comes from fixed templates.
- Urdu-language agreement text (the screens are bilingual; the agreement itself is English).
- E-signatures, stamp-paper purchase, registration with any authority.
- Templates written by users.

## 4. Requirements

Each requirement is a user story followed by acceptance criteria. "The system
shall" statements are testable, and each is covered by an automated test named in
`03-tasks.md`.

### R1. Choose an agreement type

*As a user, I want to see which agreements I can create, so that I can pick the right one.*

- **R1.1** The system shall offer at least four templates: Rent Agreement, Employment Contract, Service Agreement, Non-Disclosure Agreement.
- **R1.2** Each template shall show a title and a one-line description, in English and in Urdu.
- **R1.3** Asking for a template that does not exist shall return "not found".

### R2. Guided form

*As a user, I want a form that asks only for what this agreement needs, grouped sensibly, so that I know what to fill.*

- **R2.1** Each template shall define its own fields, grouped into sections (the two parties, the subject, money, dates, other terms).
- **R2.2** Each field shall have a label in English and Urdu, a type (text, long text, date, number, money, CNIC), and be marked required or optional.
- **R2.3** A CNIC field shall accept only the form `12345-1234567-1`; a date field only a real date; a number or money field only a number. An invalid value shall be reported against that field.
- **R2.4** A draft may be saved with required fields still empty. It cannot be marked final until every required field is valid.

### R3. Auto-fill from uploaded documents

*As a user, I want the form to fill itself from documents I already uploaded, so that I do not retype names, CNIC numbers and addresses.*

- **R3.1** The user shall be able to choose, from their own ready documents, one document for the first party, one for the second party, and any number of other documents.
- **R3.2** A party document shall fill that party's fields (name, father's name, CNIC number, address) from the document's extracted fields.
- **R3.3** Any other document shall fill matching fields of the agreement (for example property address, rent, dates, and party details when the document is an older agreement).
- **R3.4** Auto-fill shall work for a document of **any kind**: when the stored fields do not cover a form field, the system shall look for the value in the document's stored text.
- **R3.5** A value taken from the document's text shall be accepted only if it is actually present in that text. A value that is not there shall be discarded.
- **R3.6** Every auto-filled value shall be shown with the name of the document it came from, and shall remain editable.
- **R3.7** Auto-fill shall never overwrite a value the user has already typed.
- **R3.8** If the AI service is unavailable, auto-fill shall still return what the stored fields give, and say that the deeper search was skipped.
- **R3.9** A user shall never be able to auto-fill from another user's document; such a document is reported as "not found".

### R4. Preview

*As a user, I want to see the agreement while I fill the form, so that I know what I am producing.*

- **R4.1** The system shall produce the agreement text from the template and the current values: title, opening paragraph, numbered clauses, signature block.
- **R4.2** A required value that is still empty shall appear as a visible blank line (`__________`), never as missing words.
- **R4.3** A clause that depends on an optional value shall be left out when that value is empty, and the remaining clauses shall stay numbered 1, 2, 3 with no gaps.
- **R4.4** The preview shall update when the form changes, without saving.

### R5. Save and manage drafts

*As a user, I want my agreements saved to my account, so that I can come back to them.*

- **R5.1** The user shall be able to save an agreement as a draft, reopen it, change it, and delete it.
- **R5.2** The user shall see a list of their own agreements, newest first, with title, type, status (draft or final) and last change.
- **R5.3** An agreement shall be private to its owner. Another user's agreement is reported as "not found" for reading, changing, exporting and deleting.
- **R5.4** A saved agreement shall remember which documents were used to fill it.

### R6. Export

*As a user, I want to download the agreement, so that I can print it or send it.*

- **R6.1** The user shall be able to download an agreement as a Word file (`.docx`) and as a PDF.
- **R6.2** The downloaded file shall contain the same text as the preview.
- **R6.3** The file name shall be built from the agreement's title using safe characters only.

### R7. Honesty and safety

- **R7.1** Every preview and every exported file shall carry a notice that it is a draft generated by software, not legal advice, and should be reviewed by an advocate before signing.
- **R7.2** The agreement wording shall come only from the reviewed templates in the code. The AI is used only to locate values inside the user's own documents.

### R8. Usability

- **R8.1** All screen text of the feature shall be available in English and Urdu, with right-to-left layout in Urdu.
- **R8.2** The feature shall be usable on a phone-width screen.
- **R8.3** While auto-fill or export is running, the screen shall show that it is working and prevent a double request.

## 5. Traceability

| Requirement | Design section | Tasks |
|-------------|----------------|-------|
| R1 | 3, 5 | T1, T2, T7 |
| R2 | 3, 4 | T1, T3, T8 |
| R3 | 6 | T5, T9 |
| R4 | 7 | T4, T10 |
| R5 | 4, 5 | T6, T7, T11 |
| R6 | 8 | T6, T11 |
| R7 | 7, 8 | T4, T6 |
| R8 | 9 | T7 to T11 |
