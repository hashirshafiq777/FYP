# API reference

Base URL: `http://localhost:8000/api/v1`

Every error uses the same envelope:

```json
{ "error": { "code": "machine_readable_code", "message": "Human readable message.", "details": [] } }
```

`details` is present only for validation errors.

### `GET /health`

| Status | When                    |
| ------ | ----------------------- |
| `200`  | MongoDB answered a ping |
| `503`  | MongoDB unreachable     |

```bash
curl -i http://localhost:8000/api/v1/health
```

```http
HTTP/1.1 200 OK

{"status":"ok","database":"ok"}
```

```http
HTTP/1.1 503 Service Unavailable

{"error":{"code":"database_unavailable","message":"Database is unavailable."}}
```

### `POST /auth/signup`

Creates an account. **Returns no token** — the client must then log in.
`full_name` is trimmed (1–100 characters), `email` is trimmed and lower-cased, `password`
is 8–128 characters. `role` cannot be set here; every signup is a `user`.

| Status | When                                              |
| ------ | ------------------------------------------------- |
| `201`  | Account created                                   |
| `409`  | Email already registered (case-insensitive)       |
| `422`  | Validation error (bad email, short password, …)   |

```bash
curl -i -X POST http://localhost:8000/api/v1/auth/signup \
  -H 'Content-Type: application/json' \
  -d '{"full_name":"Ayesha Khan","email":"Ayesha@Example.com","password":"S3cure-pass!"}'
```

```http
HTTP/1.1 201 Created

{"id":"6adbd0b95dde127ba5bbc230","full_name":"Ayesha Khan","email":"ayesha@example.com","role":"user","created_at":"2026-10-23T21:25:13.360639Z"}
```

```http
HTTP/1.1 409 Conflict

{"error":{"code":"email_already_registered","message":"An account with this email already exists."}}
```

```http
HTTP/1.1 422 Unprocessable Content

{"error":{"code":"validation_error","message":"Request validation failed.","details":[{"field":"email","message":"value is not a valid email address: An email address must have an @-sign.","type":"value_error"},{"field":"password","message":"String should have at least 8 characters","type":"string_too_short"}]}}
```

### `POST /auth/login`

| Status | When                                                          |
| ------ | ------------------------------------------------------------- |
| `200`  | Credentials accepted                                          |
| `401`  | Wrong password **or** unknown email — identical body for both |
| `422`  | Malformed body                                                |

```bash
curl -i -X POST http://localhost:8000/api/v1/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"email":"ayesha@example.com","password":"S3cure-pass!"}'
```

```http
HTTP/1.1 200 OK

{"access_token":"eyJhbGciOiJIUzI1NiIs…","token_type":"bearer","expires_in":3600}
```

```http
HTTP/1.1 401 Unauthorized

{"error":{"code":"invalid_credentials","message":"Incorrect email or password."}}
```

Token claims are `sub` (user id), `jti` (uuid4), `iat` and `exp`. The role is **not** in the
token; it is read from the database on every request.

### `GET /auth/me`

Requires `Authorization: Bearer <token>`.

| Status | When                                                                                                     |
| ------ | -------------------------------------------------------------------------------------------------------- |
| `200`  | Valid token                                                                                              |
| `401`  | Missing, malformed, expired, revoked, or unknown-user token (the response carries `WWW-Authenticate: Bearer`) |

```bash
curl -i http://localhost:8000/api/v1/auth/me -H "Authorization: Bearer $TOKEN"
```

```http
HTTP/1.1 200 OK

{"id":"6adbd0b95dde127ba5bbc230","full_name":"Ayesha Khan","email":"ayesha@example.com","role":"user","created_at":"2026-10-23T21:25:13.360000Z"}
```

```http
HTTP/1.1 401 Unauthorized
www-authenticate: Bearer

{"error":{"code":"not_authenticated","message":"Not authenticated."}}
```

### `POST /auth/logout`

Requires a valid token. Records the token's `jti` in `revoked_tokens`, so the same token is
refused afterwards even though it has not expired.

| Status | When                                      |
| ------ | ----------------------------------------- |
| `204`  | Token revoked (no body)                   |
| `401`  | Missing, invalid or already-revoked token |

```bash
curl -i -X POST http://localhost:8000/api/v1/auth/logout -H "Authorization: Bearer $TOKEN"
```

```http
HTTP/1.1 204 No Content
```

Calling `/auth/me` with the same token now returns:

```http
HTTP/1.1 401 Unauthorized

{"error":{"code":"not_authenticated","message":"Token has been revoked."}}
```

### `GET /admin/users`  *(admin only)*

