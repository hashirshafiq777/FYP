# Specs

This folder is where a feature is **described before it is built**. We follow
spec-driven development for new modules: the code is written to satisfy a spec that
was agreed first, and every piece of code can be traced back to a line in it.

## How one feature is laid out

Each feature has its own folder with three files, read in this order:

| File | Answers | Written |
|------|---------|---------|
| `01-requirements.md` | **What** must the feature do, and how do we know it is done? User stories with numbered acceptance criteria (`R1.2`). | First |
| `02-design.md` | **How** will it be built? Folder layout, data model, API, the important decisions and why. | Second |
| `03-tasks.md` | **In what steps?** A checklist. Each task names the files it touches and the requirements it satisfies. | Third, then ticked off while coding |

Rules we keep:

1. No code for a feature before its requirements and design exist.
2. Every task in `03-tasks.md` points to requirement ids; every requirement is covered by at least one task and one test.
3. If the code has to differ from the spec, the spec is changed in the same commit. The spec never lies about the code.

## Features

| Feature | Spec | Code |
|---------|------|------|
| Agreement generator | [`agreement-generator/`](agreement-generator/) | `backend/app/agreements/`, `frontend/src/features/agreements/` |

Modules 1 to 4 (authentication, law chatbot, document upload and OCR, risk flagging)
were built before the team adopted this process; they are documented in the main
[`README.md`](../README.md).
