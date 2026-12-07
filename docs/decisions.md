# Design decisions and conventions

## Decisions

Decisions made while building this foundation, with the reasoning.

1. **Web app, not mobile.** The product needs a side-by-side document viewer, DOCX/PDF
   export, and mixed LTR/RTL text. All three are considerably easier on the web.
2. **PyMongo's `AsyncMongoClient`, not Motor.** Motor is in maintenance mode; the async API
   now lives in PyMongo itself, so this is the forward-looking choice and one dependency fewer.
3. **Argon2id (`argon2-cffi`) over bcrypt.** Memory-hard, the current OWASP recommendation,
   and not subject to bcrypt's 72-byte password truncation.
4. **Stateless JWT plus a revocation list, rather than server-side sessions.** Keeps the API
   stateless for ordinary requests while still making logout *actually* end the session. The
   TTL index keeps the revocation list small on its own — a revoked `jti` is dropped once the
   token would have expired anyway, so the collection never needs pruning.
5. **The role is not a token claim.** `get_current_user` loads the user from MongoDB on every
   request. A little more I/O, but a role change (or a deletion) takes effect immediately
   instead of whenever the token expires. This is also what will make the planned
   `require_admin` dependency trustworthy.
6. **Signup returns a user, not a token.** It keeps registration and authentication separate
   and leaves room for email verification later without changing the contract.
7. **Identical 401 for wrong password and unknown email, plus a dummy Argon2 verification on
   the unknown-email path.** Without the dummy hash the unknown-email branch returns much
   faster, and that timing difference alone reveals which addresses are registered.
8. **`HTTPBearer(auto_error=False)`.** FastAPI's default returns `403` when the
   `Authorization` header is missing, which is the wrong code; raising `401` ourselves (with
   `WWW-Authenticate: Bearer`) matches the HTTP spec and what clients expect.
9. **A centralised error envelope.** One `{"error": {...}}` shape for validation, 4xx and
   unexpected errors, so the frontend has exactly one error path. Exception details are
   included outside `prod` and stripped in `prod`.
10. **Settings validation refuses a weak `JWT_SECRET` outside `dev`.** Missing, shorter than
    32 characters, or still the example value makes startup fail rather than quietly running
    with a guessable signing key. `dev` stays frictionless.
11. **A unique index *and* an application-level duplicate check on email.** The pre-check
    gives a clean `409`; the index is what actually guarantees uniqueness, and
    `DuplicateKeyError` is caught so two concurrent signups still produce `409` rather than
    a 500.
12. **Tests use a `_test`-suffixed database and refuse to run otherwise.** The guard runs at
    conftest import time, so a misconfigured run aborts during collection — before a single
    query reaches a real database. The database is dropped afterwards.
13. **Token in memory, mirrored in `sessionStorage`.** A reload keeps the session, and it
    ends when the tab closes. Every `sessionStorage` access is wrapped in `try/catch`,
    because it throws in some privacy modes. See [Known hardening items](#known-hardening-items).
14. **The stored token is revalidated against `/auth/me` on app load** rather than trusted.
    An expired or revoked token therefore starts the app signed out, and the Workspace never
    renders with stale user data.
15. **CSS logical properties everywhere** (`padding-inline`, `margin-block`,
    `max-inline-size`…). Adding Urdu later becomes a matter of setting `dir="rtl"` rather
    than rewriting the stylesheet.
16. **Plain CSS, no UI library.** Three screens do not justify the dependency, and it leaves
    the choice open for the document viewer, which has the harder requirements.
17. **Dependencies are pinned exactly** in `requirements.txt`, `requirements-dev.txt` and
    `package.json`, so a fresh clone resolves to the versions this was verified against.
18. **`docker-compose.yml` runs MongoDB only.** It is a convenience for developers without a
    local install — not an orchestration story.

## Conventions for future modules

How modules are built in this codebase. New modules also start from a spec: see [`specs/`](../specs/README.md).

### Adding a feature

A new feature is three files:

```
backend/app/api/v1/<module>.py             routes — thin, no logic
backend/app/schemas/<module>.py            request/response models
backend/app/services/<module>_service.py   all logic
```

Then register the router in `app/api/v1/router.py`.

### AI providers

**Implemented in Module 2** — `backend/app/ai/` holds the provider-agnostic layer:
`llm.py` (Groq, Gemini fallback; only `generate()` is used elsewhere), `embeddings.py`
(fastembed, local), `vector_store.py` (ChromaDB), `chunking.py`, `language.py`,
`glossary.py`, `rewrite.py`, `prompts.py`. Swap a provider by editing `llm.py` alone.
OCR stays out until the Documents module needs it.

### Private data vs. the shared knowledge base

**Implemented** — see [`app/services/document_service.py`](../backend/app/services/document_service.py)
for the working pattern to copy.

Every private record carries `owner_id` (ObjectId) and `created_at`. Service functions for
private data take the current user and **always** filter by it. The pattern worth copying
is that there is no way to *reach* a record without naming its owner — one `_owned_filter`
helper builds every query, and no public function accepts a bare id:

```python
def _owned_filter(current_user: CurrentUser, document_id: str | None = None) -> dict:
    query = {"owner_id": ObjectId(current_user.id)}   # always present
    if document_id is not None:
        query["_id"] = ObjectId(document_id)          # added to the same filter
    return query
```

Someone else's record is reported as **404, not 403** — a 403 confirms the id exists.
Admins do not bypass ownership. The shared legal knowledge base has **no** owner and is
admin-managed; users' private documents are private from everyone.

### Long-running jobs

OCR and indexing start with FastAPI `BackgroundTasks` plus a `status` field on the record:

```
queued → extracting → ocr → indexing → ready | failed
```

Introduce a dedicated worker (and the infrastructure it needs) only if a measured need
appears — not in advance.

### Admin endpoints

**Implemented** — `require_admin` lives in [`app/api/deps.py`](../backend/app/api/deps.py)
and is layered on top of `get_current_user`, reading `role` from the database-loaded user:

```python
async def require_admin(current_user: CurrentUserDep) -> CurrentUser:
    if current_user.role != "admin":
        raise ForbiddenError()
    return current_user
```

New admin routes depend on `AdminUserDep` and re-check nothing themselves, so there is one
gate to audit rather than a check repeated in every handler. Signup can never create an
admin; the first one is made with `python -m scripts.promote_admin <email>`.

## Known hardening items

Deliberate, documented trade-offs to revisit before any real deployment.

- **Move the access token to an httpOnly, Secure, SameSite cookie.** The token currently
  lives in memory and is mirrored in `sessionStorage`, which is readable by any script on
  the page, so it is exposed to XSS. A cookie plus CSRF protection is the proper fix; it was
  left out here because it changes the auth contract on both sides and belongs with a
  refresh-token design rather than in the foundation.
- **Refresh tokens.** There is one 60-minute access token and no refresh flow, so a user is
  signed out when it expires.
- **Rate limiting** on `/auth/login` and `/auth/signup` (explicitly out of scope here).
- **Email verification** on signup.
- **Password reset.**
- **`CORS_ORIGINS` must be set to the real origin in production** — the default only covers
  the local Vite dev server.