Requires a bearer token **for an account whose role is `admin`**. The role is read from
the database on every request, so a promotion or demotion takes effect immediately — a
token minted while the user was an admin stops working the moment the role is removed.

| Status | When                                   |
| ------ | -------------------------------------- |
| `200`  | Caller is an admin                     |
| `401`  | Missing, invalid, expired or revoked token |
| `403`  | Valid token, but not an admin          |

```bash
curl -i "http://localhost:8000/api/v1/admin/users?limit=50&skip=0"   -H "Authorization: Bearer $TOKEN"
```

```http
HTTP/1.1 200 OK

{"items":[{"id":"6adb…","full_name":"Ayesha Khan","email":"ayesha@example.com","role":"user","created_at":"2026-10-23T21:25:13Z"}],"total":1}
```

```http
HTTP/1.1 403 Forbidden

{"error":{"code":"forbidden","message":"You do not have permission to perform this action."}}
```

Password hashes are never selected, let alone returned.

### `PATCH /admin/users/{user_id}/role`  *(admin only)*

| Status | When                                                     |
| ------ | -------------------------------------------------------- |
| `200`  | Role changed                                             |
| `401`  | Not authenticated                                        |
| `403`  | Not an admin — **or** an admin trying to change their own role |
| `404`  | No such user (also returned for a malformed id)          |
| `422`  | Role is not `user` or `admin`                            |

```bash
curl -i -X PATCH http://localhost:8000/api/v1/admin/users/6adb…/role   -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json'   -d '{"role":"admin"}'
```

An admin cannot change their **own** role. Without that guard a sole admin could demote
themselves and leave no way back in through the API.

### Documents  *(private, per-user)*

Metadata only — upload, extraction, OCR and indexing belong to a later module. Every route
requires authentication and is scoped to the caller's own records.

| Method   | Path                      | Status codes                        |
| -------- | ------------------------- | ----------------------------------- |
| `POST`   | `/documents`              | `201`, `401`, `422`                 |
| `GET`    | `/documents`              | `200`, `401`                        |
| `GET`    | `/documents/{id}`         | `200`, `401`, `404`                 |
| `PATCH`  | `/documents/{id}`         | `200`, `401`, `404`, `422`          |
| `DELETE` | `/documents/{id}`         | `204`, `401`, `404`                 |

```bash
curl -i -X POST http://localhost:8000/api/v1/documents   -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json'   -d '{"title":"Office Lease 2026","language":"en","doc_type":"contract"}'
```

```http
HTTP/1.1 201 Created

{"id":"6adc…","title":"Office Lease 2026","language":"en","doc_type":"contract","status":"queued","created_at":"…","updated_at":"…"}
```

**A record belonging to another account returns `404`, not `403`.** A 403 would confirm
that the id exists, which turns the endpoint into an oracle for enumerating other people's
data. From the caller's point of view, a record they do not own simply is not there.

`owner_id` is assigned from the session and is **never** accepted in a request body
(`extra="forbid"` rejects the attempt with 422) and **never** returned in a response.

**Admins are not exempt.** Admins manage the shared legal knowledge base (a later module);
users' private documents are private from everyone, which is the promise the product makes
about confidential contracts.

### Chat  *(private, per-user)*

All routes need a bearer token. A conversation belonging to another account is a `404`.

| Method | Path | Purpose |
| ------ | ---- | ------- |
| `GET` | `/chat/status` | `{providers, llm_model, embedding_model, law_chunks, ready}` |
| `POST` | `/chat/ask` | Ask. Body `{question, conversation_id?, mode?: "law"}`. Omit `conversation_id` to start a thread. Returns `{conversation, question, answer}`; `answer.sources[]` carries `label`, `title`, `section`, `kind` (`statute`/`case`), `url`, `excerpt`, `score`. `503 ai_unavailable` when no provider can answer. |
| `GET` | `/chat/conversations` | Your threads, newest first (`limit`, `skip`) |
| `GET` | `/chat/conversations/{id}` | One thread with all its messages |
| `PATCH` | `/chat/conversations/{id}` | Rename (`{title}`) |
| `DELETE` | `/chat/conversations/{id}` | Delete the thread and its messages (`204`) |

```bash
curl -s -X POST http://localhost:8000/api/v1/chat/ask \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"question":"Section 302 PPC ki saza kya hai?"}'
```

Collections: `conversations {owner_id, title, mode, language, message_count, created_at, updated_at}`
and `messages {owner_id, conversation_id, role, content, language, sources[], provider, created_at}`,
both indexed owner-first like `documents`.

### Making the first admin

Signup can never create an admin — `role` is server-assigned and always `user` — so the
first one is made out of band:

```bash
cd backend
python -m scripts.promote_admin ibad@yopmail.com            # promote
python -m scripts.promote_admin ibad@yopmail.com --role user  # demote
python -m scripts.promote_admin --list                      # show every account and role
```

After that, admins can manage roles through `PATCH /admin/users/{id}/role`.

### Data model

`users`

| Field           | Type              | Notes                                  |
| --------------- | ----------------- | -------------------------------------- |
| `_id`           | ObjectId          |                                        |
| `full_name`     | string            | Trimmed, 1–100 characters              |
| `email`         | string            | Trimmed, lower-cased, **unique index** |
| `password_hash` | string            | Argon2; never leaves the API           |
| `role`          | `user` \| `admin` | Server-assigned, defaults to `user`    |
| `created_at`    | UTC datetime      |                                        |

`revoked_tokens`

| Field        | Type         | Notes                                                                                                   |
| ------------ | ------------ | ------------------------------------------------------------------------------------------------------- |
| `jti`        | string       | Unique index                                                                                            |
| `expires_at` | UTC datetime | **TTL index**, `expireAfterSeconds=0` — rows delete themselves once the JWT would have expired anyway   |

`documents` — private, per-user

| Field        | Type         | Notes                                                                 |
| ------------ | ------------ | --------------------------------------------------------------------- |
| `_id`        | ObjectId     |                                                                       |
| `owner_id`   | ObjectId     | The owning account. **Compound index `(owner_id, created_at desc)`**  |
| `title`      | string       | Trimmed, 1–200 characters                                             |
| `language`   | `en` \| `ur` |                                                                       |
| `doc_type`   | `contract` \| `policy` \| `scan` \| `agreement` |                               |
| `status`     | `queued` → `extracting` → `ocr` → `indexing` → `ready` \| `failed` | Only `queued` is set so far |
| `created_at` | UTC datetime |                                                                       |
| `updated_at` | UTC datetime |                                                                       |

### Documents: upload, re-read, risk review

| Method | Path | Purpose |
| ------ | ---- | ------- |
| POST | `/documents/upload` | Upload a file (`multipart/form-data`, field `file`); returns at once with `status: "queued"` |
| GET | `/documents/{id}` | The document with its `pages`, `fields` and risk flags |
| POST | `/documents/{id}/reprocess` | Read the file again |
| POST | `/documents/{id}/risk-review` | Review the document for risky clauses now |

### Agreements  *(private, per-user)*

| Method | Path | Purpose |
| ------ | ---- | ------- |
| GET | `/agreements/templates` | Agreement types |
| GET | `/agreements/templates/{id}` | One type with its sections and fields |
| POST | `/agreements/autofill` | Suggest form values from chosen documents |
| POST | `/agreements/preview` | Render the agreement text without saving |
| POST | `/agreements` | Save a new agreement |
| GET | `/agreements` | List your agreements |
| GET | `/agreements/{id}` | One agreement with its rendered text |
| PUT | `/agreements/{id}` | Change title, values or status (`draft` / `final`) |
| DELETE | `/agreements/{id}` | Delete |
| GET | `/agreements/{id}/export?format=docx\|pdf` | Download the file |

### Dashboard

| Method | Path | Purpose |
| ------ | ---- | ------- |
| GET | `/dashboard` | The caller's counts, risk breakdown and recent items |

### Agreements: safety (phase 2)

| Method | Path | Purpose |
| ------ | ---- | ------- |
| POST | `/agreements/preview` | Also returns `risks`, `risk_state` and each party's terms; send `accepted_risks` to see the effect of accepting one |
| POST | `/agreements/assistant` | Fill or change the form from an instruction in the user's words |
| POST | `/agreements/{id}/consent` | A party ticks or unticks "I have read and accept" |
| POST | `/agreements/{id}/signatures` | Store or remove the drawn signature of a party or a witness |
| PUT | `/agreements/{id}` with `status: "final"` | Refused with `agreement_blocked_<reason>` until nothing is missing, no risk is open, both parties consented and both signed |

### Admin  *(administrators only)*

| Method | Path | Purpose |
| ------ | ---- | ------- |
| GET | `/admin/overview` | System totals |
| GET | `/admin/users` | All accounts |
| POST | `/admin/users` | Create an account, as a user or an administrator |
| PATCH | `/admin/users/{id}` | Change name, role, `is_active`, or `permissions` (documents, chat, agreements) |
| DELETE | `/admin/users/{id}` | Delete an account and everything it owns |

The interactive reference for every route is served by the running backend at `/docs`.
