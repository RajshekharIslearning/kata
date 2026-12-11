# Software Requirements Specification — Event Ticket Booking System

**Incubyte Software Craftsperson Apprentice Assessment (TDD kata)**
Saved as `docs/SRS.md` in the assessment repository.

---

## 1. Document Control and Version History

| Field | Value |
|---|---|
| Document | `docs/SRS.md` |
| Version | 0.2 — Draft for human review |
| Status | **Draft. Awaiting author approval of the items in §29.** No implementation has started. |
| Date | 2026-12-11 |
| Author / owner | Rajshekhar |
| Prepared with | Claude (requirements analysis and SRS drafting). AI-assisted; the author must review, understand and own every decision. |
| Authoritative source | `Event_Ticket_Booking_System_Incubyte_Assessment.md` (the "assessment") |
| Context source | `Software_Craftsperson_Apprentice_Job_Description_.md` (the "JD") — culture and expectations only; it adds no technology requirements |
| Assessment received on | **2026-12-10, 22:14 IST (UTC+05:30)** — recorded by the author (= 2026-12-10 16:44 UTC). The repository's first commit must be dated *after* this. |

### 1.1 Version history

| Version | Date | Change | By |
|---|---|---|---|
| 0.1 | 2026-12-11 | Initial full draft generated for review | Claude, reviewed by author *(pending)* |
| 0.2 | 2026-12-11 | Self-audit against the assessment (AMB-28, AMB-29). External review by Gemini: suggestions filtered against the assessment, then applied — Gemini added to AI tools/`prompts/` plan, create-event payload documented, cross-reference and numbering fixes, time-boxing (§20.7). Approval statuses deliberately **not** changed | Claude, per author's instruction |

### 1.2 Legend used throughout this document

**Source tags** (every requirement and decision carries one):

| Tag | Meaning |
|---|---|
| **[A]** | Explicit requirement stated in the assessment. Mandatory. |
| **[J]** | Expectation drawn from the JD (culture, practices). Context only. |
| **[R]** | Engineering **recommendation**. Not mandated by the assessment. |
| **[S]** | **Assumption / interpretation** of something the assessment leaves open. Listed in the ambiguity register (§23) and, where marked, requires human approval. |

**Priority:** **P1** mandatory or integrity-critical · **P2** strongly recommended safeguard · **P3** optional / stretch.
**Keywords:** SHALL = binding once this SRS is approved; SHOULD = strong recommendation; MAY = optional.
**IDs:** `AR-*` assessment requirement (Appendix A) · `FR-*` functional · `BR-*`/`INV-*` business rule/invariant · `NFR-*` non-functional · `AMB-*` ambiguity · `DEC-*` decision · `TC-*` test case · `US-*` user story · `RSK-*` risk.

### 1.3 Decision status at time of writing

| ID | Decision | Status |
|---|---|---|
| DEC-001 | Backend = Python + FastAPI (+ Pydantic, SQLAlchemy, Alembic, Pytest + HTTPX); frontend = React + Tailwind (+ Vitest + RTL); DB = PostgreSQL | **Approved by author, 2026-12-11** (reason given: author is most comfortable with FastAPI and can best understand, debug and defend it) |
| All others | See §29 | Proposed. **For implementers: until the author records a change in §29, the recommended defaults in §23.3 are binding** |

---

## 2. Executive Summary

The assessment asks for a full-stack **Event Ticket Booking System**: users register and log in (JWT), browse and search upcoming events, book tickets, view and cancel their bookings; admins create, update, delete events and add seats. It is graded as much on **engineering craft** (visible TDD, clean code, honest AI usage, Git history) as on functionality.

This SRS specifies a deliberately small system: a **modular-monolith FastAPI service** on **PostgreSQL**, and a **React + Tailwind SPA**. It exposes exactly the **11 endpoints** the assessment names.

Key design decisions:

1. **Overselling is prevented in the database**, not in application code: booking performs one conditional `UPDATE … SET seats_available = seats_available - n WHERE seats_available >= n AND starts_at > now` in the same transaction as the booking insert. `CHECK` constraints are a second line of defence (§12.5).
2. A **conservation invariant** — `capacity = seats_available + Σ tickets of confirmed bookings` — holds after every operation and is asserted in concurrency tests.
3. **Cancellation** atomically claims the booking (`status='confirmed' → 'cancelled'`) and restores seats in one transaction, so double-cancel cannot double-restore.
4. **Bookings are immutable history** with a price snapshot. Events that have any booking cannot be deleted.
5. All time is **UTC**; "now" comes from an **injectable clock** so time rules are unit-testable.
6. Roles are read from the **database on every request**; admins are provisioned by a script, never through the API.
7. **TDD is enforced by workflow**: commit conventions (`test:` → `feat:` → `refactor:`), CI on every push, no squash merges, and a rule that red is only claimed when actually observed.
8. Scope is held tight: no payments, email, caching, queues, or extra business endpoints.

Anything beyond the assessment is labelled **[R]** or **[S]**. Items needing a decision from the author are collected in §23 and §29.

---

## 3. Project Overview

### 3.1 Purpose
Provide a correct, secure, maintainable ticket-booking application that demonstrates TDD, clean design, strong data integrity, and transparent AI-assisted development. **[A][J]**

### 3.2 System context

| Actor | Interaction |
|---|---|
| Guest | Registers, logs in. Nothing else. |
| User (role `user`) | Browses/searches events, books, views and cancels own bookings. |
| Admin (role `admin`) | Everything a user can do, plus event create/update/delete and add-seats. |
| Reviewer / interviewer | Clones the repo, reads README/SRS/history, runs tests, inspects `prompts/`. |
| AI coding agent (Antigravity) | Consumes this SRS to implement under human supervision (§21). |

### 3.3 Operating environment
Local development on Windows/macOS/Linux; PostgreSQL via Docker Compose (or a local install); Python 3.12+; a current Node.js LTS. Live deployment is optional **[A]** and a P3 stretch.

### 3.4 Constraints taken from the assessment **[A]**
Fresh repository; first commit after receiving the assessment; one permitted backend stack; React + HTML5 + CSS3 + Tailwind; persistent database (not in-memory); token-based auth; TDD with visible Red-Green-Refactor; README with "My AI Usage"; `prompts/` with unedited AI conversations; AI co-author trailers; test report; no copied code.

### 3.5 Glossary

| Term | Meaning |
|---|---|
| Capacity | Total seats ever made available for an event (initial seats + all added seats). **[S]** |
| Seats available | Capacity minus tickets held by confirmed bookings. |
| Upcoming | `starts_at > now`. |
| Started | `starts_at <= now`. An event exactly at its start instant has started. **[S]** |
| Booking | One user's reservation of N tickets for one event. All-or-nothing; no partial cancellation. |
| Snapshot | Unit price and total copied onto the booking at booking time. |
| Red / Green / Refactor | Failing test observed → minimal passing change → cleanup with tests green. |

---

## 4. Business Objectives

| ID | Objective | Success measure | Source |
|---|---|---|---|
| BO-1 | Correct business logic | Every rule in §10 has a passing automated test | [A] |
| BO-2 | Strong data integrity | No sequence of requests, concurrent or not, can break INV-1…INV-6 | [A][R] |
| BO-3 | Secure API | Authn/authz/ownership enforced server-side; no sensitive leakage (§17) | [A] |
| BO-4 | Maintainable architecture | Router → service → repository separation; small modules; SOLID applied pragmatically | [A][J] |
| BO-5 | Genuine TDD | Git history shows test-first commits for backend features; CI evidence | [A][J] |
| BO-6 | Responsive, polished UI | Usable at 360 px to desktop; all required states covered | [A] |
| BO-7 | Reproducible workflow | A reviewer can run app and tests from the README in minutes | [A][R] |
| BO-8 | Transparent AI use | Complete `prompts/`, honest "My AI Usage", correct trailers | [A][J] |
| BO-9 | Defensible in interview | Author can explain every design decision in §8–§15 | [A][J] |

---

## 5. Scope and Non-Goals

### 5.1 In scope

| Capability | Source |
|---|---|
| Register, login, JWT auth, role-based authorization (user/admin) | [A] |
| Admin: create / update / delete events; add seats | [A] |
| List upcoming events; search/filter by name, venue, category, date range, price range | [A] |
| Book N tickets; inventory reduction; booking history; cancel own booking before start | [A] |
| React SPA covering registration, login, dashboard, search, booking, My Bookings, admin management | [A] |
| Automated tests (backend, frontend), test report, README, screenshots, AI documentation | [A] |

### 5.2 In-scope technical safeguards (not features) **[R]**
Database `CHECK`/`UNIQUE`/`FK` constraints; `capacity` column to enforce `seats_available ≤ capacity`; injectable clock; request-id logging; `GET /api/health` (operational only, not a business endpoint); CI pipeline; pinned dependencies.

### 5.3 Non-goals (will not be built unless approved)

| Not built | Reason |
|---|---|
| Payments, refunds, invoices | Not required; large surface |
| Email/SMS notifications, password reset, email verification | Not required |
| Coupons, loyalty, social features, recommendations, reviews | Not required |
| Interactive seat maps, per-seat selection | Quantity-only inventory is specified |
| Microservices, queues, Redis/caching, Celery, Kubernetes | No requirement justifies them |
| Real-time updates (WebSocket/SSE) | Not required; stale views are handled by server-side validation |
| Refresh tokens, token revocation, social login | Short-lived access token is sufficient **[S]** |
| Admin user-management UI / role-change endpoint | Admins are provisioned by script (FR-ADMIN-003) |
| `GET /api/events/{id}` | Not in the assessment's endpoint list (AMB-16) |
| Event cancellation by organiser, soft delete/archive, shrinking capacity | Not required; keeps invariants simple |
| Editing or partially cancelling a booking | Only whole-booking cancel is specified |
| Per-user ticket limits, waitlists, idempotency keys | Not required; UI prevents double submit |
| Admin screen listing started/past events | `GET /api/events` returns upcoming events only (per the assessment), so started events are not shown or deletable in the UI; they are immutable anyway (AMB-28) |
| Rate limiting, CAPTCHA | Documented limitation (RSK-09) |
| i18n, dark mode, image upload | Not required |
| Complex analytics/reporting | Not required |

---

## 6. Stakeholders and User Roles

### 6.1 Stakeholders

| Stakeholder | Interest |
|---|---|
| Author (Rajshekhar) | Passes assessment; can defend design and every line |
| Incubyte reviewers | Craftsmanship, TDD evidence, correctness, honesty about AI |
| Interviewers | Depth of understanding in follow-up discussion **[A]** |

### 6.2 Role / permission matrix

Legend: ✓ allowed · ✗ 401 (no/invalid token) · ⛔ 403 (authenticated, wrong role) · own = only the owner (others get 404, AMB-12)

| Operation | Endpoint | Guest | User | Admin |
|---|---|---|---|---|
| Register | `POST /api/auth/register` | ✓ | ✓ | ✓ |
| Login | `POST /api/auth/login` | ✓ | ✓ | ✓ |
| Create event | `POST /api/events` | ✗ | ⛔ | ✓ |
| List upcoming events | `GET /api/events` | ✗ | ✓ | ✓ |
| Search events | `GET /api/events/search` | ✗ | ✓ | ✓ |
| Update event | `PUT /api/events/{id}` | ✗ | ⛔ | ✓ |
| Delete event | `DELETE /api/events/{id}` | ✗ | ⛔ | ✓ |
| Book tickets | `POST /api/events/{id}/book` | ✗ | ✓ | ✓ **[S]** |
| Add seats | `POST /api/events/{id}/add-seats` | ✗ | ⛔ | ✓ |
| My bookings | `GET /api/bookings/me` | ✗ | ✓ (own) | ✓ (own) |
| Cancel booking | `POST /api/bookings/{id}/cancel` | ✗ | ✓ (own) | ✓ (own only) |

Event read endpoints require authentication (AMB-01, **[S]**, approval required). Admins cannot cancel other users' bookings (assessment: only the booker).

---

## 7. User Stories

| ID | Story | FRs |
|---|---|---|
| US-01 | As a visitor, I want to register with name, email and password so that I can book tickets. | FR-AUTH-001, FR-UI-001 |
| US-02 | As a registered user, I want to log in so that I get a session token. | FR-AUTH-002, FR-UI-002 |
| US-03 | As a user, I want my session handled safely, with a clear sign-out and clear expiry handling. | FR-AUTH-003, FR-UI-003 |
| US-04 | As a user, I want to see upcoming events with price and seats left. | FR-EVENT-003, FR-UI-004 |
| US-05 | As a user, I want to search and filter by name, venue, category, date and price. | FR-EVENT-004, FR-UI-005 |
| US-06 | As a user, I want to choose a ticket count and book, seeing the total before confirming. | FR-BOOK-001/002, FR-UI-006 |
| US-07 | As a user, I want the Book button to tell me when an event is sold out or started. | FR-BOOK-003, FR-UI-007 |
| US-08 | As a user, I want my price locked at booking time and never oversold seats. | FR-BOOK-004, FR-BOOK-008 |
| US-09 | As a user, I want to see all my bookings, including cancelled ones. | FR-BOOK-005, FR-UI-008 |
| US-10 | As a user, I want to cancel a booking before the event starts and free the seats. | FR-BOOK-006/007, FR-UI-009 |
| US-11 | As an admin, I want to create events with a unique code. | FR-EVENT-001/002/007, FR-UI-010/011 |
| US-12 | As an admin, I want to update event details. | FR-EVENT-005, FR-UI-011 |
| US-13 | As an admin, I want to delete events that have no bookings. | FR-EVENT-006, FR-UI-012 |
| US-14 | As an admin, I want to add seats to an event. | FR-ADMIN-001, FR-UI-013 |
| US-15 | As the operator, I want admin accounts created safely, never via public signup. | FR-ADMIN-003, FR-AUTH-004 |
| US-16 | As a reviewer, I want to see Red-Green-Refactor in the Git history. | §19, §20 |
| US-17 | As a reviewer, I want an honest, complete record of AI usage. | §21 |
| US-18 | As a reviewer, I want to run the app and tests from the README quickly. | §22 |
| US-19 | As the author, I want the database to reject impossible inventory states even if the code is wrong. | §12.5, §15 |

---

## 8. Technology Stack Evaluation and Decision

### 8.1 Principles
The assessment is the source of truth **[A]**. The JD mentions other technologies (e.g. Java, Rails, Angular, Bootstrap); none are adopted because the assessment does not mandate them **[J]**. Choices below that the assessment does not dictate are labelled **[R]**.

### 8.2 Backend options permitted by the assessment

| Criterion | Node + TypeScript (Express / NestJS) | Python (Django / FastAPI) | Ruby on Rails |
|---|---|---|---|
| Assessment-compatible | Yes | Yes | Yes |
| Implementation complexity | Express: low, hand-built structure. NestJS: more ceremony | FastAPI: low. Django: heavier, batteries included | Low with conventions; needs Ruby fluency |
| TDD ecosystem | Jest/Vitest + Supertest, good | pytest + HTTPX, excellent fixtures and parametrisation | RSpec/Minitest, excellent |
| Maintainability | Good with discipline | Good; explicit, readable | Very good via conventions |
| DB transactions / conditional updates | Good via ORM or query builder | SQLAlchemy gives full control incl. `UPDATE … RETURNING` | ActiveRecord locking helpers |
| Development speed | Good | Very good (Pydantic validation, auto OpenAPI docs) | Very good |
| Fit for this author | Moderate | **High — most comfortable, can debug and defend** | Low |

**DEC-001 (approved by author):** Python + FastAPI. Decisive factor: the author can understand, implement, debug and defend it in the interview. Technically it also gives explicit transaction control, request validation via Pydantic, and a strong test toolchain. Django was not chosen because its admin/ORM conventions add surface the assessment does not need.

### 8.3 Database options and decision

| Criterion | PostgreSQL | SQLite | MongoDB |
|---|---|---|---|
| Assessment status | Permitted (example) | Permitted (example) | Permitted (example) |
| ACID transactions | Full | Full, but single-writer | Multi-document transactions possible but heavier |
| Row-level locking / concurrent writers | Yes (MVCC) | No — database-level write lock; poor model of real concurrent booking | Document-level atomicity |
| `CHECK`/`FK`/`UNIQUE` constraints | Full | Partial, weaker typing | Not relational |
| Relational model fits users/events/bookings | Yes | Yes | Awkward |
| Local development | Docker Compose or install | Zero setup | Install/Docker |
| Testability of concurrency | Realistic | Misleading | Different semantics |

**DEC-002 [R]:** PostgreSQL (16+). Row locks and `UPDATE … RETURNING` make the oversell defence simple, and the same engine is used in development, tests and CI, so concurrency tests are honest. An in-memory database is never used as the application database **[A]**.

### 8.4 Stack decision table

| Layer | Assessment requirement or permitted choices | Recommended selection | Reason | Mandatory or recommendation |
|---|---|---|---|---|
| Backend language/framework | One of: Node+TS (Express/NestJS), Python (Django/FastAPI), Rails | Python 3.12+ with FastAPI + Uvicorn | See DEC-001 | Choice among options is mandatory; selection is the author's decision |
| API style | RESTful API | REST, JSON, OpenAPI auto-generated | FastAPI default; free interactive docs at `/docs` | Mandatory (REST); OpenAPI is recommendation |
| Validation | Not specified | Pydantic v2 | Native to FastAPI; declarative rules; strict types | Recommendation |
| ORM / data access | Not specified | SQLAlchemy 2.x (2.0-style, **synchronous**) + psycopg 3 | Mature; exposes `UPDATE … RETURNING`, constraints; sync keeps transactions simple (DEC-003) | Recommendation |
| Database | Persistent DB, e.g. PostgreSQL/MongoDB/SQLite; not in-memory | PostgreSQL 16+ | DEC-002 | Persistent DB mandatory; PostgreSQL is recommendation |
| Migrations | Not specified | Alembic | Standard with SQLAlchemy; reproducible schema | Recommendation |
| Authentication | Token-based, JWT | PyJWT, HS256, 60-minute access token | Small, well-known; symmetric key suffices for a single service | JWT mandatory (per assessment); library and lifetime are recommendations |
| Password hashing | Not specified | `argon2-cffi` (Argon2id) | Modern memory-hard hash; no 72-byte limit as in bcrypt | Recommendation |
| Settings | Not specified | `pydantic-settings` + `.env` | Typed, validated configuration | Recommendation |
| Backend tests | TDD, high coverage | pytest, HTTPX (via FastAPI `TestClient` and `AsyncClient`), `pytest-cov` | Fixtures, parametrisation, HTTPX is the FastAPI-recommended client | Tests mandatory; tools are recommendations |
| Lint / format (backend) | Clean code | Ruff (lint + format); type hints throughout; mypy **P3 optional** | One fast tool; avoids Black/isort/flake8 sprawl | Recommendation |
| Frontend framework | React | React 18+ | Mandated | **Mandatory** |
| Markup / styling | HTML5, CSS3, Tailwind CSS | HTML5, CSS3, Tailwind CSS | Mandated | **Mandatory** |
| Frontend language | Not specified | TypeScript | Types shared with API contract; catches errors early. **Not** claimed as mandated | Recommendation |
| Build tool | Not specified | Vite | Fast, minimal config | Recommendation |
| Routing | Not specified | React Router | De facto standard | Recommendation |
| State/data fetching | Not specified | React Context (auth) + small custom hooks + `fetch` | Avoids Redux/React Query for ~5 screens | Recommendation |
| Frontend tests | TDD/tests expected | Vitest, React Testing Library, user-event, jest-dom, jsdom | Matches Vite; tests behaviour, not implementation | Recommendation |
| Frontend lint/format | Clean code | ESLint + Prettier | Standard | Recommendation |
| E2E | Not specified | Playwright, one smoke flow | Optional confidence layer | **P3 optional** |
| Containers | Not specified | Docker Compose for PostgreSQL only | Reproducible DB; app runs on host | Recommendation |
| CI | Not specified | GitHub Actions | Shows disciplined quality gates; evidences red/green per push | Recommendation |

Version policy **[R]**: pin Python and Node via `.python-version` / `.nvmrc`, PostgreSQL by major in Compose, and all libraries to exact versions (`requirements*.txt`, `package-lock.json`). Exact versions are chosen at implementation start and recorded in the README; this SRS deliberately does not state them.

### 8.5 Supporting decisions

- **DEC-003 — Synchronous SQLAlchemy (not async).** FastAPI runs `def` endpoints in a threadpool, so sync DB code does not block the event loop. Sync sessions make transaction boundaries and the booking algorithm easier to read and explain. Async adds session-lifecycle and greenlet subtleties with no benefit at this scale. **[R]**
- **DEC-004 — Password hash:** Argon2id with library defaults (parameters recorded in the README). **[R]**
- **DEC-005 — Route prefix** `/api` on every route; paths otherwise exactly as in the assessment. **[S]**
- **DEC-006 — Tests use real PostgreSQL**, never SQLite, because concurrency and constraint behaviour must match production. **[R]**

### 8.6 Rejected / deferred technologies
Redis, Celery, RabbitMQ/Kafka, Kubernetes, GraphQL, Redux, microservices, async SQLAlchemy, Django, ORMs other than SQLAlchemy, UI component libraries (Material UI etc., because Tailwind is mandated and adds enough), Storybook, Terraform. None is justified by a requirement.

---

## 9. Functional Requirements

### 9.1 Conventions
- Paths below are exactly those in the assessment, prefixed with `/api` (DEC-005).
- "Tests" reference the matrix in §19.4. Source tag per requirement; `AR-*` IDs are in Appendix A.
- Check order on every protected endpoint: **authenticate (401) → authorise role (403) → validate input (422) → find resource (404) → business state (409)**.

### 9.2 Authentication and authorization

#### FR-AUTH-001 — Register
- **Source:** [A] AR-AUTH-01 · **Priority:** P1 · **Role:** Guest · **Endpoint:** `POST /api/auth/register`
- **Preconditions:** email not already registered.
- **Expected:** Body `{name, email, password}`. Email is trimmed and lower-cased; password hashed with Argon2id; user stored with role `user`. Returns **201** with `{id, name, email, role, created_at}`.
- **Failure:** 409 `EMAIL_ALREADY_REGISTERED`; 422 `VALIDATION_ERROR` (invalid email, name 1–100 chars, password 8–128 chars, unknown fields such as `role`).
- **Acceptance:** (1) valid request → 201 and a row exists whose hash ≠ plaintext; (2) response never contains a hash; (3) same email in any letter case → 409 and no new row; (4) a `role` field in the body → 422; (5) password length bounds enforced.
- **Tests:** TC-AUTH-001…006, 019, 020.

#### FR-AUTH-002 — Login
- **Source:** [A] AR-AUTH-02 · **P1** · **Guest** · `POST /api/auth/login`
- **Expected:** Body `{email, password}`. Returns **200** `{access_token, token_type: "bearer", expires_in, user: {id, name, email, role}}`. Token claims: `sub` (user id), `iat`, `exp`. No role claim is trusted (FR-AUTH-004).
- **Failure:** 401 `INVALID_CREDENTIALS` with an identical body and similar timing for unknown email and wrong password; 422 for malformed input.
- **Acceptance:** (1) valid credentials → decodable token with `exp` = now + 60 min **[R]**; (2) wrong password and unknown email are indistinguishable; (3) the hash is never returned.
- **Tests:** TC-AUTH-007…009, 018, 021.

#### FR-AUTH-003 — Token authentication on protected endpoints
- **Source:** [A] AR-TECH-04 · **P1** · All authenticated roles
- **Expected:** `Authorization: Bearer <jwt>` is verified (signature, algorithm pinned to HS256, `exp`, `sub`). The user is loaded from the database; the request runs as that user.
- **Failure:** 401 `UNAUTHENTICATED` with header `WWW-Authenticate: Bearer` for: missing header, wrong scheme, malformed token, bad signature, expired token, user no longer exists.
- **Acceptance:** each failure above produces the same envelope; no detail about *why* is leaked beyond the code.
- **Tests:** TC-AUTH-010…013, 015.

#### FR-AUTH-004 — Role-based authorization
- **Source:** [A] AR-TECH-04 / AR-API (admin-only endpoints) · **P1**
- **Expected:** Admin-only endpoints (create/update/delete event, add-seats) require `user.role == 'admin'`, where role is read from the database for the current request.
- **Failure:** authenticated non-admin → 403 `FORBIDDEN`; unauthenticated → 401.
- **Acceptance:** a token minted for a user who is later demoted/deleted does not retain privileges; hiding UI controls is never the only protection.
- **Tests:** TC-AUTH-014, 016; TC-EVENT-011, 032, 036; TC-ADMIN-003.

### 9.3 Events

#### FR-EVENT-001 — Create event
- **Source:** [A] AR-API-03, AR-EVT-01 · **P1** · **Admin** · `POST /api/events`
- **Expected:** Body `{event_code, name, venue, category, starts_at, ticket_price, capacity}` (field rules in FR-EVENT-007). `seats_available` is initialised to `capacity`. Returns **201** with the event. The assessment's "number of seats available" is supplied on create as `capacity` (initial seats); `seats_available` is a *response* field and must not be sent — if it is, the 422 `details` name the field and state that `capacity` is expected. The README and the OpenAPI examples (Pydantic `json_schema_extra`) document this payload.
- **Failure:** 401/403; 409 `EVENT_CODE_EXISTS`; 422 `VALIDATION_ERROR`.
- **Acceptance:** persisted row has `seats_available == capacity`; a duplicate code never creates a second row; a past `starts_at` is rejected **[S]**.
- **Tests:** TC-EVENT-001…011.

#### FR-EVENT-002 — Event code uniqueness
- **Source:** [A] AR-BR-01 · **P1**
- **Expected:** Code is trimmed and upper-cased before validation (`" tech-1 "` → `TECH-1`). Uniqueness is enforced by a database `UNIQUE` constraint; the service catches the constraint violation and returns 409 (no check-then-insert race). Applies to create **and** update.
- **Failure:** 409 `EVENT_CODE_EXISTS` with a clear message naming the code.
- **Acceptance:** codes differing only by case/whitespace collide; updating an event to its own current code succeeds.
- **Tests:** TC-EVENT-002…004, 027; TC-DB-004.

#### FR-EVENT-003 — List upcoming events
- **Source:** [A] AR-API-04, AR-FE-03 · **P1** · **User/Admin** · `GET /api/events`
- **Expected:** Returns events with `starts_at > now`, ordered `starts_at ASC, id ASC`, in the pagination envelope (`page` default 1, `page_size` default 20, max 100). Sold-out events are included with `seats_available = 0`.
- **Failure:** 401; 422 for bad pagination values.
- **Acceptance:** an event whose `starts_at` equals the current instant is excluded; past events never appear.
- **Tests:** TC-EVENT-012…015.

#### FR-EVENT-004 — Search / filter events
- **Source:** [A] AR-API-05, AR-FE-04 · **P1** · **User/Admin** · `GET /api/events/search`
- **Expected:** Optional query parameters, combined with **AND**: `name`, `venue` (case-insensitive substring), `category` (exact), `date_from`, `date_to` (ISO-8601 datetimes with offset, inclusive), `min_price`, `max_price` (inclusive), plus `page`, `page_size`. Only upcoming events are searched **[S]**. With no filters it behaves like the list.
- **Failure:** 401; 422 for naive datetimes, unknown category, `date_from > date_to`, `min_price > max_price`, negative prices.
- **Acceptance:** `%` and `_` in text are matched literally; no match → 200 with `items: []`; `/events/search` is never captured by `/events/{id}`.
- **Tests:** TC-EVENT-016…025.

#### FR-EVENT-005 — Update event
- **Source:** [A] AR-API-06 · **P1** · **Admin** · `PUT /api/events/{id}`
- **Expected:** Full replacement of editable fields `{event_code, name, venue, category, starts_at, ticket_price}`. Inventory fields (`capacity`, `seats_available`) are **not** editable here; unknown fields → 422 (AMB-06). Returns **200**.
- **Failure:** 404 `EVENT_NOT_FOUND`; 409 `EVENT_CODE_EXISTS`; 409 `EVENT_ALREADY_STARTED` (started events are historical and immutable **[S]**); 422.
- **Acceptance:** price change never alters existing bookings; `starts_at` must remain in the future.
- **Tests:** TC-EVENT-026…032.

#### FR-EVENT-006 — Delete event
- **Source:** [A] AR-API-07 · **P1** · **Admin** · `DELETE /api/events/{id}`
- **Expected:** Event with **no bookings of any status** is deleted → **204**. The foreign key is `ON DELETE RESTRICT`; a violation is translated to 409.
- **Failure:** 404; 409 `EVENT_HAS_BOOKINGS` (event and bookings untouched) **[S]**.
- **Acceptance:** booking history is never lost or orphaned, including under a concurrent booking (TC-CONC-009).
- **Tests:** TC-EVENT-033…037; TC-DB-007.

#### FR-EVENT-007 — Event data and validation

| Field | Rule |
|---|---|
| `id` | Server-generated integer **[A]** (unique ID) |
| `event_code` | Required. Trim + upper-case; must match `^[A-Z0-9][A-Z0-9_-]{2,29}$` **[S]** |
| `name` | Required, trimmed, 1–150 chars |
| `venue` | Required, trimmed, 1–200 chars |
| `category` | Required, one of `concert`, `conference`, `sports`, `theatre`, `other` **[S]** (AMB-13) |
| `starts_at` | Required ISO-8601 datetime **with timezone offset**; naive values rejected; must be `> now` on create/update **[S]** |
| `ticket_price` | Required decimal, `0.00 ≤ p ≤ 1,000,000.00`, at most 2 decimal places (never silently rounded); `0` allowed **[S]** (AMB-14) |
| `capacity` (create only) | Required strict integer `1…1,000,000` |
| `seats_available` | Server-managed, never client-supplied |

Request models forbid unknown fields. Strings are stored as received after trim (no HTML sanitisation; React escapes output).
**Tests:** TC-EVENT-005…010, 029.

### 9.4 Admin

#### FR-ADMIN-001 — Add seats
- **Source:** [A] AR-API-09 · **P1** · **Admin** · `POST /api/events/{id}/add-seats`
- **Expected:** Body `{seats}` strict integer `1…100000`. One atomic statement increases **both** `capacity` and `seats_available` by `seats`. Returns **200** with the event.
- **Failure:** 404; 409 `EVENT_ALREADY_STARTED`; 409 `CAPACITY_LIMIT_EXCEEDED` (capacity would exceed 1,000,000); 422.
- **Acceptance:** concurrent add-seats and bookings never lose an update; INV-2 holds.
- **Tests:** TC-ADMIN-001…005; TC-CONC-007.

#### FR-ADMIN-002 — Admin-only enforcement
- **Source:** [A] · **P1**
- **Expected:** All four admin operations reject guests (401) and users (403) **before** body validation or any database change.
- **Tests:** TC-AUTH-014…016; TC-EVENT-011/032/036; TC-ADMIN-003.

#### FR-ADMIN-003 — Admin provisioning
- **Source:** [S] AMB-05 · **P1**
- **Expected:** A script `python -m scripts.create_admin --email … --name …` creates (or promotes, idempotently) an admin; the password is read from an interactive prompt or `ADMIN_PASSWORD` env var, never a CLI argument, and is hashed identically to FR-AUTH-001. No default admin and no credentials appear in migrations, code or the repo.
- **Failure:** exits non-zero on weak password (<8) or invalid email.
- **Tests:** TC-ADMIN-006, 007.

### 9.5 Bookings

#### FR-BOOK-001 — Book tickets
- **Source:** [A] AR-API-08 · **P1** · **User/Admin** · `POST /api/events/{id}/book`
- **Preconditions:** authenticated; event exists, has not started, has enough seats.
- **Expected:** Body `{tickets}`. In **one transaction**: reserve seats (conditional update) and insert a `confirmed` booking with price snapshot. Returns **201** with the booking (§16).
- **Failure precedence:** 404 `EVENT_NOT_FOUND` → 409 `EVENT_ALREADY_STARTED` → 409 `INSUFFICIENT_SEATS`; 422 for invalid `tickets`; 401. On every failure, seats and booking rows are unchanged.
- **Acceptance:** seats decrease by exactly `tickets`; exactly one booking row is created; response total equals unit price × tickets.
- **Tests:** TC-BOOK-001…014.

#### FR-BOOK-002 — Ticket quantity validation
- **Source:** [A] AR-BR-02 · **P1**
- **Expected:** `tickets` is a strict JSON integer ≥ 1. `0`, negatives, `1.5`, `"2"`, `true`, `null`, missing → 422 `VALIDATION_ERROR`. `tickets > seats_available` → 409 `INSUFFICIENT_SEATS` with a clear message. `tickets == seats_available` succeeds.
- **Acceptance:** `seats_available` is identical before and after any rejected request.
- **Tests:** TC-BOOK-004…007.

#### FR-BOOK-003 — Past/started events cannot be booked
- **Source:** [A] AR-BR-03 · **P1**
- **Expected:** Booking is allowed only if `now < starts_at`. Equality counts as started.
- **Tests:** TC-BOOK-008, 009.

#### FR-BOOK-004 — Booking record and price snapshot
- **Source:** [A] AR-BR-04 (total = price at booking × tickets); storing the unit price separately is an audit safeguard **[R]** · **P1**
- **Expected:** A booking stores user, event, `tickets`, `ticket_price_at_booking`, `total_price = unit × tickets`, `booked_at` (UTC), `status = confirmed`. The unit price is the committed event price at the moment the seats were reserved (returned by the same `UPDATE … RETURNING`).
- **Acceptance:** later price edits never change existing bookings; `19.99 × 3 = 59.97` exactly (decimal arithmetic, no floats).
- **Tests:** TC-BOOK-001…003, 012; TC-EVENT-031; TC-DB-005.

#### FR-BOOK-005 — My bookings
- **Source:** [A] AR-API-10 · **P1** · **User/Admin** · `GET /api/bookings/me`
- **Expected:** Returns only the caller's bookings (confirmed and cancelled), newest first (`booked_at DESC, id DESC`), paginated; each includes an event summary and `can_cancel` (status confirmed **and** event not started).
- **Tests:** TC-BOOK-015…019.

#### FR-BOOK-006 — Cancel booking
- **Source:** [A] AR-API-11, AR-BR-05 · **P1** · **User/Admin (owner)** · `POST /api/bookings/{id}/cancel`
- **Expected:** In one transaction: atomically change `confirmed → cancelled` (set `cancelled_at`) and add `tickets` back to `seats_available`. Returns **200** with the updated booking.
- **Acceptance:** seats restored exactly once; seats never exceed capacity.
- **Tests:** TC-CANCEL-001, 008, 010, 011.

#### FR-BOOK-007 — Cancellation guards
- **Source:** [A] AR-BR-05 · **P1**
- **Expected (precedence):** booking missing **or not owned by caller** → 404 `BOOKING_NOT_FOUND` (AMB-12) → already cancelled → 409 `BOOKING_ALREADY_CANCELLED` → `now >= event.starts_at` → 409 `CANCELLATION_WINDOW_CLOSED`. No state changes on any failure.
- **Tests:** TC-CANCEL-002…007, 009.

#### FR-BOOK-008 — Concurrency-safe inventory
- **Source:** [R] derived from [A] "cannot exceed available seats" · **P1**
- **Expected:** Under any interleaving of concurrent bookings, cancellations, add-seats and deletes, INV-1…INV-6 hold. Example: 10 seats left, simultaneous requests for 7 and 5 → exactly one succeeds.
- **Tests:** TC-CONC-001…009.

### 9.6 Frontend requirements

Format: ID · source · priority · behaviour · key states · tests.

| ID | Requirement | Src / Pri | Tests |
|---|---|---|---|
| FR-UI-001 | **Registration form** (name, email, password): inline validation mirroring the backend, submit disabled while pending, 409 shown on the email field, success redirects to login with a success banner. | [A] P1 | TC-FE-001…004 |
| FR-UI-002 | **Login form**: generic error on 401; on success stores session and navigates to the originally requested page or `/`. | [A] P1 | TC-FE-005, 006 |
| FR-UI-003 | **Session handling**: route guards (`/`, `/bookings` need login; `/admin/*` needs admin), logout, automatic sign-out and message on any 401. | [A][R] P1 | TC-FE-007…011 |
| FR-UI-004 | **Dashboard of upcoming events**: cards with name, venue, category badge, local date/time, price, seats left; loading, empty, error+retry states; pagination. | [A] P1 | TC-FE-012…015, 019 |
| FR-UI-005 | **Search and filter bar**: name, venue, category, date range, price range; client-side range checks; reset; empty-results message. | [A] P1 | TC-FE-016…018 |
| FR-UI-006 | **Booking flow**: Book button opens a dialog with quantity chooser (1…seats left), live total, confirm; success confirmation; seats refresh. | [A] P1 | TC-FE-023…028 |
| FR-UI-007 | **Book button states**: enabled when upcoming and seats > 0; disabled "Sold out" when seats = 0; disabled "Started" when `starts_at <= now` (Started wins if both). | [A] P1 | TC-FE-020…022 |
| FR-UI-008 | **My Bookings page**: event, tickets, unit price, total, booked-at, status badge; loading/empty/error states; pagination. | [A] P1 | TC-FE-029, 033 |
| FR-UI-009 | **Cancel**: shown only when `can_cancel`; confirmation dialog; row updates to cancelled; error messages for 409. | [A] P1 | TC-FE-030…032 |
| FR-UI-010 | **Admin events page**: table (cards on mobile) of upcoming events with Edit, Add seats, Delete actions; "New event" button. | [A] P1 | TC-FE-034 |
| FR-UI-011 | **Create/update event form** (shared component): all fields, code preview normalisation, local→UTC conversion, field-level backend errors (e.g. duplicate code). Edit form never sends inventory fields. | [A] P1 | TC-FE-035…037, 042 |
| FR-UI-012 | **Delete** with confirmation; `EVENT_HAS_BOOKINGS` explained in plain language. | [A] P1 | TC-FE-038 |
| FR-UI-013 | **Add seats** dialog (positive integer) with success feedback and refreshed counts. | [A] P1 | TC-FE-039 |
| FR-UI-014 | **State coverage**: every data view has loading, empty, error and success feedback; destructive actions confirm. | [A][R] P1 | across TC-FE |
| FR-UI-015 | **Responsive, accessible, polished** (see §14.7–14.8). | [A] P1 | TC-FE-040 + manual checklist |
| FR-UI-016 | **Navigation shell**: top bar with brand, Events, My Bookings, admin link (admin only), user name, Logout; 404 page. | [R] P1 | TC-FE-010 |

Frontend validation never replaces backend validation (§14.6).

---

## 10. Business Rules and Invariants

Rules marked **[A]** come straight from the assessment; **[S]/[R]** are interpretations or safeguards added here.

### 10.1 Event rules

| ID | Rule | Src | Enforced by | Tests |
|---|---|---|---|---|
| BR-EVT-01 | Event codes are unique, on create and update, with a clear error on duplicates | [A] | DB `UNIQUE` + service maps violation to 409 | TC-EVENT-003/004/027, TC-DB-004 |
| BR-EVT-02 | Codes are normalised (trim, upper-case) and match a fixed pattern, so `abc-1` and `ABC-1` are the same code | [S] | Pydantic validator + DB `CHECK` | TC-EVENT-002/004/005 |
| BR-EVT-03 | All listed event attributes are required | [A] | Pydantic | TC-EVENT-006 |
| BR-EVT-04 | Category is from a controlled list | [S] | Pydantic `Literal` + DB `CHECK` | TC-EVENT-007 |
| BR-EVT-05 | Price is a non-negative decimal with ≤ 2 places; capacity is an integer in range | [S] | Pydantic + DB `CHECK` | TC-EVENT-008/009 |
| BR-EVT-06 | `starts_at` must be timezone-aware and in the future when created or updated | [S] | Pydantic + service | TC-EVENT-010 |
| BR-EVT-07 | A started event cannot be edited or have seats added | [S] | Service | TC-EVENT-030, TC-ADMIN-003 |
| BR-EVT-08 | An event with any booking (any status) cannot be deleted | [S] | FK `RESTRICT` | TC-EVENT-034/035, TC-DB-007 |
| BR-EVT-09 | Inventory changes only through create, add-seats, book, cancel (never via PUT) | [R] | Schema forbids extra fields | TC-EVENT-029 |
| BR-EVT-10 | "Upcoming" means `starts_at > now` | [A]/[S] | Query | TC-EVENT-012/013 |

### 10.2 Booking rules

| ID | Rule | Src | Enforced by | Tests |
|---|---|---|---|---|
| BR-BOOK-01 | Ticket count is an integer ≥ 1 | [A] | Pydantic strict int + DB `CHECK` | TC-BOOK-004 |
| BR-BOOK-02 | Ticket count cannot exceed seats available | [A] | Conditional `UPDATE` | TC-BOOK-005/006 |
| BR-BOOK-03 | A rejected request never changes inventory or creates a row | [A] | Single transaction, rollback | TC-BOOK-004/005/008/013 |
| BR-BOOK-04 | Started or past events cannot be booked | [A] | `starts_at > now` in the `UPDATE` | TC-BOOK-008/009 |
| BR-BOOK-05 | Booking stores user, event, tickets, unit price, total, timestamp, status | [A] | Schema, `NOT NULL` | TC-BOOK-001 |
| BR-BOOK-06 | Total uses the price at booking time (`total = unit × tickets`); the unit price is also stored for audit | [A] (total) / [R] (unit column) | Same statement `RETURNING` + DB `CHECK` | TC-BOOK-002/003, TC-DB-005 |
| BR-BOOK-07 | Status ∈ {`confirmed`, `cancelled`}; transition is one-way | [A]/[S] | DB `CHECK` + guarded `UPDATE` | TC-DB-006 |
| BR-BOOK-08 | Seat reservation and booking insert are one atomic unit | [R] | One transaction | TC-BOOK-013 |

### 10.3 Cancellation rules

| ID | Rule | Src | Enforced by | Tests |
|---|---|---|---|---|
| BR-CAN-01 | Only the booking's owner can cancel | [A] | `user_id` in the claiming `UPDATE` | TC-CANCEL-002/007 |
| BR-CAN-02 | Cancellation only while `now < starts_at` | [A] | Condition in the claiming `UPDATE` | TC-CANCEL-005/006 |
| BR-CAN-03 | Cancelling sets status `cancelled` (+ `cancelled_at`) | [A] | Claiming `UPDATE` | TC-CANCEL-001 |
| BR-CAN-04 | Cancelling returns the booking's tickets to the event | [A] | Second `UPDATE` in same transaction | TC-CANCEL-001/008 |
| BR-CAN-05 | A booking cannot be cancelled twice | [A] | `status='confirmed'` condition | TC-CANCEL-004, TC-CONC-005 |
| BR-CAN-06 | Status change and seat restoration are atomic | [R] | One transaction | TC-CANCEL-009 |
| BR-CAN-07 | Non-owner receives 404, not 403, to avoid confirming existence | [S] | Same `UPDATE` finds no row | TC-CANCEL-002 |

### 10.4 Invariants (must hold after every committed transaction)

| ID | Invariant | Enforced by |
|---|---|---|
| INV-1 | `0 ≤ seats_available ≤ capacity` | DB `CHECK`s + atomic updates |
| INV-2 | **`capacity = seats_available + Σ(tickets of confirmed bookings)`** for every event | Algorithm design (§12.5); asserted in every concurrency test |
| INV-3 | `total_price = ticket_price_at_booking × tickets`; `tickets ≥ 1` | DB `CHECK` |
| INV-4 | Bookings are never deleted or edited except `confirmed → cancelled`; history is append-only | No delete/edit code path; FK `RESTRICT` |
| INV-5 | `cancelled_at IS NOT NULL ⇔ status = 'cancelled'` | DB `CHECK` |
| INV-6 | `event_code` unique across all events; `email` unique across all users | DB `UNIQUE` |

INV-2 proof sketch: create sets both sides to `capacity`; book moves *n* from `seats_available` to confirmed bookings; cancel moves *n* back; add-seats adds *n* to both `capacity` and `seats_available`. Every state change is a transfer or a matched increment, and each is a single atomic transaction.

---

## 11. Non-Functional Requirements

Numerical targets are **[R]** recommendations, measured locally, not production SLAs.

| ID | Category | Requirement | Measure | Src |
|---|---|---|---|---|
| NFR-MNT-01 | Maintainability | Layering router → service → repository; no SQL or business logic in routers; no HTTP types in services | Code review checklist; import-direction check by review | [A][J] |
| NFR-MNT-02 | Maintainability | Ruff and ESLint/Prettier clean; type hints on all backend functions; TypeScript `strict` | CI fails on violations | [R] |
| NFR-MNT-03 | Maintainability | Functions small and intention-revealing; comments explain *why*, public functions have docstrings | Review | [A][J] |
| NFR-REL-01 | Reliability | Every write use case runs in one transaction; failures roll back completely | TC-BOOK-013, TC-CANCEL-009 | [R] |
| NFR-REL-02 | Reliability | Unhandled errors return the standard 500 envelope and are logged with stack trace | TC-SEC-002 | [R] |
| NFR-INT-01 | Data integrity | INV-1…INV-6 hold under concurrency | TC-CONC-001…009 | [A][R] |
| NFR-INT-02 | Data integrity | Schema, not just code, rejects invalid states | TC-DB-001…008 | [R] |
| NFR-SEC-01 | Security | See §17 (hashing, JWT, authz, validation, CORS, secrets, safe errors) | TC-SEC-*, TC-AUTH-* | [A][R] |
| NFR-PERF-01 | Performance | `GET /api/events` and `/search` p95 < 300 ms on a developer laptop with 1,000 seeded events | Local timing script (informational) | [R] |
| NFR-PERF-02 | Performance | 40 concurrent booking requests for one event complete with no 5xx and correct totals | TC-CONC-003/008 | [R] |
| NFR-PERF-03 | Performance | Full backend test suite < 2 minutes locally; frontend < 1 minute | CI timing | [R] |
| NFR-USE-01 | Usability | Every action gives visible feedback; errors are specific and actionable | TC-FE-* | [A] |
| NFR-ACC-01 | Accessibility | Targets WCAG 2.1 AA for the implemented screens: labels, keyboard operation, focus management in dialogs, contrast ≥ 4.5:1, `aria-live` feedback | Manual checklist (§14.8) + RTL role queries; Lighthouse accessibility ≥ 90 (informational) | [A][R] |
| NFR-RESP-01 | Responsive | Fully usable from 360 px width up with no horizontal scrolling | Manual device-width check, screenshots | [A] |
| NFR-PORT-01 | Portability | Runs on Windows, macOS, Linux with documented commands; DB via Docker Compose or local install | README walk-through | [R] |
| NFR-OBS-01 | Observability | Structured logs with per-request `X-Request-ID`; business events (booked, cancelled) logged at INFO with IDs only; no secrets/PII/tokens in logs | TC-SEC-007 | [R] |
| NFR-OBS-02 | Observability | `GET /api/health` reports DB connectivity | TC-SEC-008 | [R] |
| NFR-REPRO-01 | Reproducibility | Clean clone + README steps → running app and green tests; migrations create the full schema from empty | CI job from scratch | [A][R] |
| NFR-TEST-01 | Testability | Time and randomness injectable; tests need no network | Fixtures | [R] |

---

## 12. System Architecture

### 12.1 Style and principles
A **modular monolith**: one deployable FastAPI process, feature modules (`auth`, `users`, `events`, `bookings`) with explicit layers, one PostgreSQL database, one React SPA. No inter-service communication. Principles: simplest thing that preserves integrity; the database enforces what it can; business rules live in services and small pure functions; HTTP concerns stay in routers.

### 12.2 High-level architecture

```mermaid
flowchart LR
    Browser["Browser: React SPA<br/>(Vite build, Tailwind)"]
    subgraph Backend["FastAPI modular monolith"]
        direction TB
        MW["Middleware<br/>request-id, CORS, error handlers"]
        Routers["Routers<br/>auth, events, bookings, health"]
        Deps["Dependencies<br/>current user, require admin,<br/>session, clock"]
        Services["Services<br/>business rules and transactions"]
        Rules["Pure rules<br/>code normalisation,<br/>pricing, time checks"]
        Repos["Repositories<br/>SQLAlchemy statements"]
        MW --> Routers
        Routers --> Deps
        Routers --> Services
        Services --> Rules
        Services --> Repos
    end
    DB[("PostgreSQL<br/>users, events, bookings")]
    Alembic["Alembic migrations"]
    Browser -- "HTTPS, JSON,<br/>Bearer JWT" --> MW
    Repos -- "SQLAlchemy sync<br/>psycopg 3" --> DB
    Alembic --> DB
```

### 12.3 Request lifecycle
1. Middleware assigns/echoes `X-Request-ID`, applies CORS.
2. Router resolves dependencies: DB session, clock, current user (JWT → DB lookup), role guard.
3. Pydantic validates path/query/body (only after auth dependencies succeed — verified by TC-AUTH-015/016).
4. Router calls **one service method** = **one use case** = **one DB transaction**.
5. Service applies rules, uses repositories, commits; domain errors propagate as `DomainError` subclasses.
6. Exception handlers convert errors to the standard envelope (§18); the session dependency rolls back on any exception and always closes.

### 12.4 Time handling
- Store `TIMESTAMPTZ` (UTC). The API accepts only timezone-aware datetimes and emits ISO-8601 UTC (`…Z`).
- "Now" is obtained from a `Clock` dependency (`SystemClock` in production, `FixedClock`/`MutableClock` in tests). The same `now` value is used for the whole use case and passed into SQL conditions, so all comparisons are consistent and testable.
- The browser renders times in the viewer's local timezone and converts admin form input (local) to UTC before sending.
- Single-instance assumption: application clock vs. database clock skew is not a concern. If scaled out, switch to `now()` in SQL (noted in RSK-12).

### 12.5 Concurrency and data integrity design (critical)

#### 12.5.1 Strategy summary
- Isolation level: PostgreSQL default **READ COMMITTED**.
- Every inventory decision is made **inside a single SQL statement** (`UPDATE … WHERE <condition>`), so read-modify-write is atomic. No "SELECT, check in Python, then UPDATE" for seats.
- Under READ COMMITTED, a concurrent `UPDATE` on the same row **blocks** until the first transaction commits or rolls back, then **re-evaluates its `WHERE`** against the newly committed row. That is exactly what makes the second of two competing bookings fail instead of overselling.
- `CHECK` constraints are a backstop: even a buggy code path cannot commit negative seats or seats above capacity.

#### 12.5.2 Booking algorithm (one transaction)
```text
now = clock.now()
BEGIN
  row = UPDATE events
        SET    seats_available = seats_available - :n, updated_at = :now
        WHERE  id = :event_id
          AND  starts_at > :now
          AND  seats_available >= :n
        RETURNING ticket_price            -- committed price, read under the row lock
  if no row:                              -- nothing was changed
      ROLLBACK
      diagnose (read-only): event missing → 404 / started → 409 / else → 409 INSUFFICIENT_SEATS
  INSERT INTO bookings (user_id, event_id, tickets,
         ticket_price_at_booking = row.ticket_price,
         total_price = row.ticket_price * :n, status='confirmed', booked_at=:now)
COMMIT
```
Illustrative SQLAlchemy shape (final code is written test-first):
```python
stmt = (
    update(Event)
    .where(Event.id == event_id, Event.starts_at > now, Event.seats_available >= tickets)
    .values(seats_available=Event.seats_available - tickets, updated_at=now)
    .returning(Event.ticket_price)
)
row = session.execute(stmt).one_or_none()
```
Implementation cautions: do **not** load the `Event` ORM object before reserving and then trust its attributes (identity-map staleness); use Core-style statements and expire/refresh afterwards if an ORM object is needed.

#### 12.5.3 Worked example (10 seats left; users A and B request 7 and 5)

| Step | Transaction A (7) | Transaction B (5) | `seats_available` |
|---|---|---|---|
| 1 | `UPDATE … >= 7` → row locked, 10→3 | `UPDATE … >= 5` → **waits** on A's row lock | 10 (A uncommitted: 3) |
| 2 | `INSERT` booking, `COMMIT` | resumes, **re-checks** `3 >= 5` → false → 0 rows | 3 |
| 3 | 201 Created | `ROLLBACK`, 409 `INSUFFICIENT_SEATS` | 3 |

If B wins the race instead: 10→5, then A's `5 >= 7` fails, final value 5. In no interleaving do both succeed.

#### 12.5.4 Cancellation algorithm (one transaction)
```text
BEGIN
  claimed = UPDATE bookings b
            SET    status='cancelled', cancelled_at=:now
            FROM   events e
            WHERE  b.id=:booking_id AND b.user_id=:caller
              AND  b.status='confirmed'
              AND  b.event_id = e.id AND e.starts_at > :now
            RETURNING b.event_id, b.tickets
  if no row: ROLLBACK, diagnose (read-only):
        missing or not owner → 404 BOOKING_NOT_FOUND
        status cancelled      → 409 BOOKING_ALREADY_CANCELLED
        else                  → 409 CANCELLATION_WINDOW_CLOSED
  UPDATE events SET seats_available = seats_available + :tickets WHERE id = :event_id
COMMIT
```
The first statement is an atomic **claim**: of two concurrent cancels for the same booking, the second blocks, then sees `status='cancelled'`, matches no row, and gets 409. Seats are restored exactly once. If the second statement ever violated `seats_available <= capacity`, the `CHECK` fails, the whole transaction rolls back (booking stays `confirmed`), and the service returns 500 and logs a critical invariant breach — which indicates a bug, not user error.

#### 12.5.5 Add-seats, update, delete
- **Add seats:** `UPDATE events SET capacity = capacity + :n, seats_available = seats_available + :n WHERE id=:id AND starts_at > :now AND capacity + :n <= 1000000 RETURNING …` — atomic, no lost updates.
- **Update:** only descriptive fields; starts_at in the future; guarded by `starts_at > now` (immutable once started). Uniqueness via the `UNIQUE` constraint.
- **Delete:** plain `DELETE`; FK `RESTRICT` blocks deletion if bookings exist. A concurrent booking and delete are serialised by PostgreSQL's row-lock conflict between the delete and the booking's foreign-key check: either the delete wins (the booking's reservation matches no row → 404) or the booking wins (delete → 409). Never an orphan (TC-CONC-009).

#### 12.5.6 Lock ordering and deadlocks
Every transaction acquires locks in the same order: **(booking row, if any) → event row**. Booking never locks an existing booking; cancel locks the booking first, then the event; add-seats and delete touch only the event row. Because no transaction takes an event lock then waits for a booking lock, a lock cycle cannot form. Statements are short; there is no user think-time inside a transaction. A deadlock, if it ever occurred, would surface as an error that rolls back cleanly and returns 500 (no partial state).

#### 12.5.7 Guarantees by failure mode

| Concern | Prevented by |
|---|---|
| Overselling | Conditional atomic `UPDATE` (+ row lock + re-check) |
| Negative seats | Same condition + `CHECK (seats_available >= 0)` |
| Seats above capacity | `CHECK (seats_available <= capacity)`; cancel only returns booked tickets; add-seats raises both |
| Duplicate cancellation | `status='confirmed'` claim condition |
| Partial booking write | Reserve + insert in one transaction; any exception → rollback |
| Partial cancellation write | Claim + restore in one transaction |
| Lost update on add-seats | Relative increments in SQL, not read-modify-write in Python |
| Stale price on booking | Price returned by the locking `UPDATE`, not read earlier |
| Duplicate event code / email | `UNIQUE` constraint, violation mapped to 409 |

#### 12.5.8 Alternatives considered

| Approach | Verdict |
|---|---|
| Read seats, check in Python, then write | **Unsafe** (classic race). Rejected |
| `SELECT … FOR UPDATE`, check, `UPDATE` | Safe, easy to explain, two statements, lock held longer. Acceptable fallback |
| **Conditional `UPDATE … RETURNING`** | **Chosen**: one statement, shortest lock, rule lives in one place |
| `SERIALIZABLE` + retry loop | Safe but needs retry handling; unnecessary complexity |
| Optimistic `version` column + retry | Extra column and retry logic; contention-prone for hot events |
| In-process lock / advisory locks | Breaks with multiple workers / extra moving parts |

#### 12.5.9 Residual limitations
No idempotency key: a user may legitimately create two bookings (UI prevents accidental double-submit). Diagnosed error messages after a failed reservation are based on a follow-up read and may describe a state that changed a moment later; the **outcome** (no change) is always correct.

### 12.6 Booking sequence

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant SPA as React SPA
    participant API as Router and auth dependency
    participant SVC as BookingService
    participant DB as PostgreSQL

    U->>SPA: choose ticket count and confirm
    SPA->>API: POST /api/events/{id}/book  {tickets}
    API->>API: verify JWT and load user (401 if invalid)
    API->>API: validate body (422 if invalid)
    API->>SVC: book(user_id, event_id, tickets)
    SVC->>DB: BEGIN
    SVC->>DB: UPDATE events SET seats_available = seats_available - n WHERE id AND starts_at > now AND seats_available >= n RETURNING ticket_price
    alt one row updated
        SVC->>DB: INSERT booking (price snapshot, total, status confirmed)
        SVC->>DB: COMMIT
        SVC-->>API: booking
        API-->>SPA: 201 Created
        SPA-->>U: confirmation and refreshed seats
    else zero rows updated
        SVC->>DB: ROLLBACK (nothing changed)
        SVC->>DB: SELECT event state (read only, to choose the error)
        SVC-->>API: EVENT_NOT_FOUND or EVENT_ALREADY_STARTED or INSUFFICIENT_SEATS
        API-->>SPA: 404 or 409 error envelope
        SPA-->>U: specific message and refreshed seats
    end
```

### 12.7 Cancellation sequence

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant SPA as React SPA
    participant API as Router and auth dependency
    participant SVC as BookingService
    participant DB as PostgreSQL

    U->>SPA: click Cancel and confirm
    SPA->>API: POST /api/bookings/{id}/cancel
    API->>API: verify JWT and load user (401 if invalid)
    API->>SVC: cancel(user_id, booking_id)
    SVC->>DB: BEGIN
    SVC->>DB: UPDATE bookings SET status cancelled WHERE id AND user_id AND status confirmed AND event not started RETURNING event_id, tickets
    alt one row claimed
        SVC->>DB: UPDATE events SET seats_available = seats_available + tickets WHERE id
        SVC->>DB: COMMIT
        SVC-->>API: updated booking
        API-->>SPA: 200 OK
        SPA-->>U: booking shown as cancelled
    else no row claimed
        SVC->>DB: ROLLBACK
        SVC->>DB: SELECT booking and event (read only, to choose the error)
        SVC-->>API: BOOKING_NOT_FOUND or BOOKING_ALREADY_CANCELLED or CANCELLATION_WINDOW_CLOSED
        API-->>SPA: 404 or 409 error envelope
        SPA-->>U: specific message
    end
```

### 12.8 Authentication and authorization flow

Login and token issuance:
```mermaid
sequenceDiagram
    autonumber
    participant SPA as React SPA
    participant API as Auth router
    participant SVC as AuthService
    participant DB as PostgreSQL

    SPA->>API: POST /api/auth/login {email, password}
    API->>SVC: login(email, password)
    SVC->>DB: SELECT user WHERE email = lower(email)
    alt user found and Argon2 verify succeeds
        SVC-->>API: user
        API-->>SPA: 200 {access_token, expires_in, user}
        SPA->>SPA: keep token and user in sessionStorage
    else unknown email or wrong password
        SVC->>SVC: verify against a dummy hash (equalise timing)
        API-->>SPA: 401 INVALID_CREDENTIALS
    end
```

Per-request checks:
```mermaid
flowchart TD
    A["Incoming request"] --> B{"Bearer token present?"}
    B -- no --> E1["401 UNAUTHENTICATED"]
    B -- yes --> C{"Signature, algorithm and exp valid?"}
    C -- no --> E1
    C -- yes --> D["Load user by sub from database"]
    D --> F{"User exists?"}
    F -- no --> E1
    F -- yes --> G{"Admin-only endpoint?"}
    G -- yes --> H{"user.role is admin (from DB)?"}
    H -- no --> E2["403 FORBIDDEN"]
    H -- yes --> I["Validate path, query, body"]
    G -- no --> I
    I --> J{"Valid?"}
    J -- no --> E3["422 VALIDATION_ERROR"]
    J -- yes --> K["Service: ownership and business rules"]
    K --> L{"Allowed?"}
    L -- no --> E4["404 or 409 with specific code"]
    L -- yes --> M["2xx response"]
```

---

## 13. Backend Design

### 13.1 Repository layout (monorepo) **[R]**

```text
event-ticket-booking/
├─ backend/
│  ├─ app/
│  │  ├─ main.py                 # create_app(): middleware, routers, exception handlers
│  │  ├─ core/
│  │  │  ├─ config.py            # Settings (pydantic-settings), validated at startup
│  │  │  ├─ database.py          # engine, sessionmaker, get_session, naming convention
│  │  │  ├─ security.py          # hash/verify password, create/decode JWT
│  │  │  ├─ clock.py             # Clock protocol, SystemClock, get_clock
│  │  │  ├─ errors.py            # DomainError hierarchy + exception handlers
│  │  │  └─ logging.py           # log config, request-id middleware
│  │  ├─ auth/                   # router, schemas, service, dependencies (current_user, require_admin)
│  │  ├─ users/                  # models, repository
│  │  ├─ events/                 # router, schemas, service, repository, models, rules
│  │  ├─ bookings/               # router, schemas, service, repository, models, rules
│  │  └─ health/                 # router
│  ├─ migrations/                # Alembic env.py + versions/
│  ├─ scripts/                   # create_admin.py, seed_demo.py
│  ├─ tests/
│  │  ├─ conftest.py             # test DB, app/client, clock, auth helpers
│  │  ├─ factories.py            # plain helper functions (make_user, make_event, make_booking)
│  │  ├─ unit/                   # pure logic, no DB
│  │  ├─ db/                     # constraint and migration tests
│  │  ├─ integration/            # API tests against real PostgreSQL
│  │  └─ concurrency/            # threaded / async concurrency tests
│  ├─ alembic.ini  pyproject.toml  requirements.txt  requirements-dev.txt  .env.example
├─ frontend/                     # see §14.3
├─ docs/                         # SRS.md, TEST_REPORT.md, screenshots/
├─ prompts/                      # unedited AI conversation exports (§21)
├─ docker/postgres/init-test-db.sql
├─ docker-compose.yml
├─ .github/workflows/ci.yml
├─ .gitignore  .editorconfig  README.md
```

### 13.2 Layers and responsibilities

| Layer | Responsibility | Must not |
|---|---|---|
| **Router** (`router.py`) | Declare path, method, status code, auth dependencies; parse/validate via schemas; call one service method; return a schema | Contain business rules or SQL; catch domain errors |
| **Schemas** (`schemas.py`) | Pydantic request/response models, validation rules, `extra='forbid'` on requests | Import services or models |
| **Service** (`service.py`) | One method per use case; owns the transaction boundary (`commit`); applies business rules; raises `DomainError`s | Know about HTTP, `Request`, status codes |
| **Rules** (`rules.py`) | Small **pure** functions (normalise event code, compute total, `is_bookable(event, now)`) — unit-tested without a DB | Perform I/O |
| **Repository** (`repository.py`) | SQLAlchemy statements: conditional updates, searches, inserts; translate DB constraint violations into domain errors | Commit, or contain business decisions |
| **Models** (`models.py`) | SQLAlchemy declarative tables mirroring §15 incl. constraints | Contain behaviour |
| **core/** | Cross-cutting: config, DB session, security primitives, clock, errors, logging | Depend on feature modules |

Dependency direction: `router → service → (rules, repository) → models`; `core` is imported by all, imports none. Repositories are plain modules of functions taking a `Session` — SQLAlchemy's `Session` already is the unit of work, so no abstract repository interfaces (avoids needless abstraction).

### 13.3 SOLID, applied pragmatically

| Principle | Where it shows up |
|---|---|
| Single responsibility | Router/schema/service/repository/rules split; one use case per service method |
| Open/closed | New business errors = new `DomainError` subclass; one handler maps all, no edits to handler |
| Liskov | `Clock` implementations (`SystemClock`, `FixedClock`) are interchangeable |
| Interface segregation | Narrow FastAPI dependencies: `get_session`, `get_clock`, `current_user`, `require_admin` |
| Dependency inversion | Services receive session and clock as parameters; tests override them with `app.dependency_overrides` |

No factories, registries, event buses or generic base repositories — none has a present need.

### 13.4 Configuration

| Variable | Purpose | Default (dev) |
|---|---|---|
| `ENVIRONMENT` | `dev` / `test` / `prod` | `dev` |
| `DATABASE_URL` | SQLAlchemy URL for the app | local Compose DB |
| `TEST_DATABASE_URL` | Test DB (name must end `_test`; tests refuse otherwise) | local Compose test DB |
| `JWT_SECRET` | HS256 key; **required**, ≥ 32 chars, no default outside `dev`/`test` | none |
| `JWT_ALGORITHM` | Fixed `HS256` (not client-selectable) | `HS256` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Token lifetime **[R]** | `60` |
| `CORS_ALLOWED_ORIGINS` | Comma-separated origins | `http://localhost:5173` |
| `DB_POOL_SIZE` / `DB_MAX_OVERFLOW` | Pool sizing (raised for concurrency tests) | `10` / `20` |
| `LOG_LEVEL` | Logging level | `INFO` |

`.env` is git-ignored; `.env.example` (no real secrets) is committed. Startup fails fast on invalid configuration.

### 13.5 Error handling design
`DomainError(code, message, http_status)` subclasses live in `core/errors.py` (§18). Services raise them; **one** set of handlers in `main.py` converts `DomainError`, `RequestValidationError`, authentication failures and unexpected exceptions into the single error envelope. Repositories translate `IntegrityError` by **constraint name** (`uq_events_event_code` → `EventCodeExists`, `uq_users_email` → `EmailAlreadyRegistered`, FK on bookings → `EventHasBookings`) and never leak driver messages.

### 13.6 Transactions and sessions
- `get_session` yields one `Session` per request, always closes it, and rolls back on exception.
- Each service use-case method ends with a single `session.commit()`. Read-only use cases do not commit.
- No nested/long-lived transactions; no I/O (HTTP calls, sleeps) between statements.

### 13.7 Logging
Standard `logging`, one line per request (method, path, status, duration, request id) and per business event (`booking_created booking_id=… event_id=… user_id=… tickets=…`). Never log passwords, hashes, tokens, or request bodies.

---

## 14. Frontend Design

### 14.1 Principles
SPA with React + TypeScript + Tailwind. Server state lives in small hooks (fetch, loading/error/data, refetch). The only global state is the auth session (React Context). No state library. Components are presentational where possible; pages compose feature components. The frontend never decides what is *allowed*; it only prevents obviously invalid input and reflects server decisions.

### 14.2 Routes and navigation

| Route | Access | Screen |
|---|---|---|
| `/login` | Public (redirect to `/` if signed in) | Login |
| `/register` | Public | Registration |
| `/` | Authenticated | Dashboard: filters + upcoming events + Book |
| `/bookings` | Authenticated | My Bookings |
| `/admin/events` | Admin | Admin event management (create/edit/add-seats/delete in dialogs) |
| `*` | Any | Not Found |

There is no separate "event details" page: the assessment has no `GET /events/{id}` endpoint (AMB-16). Event details are shown on the card and in the booking dialog using data from the list/search response; admin edit prefills from the table row.

### 14.3 Structure

```text
frontend/src/
├─ main.tsx  App.tsx  routes.tsx
├─ api/            client.ts (fetch wrapper), types.ts, auth.ts, events.ts, bookings.ts
├─ auth/           AuthContext.tsx, ProtectedRoute.tsx, AdminRoute.tsx, sessionStorage.ts
├─ components/ui/  Button, Modal, ConfirmDialog, Alert, Toast, Spinner, Skeleton,
│                  EmptyState, ErrorState, FormField, Pagination, Badge
├─ features/
│  ├─ events/      EventCard, EventGrid, EventFilters, BookingDialog, QuantityStepper, useEvents
│  ├─ bookings/    BookingList, BookingItem, CancelDialog, useMyBookings
│  └─ admin/       AdminEventTable, EventFormDialog, AddSeatsDialog, DeleteEventDialog
├─ pages/          LoginPage, RegisterPage, DashboardPage, MyBookingsPage, AdminEventsPage, NotFoundPage
├─ lib/            datetime.ts (local↔UTC, formatting), money.ts, validation.ts
└─ test/           setup.ts, render helpers
```

`api/client.ts`: base URL from `VITE_API_BASE_URL`; adds `Authorization`; parses the error envelope into an `ApiError {status, code, message, details}`; on 401 invokes a registered "session expired" callback; maps network failures to an `ApiError` with code `NETWORK_ERROR`.

### 14.4 Role-based UI behaviour
- Session = `{token, user}` from the login response, kept in `sessionStorage` (see §17.1 SEC-13 and §17.3).
- Navigation shows **Manage events** only if `user.role === 'admin'`; `AdminRoute` redirects non-admins.
- This is **usability only**. If a non-admin somehow calls an admin API, the backend returns 403 and the UI shows "You don't have permission."

### 14.5 Screens and states

| Screen | Content | Loading | Empty | Error | Success feedback |
|---|---|---|---|---|---|
| Login | email, password | button spinner | n/a | inline generic message | redirect |
| Register | name, email, password | button spinner | n/a | field errors, banner for others | redirect to login with banner |
| Dashboard | filter bar, grid of event cards, pagination | card skeletons | "No upcoming events" / "No events match your filters" + Reset | error panel + Retry | n/a |
| Booking dialog | event summary, quantity, unit price, live total, Confirm | button spinner | n/a | message inside dialog; dialog stays open | success panel with booking summary + toast; list refetch |
| My Bookings | list: event, tickets, unit, total, booked-at, status badge, Cancel | skeleton rows | "No bookings yet" + link to events | error panel + Retry | toast on cancel |
| Admin events | table/cards + New event | skeleton rows | "No upcoming events. Create one." | error panel + Retry | toast on each action |
| Event form dialog | all editable fields | button spinner | n/a | field errors incl. duplicate code | toast, list refetch |

### 14.6 Form validation (mirrors the backend; never replaces it)

| Field | Client rule | On backend rejection |
|---|---|---|
| Email | non-empty, basic format | show 422/409 message on field |
| Password | 8–128 chars | show message on field |
| Name | 1–100 | field message |
| Event code | trimmed, preview upper-cased, pattern | 409 shown on code field |
| Starts at | required, in the future (local clock) | show message |
| Price | decimal ≥ 0, max 2 places | field message |
| Capacity / seats | integer ≥ 1 (and ≤ limits) | field message |
| Tickets | integer, 1 ≤ n ≤ seats left | `INSUFFICIENT_SEATS` shown in dialog; seats refetched |
| Filters | `min ≤ max`, `from ≤ to` | no request sent while invalid |

Backend `details[].field` values are mapped back onto form fields; unmapped errors appear in an `Alert`.

### 14.7 Booking button state (FR-UI-007)

| Condition (evaluated at render, re-evaluated on a 30 s timer) | Button |
|---|---|
| `starts_at <= now` | Disabled, label **Started** |
| not started and `seats_available == 0` | Disabled, label **Sold out** |
| otherwise | Enabled, label **Book** |

Disabled buttons use `disabled` plus visible text (not colour only). If the client clock is wrong or the page is stale, the backend's response is authoritative and the UI shows the returned error.

### 14.8 Responsive design and accessibility

- **Mobile-first Tailwind** layout: event grid 1 column (<640 px), 2 (≥640), 3 (≥1024); filters collapsible on small screens; bookings and admin tables become stacked cards on mobile; touch targets ≥ 44 px.
- **Visual language [R]:** clean, card-based, neutral slate palette with one accent colour, consistent spacing scale, category badges, clear price/seat typography, subtle focus rings. No decorative features beyond the assessment.
- **Accessibility checklist:** semantic landmarks (`header`, `nav`, `main`); every input has a programmatic `label`; errors linked with `aria-describedby` and announced via `aria-live`; dialogs use `role="dialog"`, `aria-modal`, labelled titles, focus trap, Esc to close and focus return; all actions keyboard-operable with visible focus; contrast ≥ 4.5:1; status never conveyed by colour alone; `prefers-reduced-motion` respected; page `<title>` per route.

### 14.9 Backend error code → user message

| Code | Message shown |
|---|---|
| `INSUFFICIENT_SEATS` | "Not enough seats left. Availability has been refreshed." |
| `EVENT_ALREADY_STARTED` | "This event has already started." |
| `EVENT_CODE_EXISTS` | "An event with this code already exists." |
| `EVENT_HAS_BOOKINGS` | "This event has bookings and can't be deleted." |
| `BOOKING_ALREADY_CANCELLED` | "This booking was already cancelled." |
| `CANCELLATION_WINDOW_CLOSED` | "This event has started, so the booking can no longer be cancelled." |
| `UNAUTHENTICATED` | "Your session has expired. Please sign in again." (+ redirect) |
| `FORBIDDEN` | "You don't have permission to do that." |
| `NETWORK_ERROR` / 5xx | "Something went wrong. Please try again." |

### 14.10 Dates and money
Display dates with `Intl.DateTimeFormat` in the viewer's locale/timezone, including the timezone abbreviation in the admin form. Prices are decimal **strings** from the API, formatted by one `money.ts` helper (single implicit currency; display currency via `VITE_CURRENCY`, default `INR` **[S]**, AMB-14). Price arithmetic on the client is limited to the *display* total in the booking dialog; the server's total is authoritative.

---

## 15. Database Design

PostgreSQL 16+, schema managed only by Alembic. SQLAlchemy `MetaData` uses a **naming convention** so every constraint/index has a deterministic name (`pk_`, `fk_`, `uq_`, `ck_`, `ix_`). Because Alembic autogenerate does not reliably detect `CHECK` changes, constraints are written and reviewed **by hand** in migrations, and `alembic check` runs in CI to detect model/schema drift.

### 15.1 Table `users`

| Column | Type | Null | Default | Constraints / notes |
|---|---|---|---|---|
| `id` | `BIGINT` identity | NO | generated | **PK** `pk_users` |
| `name` | `VARCHAR(100)` | NO | | `ck_users_name_not_blank` (`length(btrim(name)) > 0`) |
| `email` | `VARCHAR(254)` | NO | | **UNIQUE** `uq_users_email`; `ck_users_email_lowercase` (`email = lower(email)`) |
| `password_hash` | `VARCHAR(255)` | NO | | Argon2id encoded string |
| `role` | `VARCHAR(10)` | NO | `'user'` | `ck_users_role` (`role IN ('user','admin')`) |
| `created_at` | `TIMESTAMPTZ` | NO | `now()` | |

Indexes: PK and the unique index on `email` only.

### 15.2 Table `events`

| Column | Type | Null | Default | Constraints / notes |
|---|---|---|---|---|
| `id` | `BIGINT` identity | NO | generated | **PK** `pk_events` |
| `event_code` | `VARCHAR(30)` | NO | | **UNIQUE** `uq_events_event_code`; `ck_events_code_format` (`event_code ~ '^[A-Z0-9][A-Z0-9_-]{2,29}$'`) |
| `name` | `VARCHAR(150)` | NO | | `ck_events_name_not_blank` |
| `venue` | `VARCHAR(200)` | NO | | `ck_events_venue_not_blank` |
| `category` | `VARCHAR(20)` | NO | | `ck_events_category` (`IN ('concert','conference','sports','theatre','other')`) |
| `starts_at` | `TIMESTAMPTZ` | NO | | |
| `ticket_price` | `NUMERIC(10,2)` | NO | | `ck_events_price_range` (`>= 0 AND <= 1000000`) |
| `capacity` | `INTEGER` | NO | | `ck_events_capacity_range` (`BETWEEN 1 AND 1000000`) |
| `seats_available` | `INTEGER` | NO | | `ck_events_seats_nonneg` (`>= 0`); `ck_events_seats_le_capacity` (`<= capacity`) |
| `created_at` | `TIMESTAMPTZ` | NO | `now()` | |
| `updated_at` | `TIMESTAMPTZ` | NO | `now()` | set by the application on every update |

Indexes: `ix_events_starts_at (starts_at)` (list and search both filter/sort on it). No further indexes: data volume is small, and extra indexes (e.g. trigram search) are not justified by any requirement.

### 15.3 Table `bookings`

| Column | Type | Null | Default | Constraints / notes |
|---|---|---|---|---|
| `id` | `BIGINT` identity | NO | generated | **PK** `pk_bookings` |
| `user_id` | `BIGINT` | NO | | **FK** `fk_bookings_user_id_users` → `users(id)` `ON DELETE RESTRICT` |
| `event_id` | `BIGINT` | NO | | **FK** `fk_bookings_event_id_events` → `events(id)` `ON DELETE RESTRICT` |
| `tickets` | `INTEGER` | NO | | `ck_bookings_tickets_positive` (`>= 1`) |
| `ticket_price_at_booking` | `NUMERIC(10,2)` | NO | | `ck_bookings_unit_price_nonneg` (`>= 0`) |
| `total_price` | `NUMERIC(16,2)` | NO | | `ck_bookings_total_matches` (`total_price = ticket_price_at_booking * tickets`) |
| `status` | `VARCHAR(10)` | NO | `'confirmed'` | `ck_bookings_status` (`IN ('confirmed','cancelled')`) |
| `booked_at` | `TIMESTAMPTZ` | NO | `now()` | application supplies clock value |
| `cancelled_at` | `TIMESTAMPTZ` | YES | `NULL` | `ck_bookings_cancelled_at_consistent` (`(status = 'cancelled') = (cancelled_at IS NOT NULL)`) |

Indexes: `ix_bookings_user_id_booked_at (user_id, booked_at DESC)` (My Bookings); `ix_bookings_event_id (event_id)` (foreign-key delete check, per-event queries).

### 15.4 Behaviour decisions
- **Event deletion with bookings:** blocked by `ON DELETE RESTRICT` → API 409 `EVENT_HAS_BOOKINGS`. History is preserved; there is no cascade, soft delete or orphan.
- **Users are never deleted** (no endpoint); FK `RESTRICT` makes it impossible while bookings exist.
- **Money:** `NUMERIC`, Python `Decimal`, JSON strings; never `float`.
- **Why a `capacity` column:** the assessment lists only "seats available", but "available ≤ total" and INV-2 are impossible to enforce or test without a total (AMB-06).
- **Enums as `VARCHAR + CHECK`**, not PostgreSQL `ENUM`, so migrations that change allowed values are simple.
- **Identifiers** are integers; enumeration is harmless because every protected access is authorised (ownership checks return 404).
- **Initial migration** `0001` creates all three tables; later changes get new migrations. Migrations never seed users.

### 15.5 ER diagram

```mermaid
erDiagram
    USERS ||--o{ BOOKINGS : "makes"
    EVENTS ||--o{ BOOKINGS : "is booked through"

    USERS {
        bigint id PK
        varchar name
        varchar email UK
        varchar password_hash
        varchar role
        timestamptz created_at
    }
    EVENTS {
        bigint id PK
        varchar event_code UK
        varchar name
        varchar venue
        varchar category
        timestamptz starts_at
        numeric ticket_price
        int capacity
        int seats_available
        timestamptz created_at
        timestamptz updated_at
    }
    BOOKINGS {
        bigint id PK
        bigint user_id FK
        bigint event_id FK
        int tickets
        numeric ticket_price_at_booking
        numeric total_price
        varchar status
        timestamptz booked_at
        timestamptz cancelled_at
    }
```

---

## 16. API Specification

### 16.1 Global conventions
- **Base path** `/api`. JSON only; requests need `Content-Type: application/json`; responses are `application/json` (except `204`).
- **Auth header** on protected endpoints: `Authorization: Bearer <access_token>`.
- **Identifiers** in paths are positive integers; non-integers → 422.
- **Datetimes:** ISO-8601 UTC in responses (`2027-03-14T09:30:00Z`); requests must include an offset.
- **Money:** decimal strings with 2 places (`"1500.00"`).
- **Request bodies** reject unknown fields (422).
- **Response header** `X-Request-ID` on every response.
- **Pagination envelope** (list, search, my bookings): query `page` (≥1, default 1), `page_size` (1–100, default 20) →
  `{"items": [...], "page": 1, "page_size": 20, "total": 57}`. **[S]** AMB-07.
- **Standard error envelope** (all non-2xx):
```json
{
  "error": {
    "code": "INSUFFICIENT_SEATS",
    "message": "Only 3 seats are available; you requested 5.",
    "details": [],
    "request_id": "8f1c…"
  }
}
```
`details` is an array of `{ "field": "tickets", "message": "…" }` for validation errors, otherwise empty.

### 16.2 Shared objects

**User** `{ id, name, email, role, created_at }`

**Event**
```json
{
  "id": 12, "event_code": "TECH-CONF-2027", "name": "Tech Conf 2027",
  "venue": "Convention Centre, Ahmedabad", "category": "conference",
  "starts_at": "2027-03-14T09:30:00Z", "ticket_price": "1500.00",
  "capacity": 200, "seats_available": 143
}
```

**Booking**
```json
{
  "id": 41, "tickets": 3, "ticket_price_at_booking": "1500.00",
  "total_price": "4500.00", "status": "confirmed",
  "booked_at": "2026-12-12T08:15:00Z", "cancelled_at": null, "can_cancel": true,
  "event": { "id": 12, "event_code": "TECH-CONF-2027", "name": "Tech Conf 2027",
             "venue": "Convention Centre, Ahmedabad", "category": "conference",
             "starts_at": "2027-03-14T09:30:00Z" }
}
```
`can_cancel` = status `confirmed` **and** event not started (computed server-side at response time).

### 16.3 Endpoint index

| # | Method & path | Auth | Role | Success |
|---|---|---|---|---|
| 1 | `POST /api/auth/register` | none | — | 201 |
| 2 | `POST /api/auth/login` | none | — | 200 |
| 3 | `POST /api/events` | Bearer | admin | 201 |
| 4 | `GET /api/events` | Bearer | any | 200 |
| 5 | `GET /api/events/search` | Bearer | any | 200 |
| 6 | `PUT /api/events/{id}` | Bearer | admin | 200 |
| 7 | `DELETE /api/events/{id}` | Bearer | admin | 204 |
| 8 | `POST /api/events/{id}/book` | Bearer | any | 201 |
| 9 | `POST /api/events/{id}/add-seats` | Bearer | admin | 200 |
| 10 | `GET /api/bookings/me` | Bearer | any | 200 |
| 11 | `POST /api/bookings/{id}/cancel` | Bearer | any (owner) | 200 |
| — | `GET /api/health` *(operational, not an assessment endpoint)* **[R]** | none | — | 200 / 503 |

Route-order rule: `GET /api/events/search` is declared before any `/{id}` route (TC-EVENT-024).

### 16.4 Endpoint details

#### 1. `POST /api/auth/register`
- **Auth/role:** none. **Headers:** `Content-Type`.
- **Body:** `{ "name": str 1–100, "email": str, "password": str 8–128 }`
- **Validation:** valid email (trimmed, lower-cased); no extra fields (`role` rejected).
- **201:** User. **Errors:** 409 `EMAIL_ALREADY_REGISTERED`; 422 `VALIDATION_ERROR`.
- **Rules:** FR-AUTH-001; role always `user`.

#### 2. `POST /api/auth/login`
- **Body:** `{ "email": str, "password": str }`
- **200:** `{ "access_token": str, "token_type": "bearer", "expires_in": 3600, "user": User-minus-created_at }`
- **Errors:** 401 `INVALID_CREDENTIALS` (identical for unknown email / wrong password); 422.
- **Rules:** FR-AUTH-002.

#### 3. `POST /api/events`
- **Auth:** Bearer, **admin**.
- **Body:** `{ event_code, name, venue, category, starts_at, ticket_price, capacity }` — rules in FR-EVENT-007. Example:
```json
{ "event_code": "TECH-CONF-2027", "name": "Tech Conf 2027", "venue": "Convention Centre, Ahmedabad",
  "category": "conference", "starts_at": "2027-03-14T09:30:00+05:30", "ticket_price": "1500.00", "capacity": 200 }
```
- **201:** Event with `seats_available == capacity`.
- **Errors:** 401; 403 `FORBIDDEN`; 409 `EVENT_CODE_EXISTS`; 422.
- **Rules:** BR-EVT-01…06.

#### 4. `GET /api/events`
- **Auth:** Bearer, any role. **Query:** `page`, `page_size`.
- **200:** envelope of Event, upcoming only, `starts_at ASC, id ASC`.
- **Errors:** 401; 422 (bad pagination).
- **Rules:** BR-EVT-10.

#### 5. `GET /api/events/search`
- **Auth:** Bearer, any role.
- **Query (all optional, AND-combined):**

| Param | Type | Semantics |
|---|---|---|
| `name` | string ≤150 | case-insensitive substring; `%`/`_`/`\` escaped |
| `venue` | string ≤200 | case-insensitive substring |
| `category` | enum | exact match |
| `date_from` | datetime with offset | `starts_at >= date_from` |
| `date_to` | datetime with offset | `starts_at <= date_to` |
| `min_price` | decimal ≥0 | `ticket_price >= min_price` |
| `max_price` | decimal ≥0 | `ticket_price <= max_price` |
| `page`, `page_size` | int | as §16.1 |

- **200:** envelope of Event (upcoming only; same ordering as list). Empty result is a normal 200.
- **Errors:** 401; 422 (naive datetime, unknown category, `date_from > date_to`, `min_price > max_price`).
- **Rules:** FR-EVENT-004.

#### 6. `PUT /api/events/{id}`
- **Auth:** Bearer, **admin**. **Path:** `id`.
- **Body:** `{ event_code, name, venue, category, starts_at, ticket_price }` (all required; `capacity`/`seats_available` are **rejected**).
- **200:** Event.
- **Errors:** 401; 403; 404 `EVENT_NOT_FOUND`; 409 `EVENT_CODE_EXISTS`; 409 `EVENT_ALREADY_STARTED`; 422.
- **Rules:** BR-EVT-01…09.

#### 7. `DELETE /api/events/{id}`
- **Auth:** Bearer, **admin**.
- **204** no body. **Errors:** 401; 403; 404; 409 `EVENT_HAS_BOOKINGS`.
- **Rules:** BR-EVT-08, INV-4.

#### 8. `POST /api/events/{id}/book`
- **Auth:** Bearer, any role.
- **Body:** `{ "tickets": strict integer ≥ 1 }`
- **201:** Booking.
- **Errors:** 401; 404 `EVENT_NOT_FOUND`; 409 `EVENT_ALREADY_STARTED`; 409 `INSUFFICIENT_SEATS`; 422 (invalid `tickets`). Precedence as listed (404 → started → seats).
- **Rules:** BR-BOOK-01…08; algorithm §12.5.2.

#### 9. `POST /api/events/{id}/add-seats`
- **Auth:** Bearer, **admin**.
- **Body:** `{ "seats": strict integer 1…100000 }`
- **200:** Event (new `capacity` and `seats_available`).
- **Errors:** 401; 403; 404; 409 `EVENT_ALREADY_STARTED`; 409 `CAPACITY_LIMIT_EXCEEDED`; 422.
- **Rules:** FR-ADMIN-001.

#### 10. `GET /api/bookings/me`
- **Auth:** Bearer, any role. **Query:** `page`, `page_size`.
- **200:** envelope of Booking (caller's own; confirmed and cancelled; `booked_at DESC, id DESC`).
- **Errors:** 401; 422.
- **Rules:** FR-BOOK-005; ownership is by token, never by a client-supplied user id.

#### 11. `POST /api/bookings/{id}/cancel`
- **Auth:** Bearer, owner only. **Body:** none.
- **200:** Booking (`status: "cancelled"`, `cancelled_at` set, `can_cancel: false`).
- **Errors:** 401; 404 `BOOKING_NOT_FOUND` (missing **or not yours**); 409 `BOOKING_ALREADY_CANCELLED`; 409 `CANCELLATION_WINDOW_CLOSED`.
- **Rules:** BR-CAN-01…07; algorithm §12.5.4.

#### Health (operational) `GET /api/health`
`200 {"status":"ok"}` after `SELECT 1` succeeds; `503` `{"error": {"code": "SERVICE_UNAVAILABLE", …}}` otherwise. Contains no version/config detail.

### 16.5 HTTP status usage

| Status | Used for |
|---|---|
| 200 / 201 / 204 | success / created / success without body |
| 401 | missing, malformed, invalid, expired token; bad login credentials |
| 403 | authenticated but not permitted (role) |
| 404 | unknown route, event, or booking (including "not yours") |
| 405 | wrong method for an existing route |
| 409 | state conflict: duplicates, seats, started, has bookings, already cancelled |
| 422 | schema/field validation failure |
| 500 | unexpected error (generic body) |
| 503 | health check failure |

---

## 17. Security Architecture

### 17.1 Requirements

| ID | Area | Requirement | Src |
|---|---|---|---|
| SEC-01 | Password storage | Argon2id via `argon2-cffi`, per-password random salt (library-managed); library default parameters recorded in README; length 8–128; no composition rules | [R] |
| SEC-02 | JWT generation | HS256; claims `sub`, `iat`, `exp`; secret from env, ≥ 32 chars, never committed; algorithm pinned on decode (reject `none`/others) | [A][R] |
| SEC-03 | Token lifetime | 60 minutes; no refresh token; expiry → 401 → re-login | [R] |
| SEC-04 | Authorization | Role read from DB per request; admin guard on all admin routes; checked before body validation | [A] |
| SEC-05 | Ownership | Cancel and "my bookings" are scoped by the authenticated user id inside the SQL condition (no fetch-then-compare race); non-owner → 404 | [A] |
| SEC-06 | Input validation | Pydantic strict types, bounds, `extra='forbid'`; path ids typed `int` | [R] |
| SEC-07 | SQL injection | SQLAlchemy bound parameters only; no string-built SQL; `LIKE` metacharacters escaped | [R] |
| SEC-08 | Privilege escalation | Register ignores/rejects `role`; no endpoint changes roles; admin via script only | [A][R] |
| SEC-09 | Secrets | `.env` git-ignored; `.env.example` has placeholders; CI uses repository secrets; app fails to start with missing/short `JWT_SECRET` outside dev/test | [R] |
| SEC-10 | CORS | Explicit allow-list from env (no `*`); methods `GET, POST, PUT, DELETE, OPTIONS`; headers `Authorization, Content-Type`; no credentials/cookies | [R] |
| SEC-11 | Safe errors | Generic 500 body; no stack traces, SQL, driver messages, tokens or hashes in responses or logs | [A][R] |
| SEC-12 | Login anti-enumeration | Same 401 body for unknown email/wrong password; dummy hash verification to equalise timing | [R] |
| SEC-13 | Frontend token handling | Token and user kept in `sessionStorage`; cleared on logout and on any 401; never put in URLs, logs or `localStorage` | [R][S] |
| SEC-14 | XSS | React escapes output; never use `dangerouslySetInnerHTML`; no third-party scripts; recommend a restrictive CSP header if deployed | [R] |
| SEC-15 | CSRF | Not applicable: authentication uses an `Authorization` header, not ambient cookies | [R] |
| SEC-16 | Dependencies | Pinned versions; `pip-audit` and `npm audit` run manually before submission (optional in CI) | [R] |

### 17.2 Threats and controls

| Threat | Control |
|---|---|
| Forged/tampered token | Signature check, pinned algorithm, strong secret |
| Stale privileges after demotion | Role loaded from DB each request |
| Horizontal access (reading/cancelling others' bookings) | Ownership in the SQL condition; 404 |
| Vertical access (user calls admin API) | `require_admin` dependency, tested (TC-AUTH-014, TC-EVENT-011…) |
| Overselling by racing requests | §12.5 |
| Mass assignment (`role`, `seats_available`, `total_price`) | `extra='forbid'`; fields not in request schemas |
| Credential stuffing / brute force | Argon2 cost slows guessing; **no rate limiting implemented** (documented limitation RSK-09) |
| Information leakage via errors | Single error envelope, generic 500 |
| Secret leakage via Git | `.gitignore`, `.env.example`, review before first push |

### 17.3 Trade-offs of the chosen implementation
- **HS256 symmetric key:** simple and adequate for one service; any component holding the key can mint tokens. Asymmetric signing would matter only with multiple verifiers.
- **Role from DB per request:** one extra indexed primary-key lookup per request in exchange for immediate effect of role changes and deleted users.
- **No refresh tokens/revocation:** a stolen token is valid until expiry (≤ 60 min). Accepted for scope; short lifetime limits exposure.
- **`sessionStorage` token:** exposed to XSS like `localStorage` but cleared when the tab closes; an `HttpOnly` cookie would resist token theft by XSS but requires CSRF protection, CORS-with-credentials and more moving parts. Chosen for simplicity; mitigated by React escaping, no third-party scripts and short expiry. (Approval required: AMB-18.)
- **404 for non-owner:** hides existence of other users' bookings at the cost of a slightly less specific message.

---

## 18. Error Handling

### 18.1 Error taxonomy

| Code | HTTP | Raised when |
|---|---|---|
| `VALIDATION_ERROR` | 422 | any request validation failure (details per field) |
| `UNAUTHENTICATED` | 401 | missing/invalid/expired token, user gone |
| `INVALID_CREDENTIALS` | 401 | login failure |
| `FORBIDDEN` | 403 | role not permitted |
| `NOT_FOUND` | 404 | unknown route |
| `EVENT_NOT_FOUND` | 404 | event id does not exist |
| `BOOKING_NOT_FOUND` | 404 | booking missing or not owned |
| `METHOD_NOT_ALLOWED` | 405 | wrong HTTP method |
| `EMAIL_ALREADY_REGISTERED` | 409 | duplicate email |
| `EVENT_CODE_EXISTS` | 409 | duplicate event code (create/update) |
| `EVENT_ALREADY_STARTED` | 409 | book/update/add-seats on a started event |
| `INSUFFICIENT_SEATS` | 409 | requested tickets > seats available (including sold out) |
| `BOOKING_ALREADY_CANCELLED` | 409 | second cancellation |
| `CANCELLATION_WINDOW_CLOSED` | 409 | cancel at/after event start |
| `EVENT_HAS_BOOKINGS` | 409 | delete event with bookings |
| `CAPACITY_LIMIT_EXCEEDED` | 409 | add-seats beyond 1,000,000 |
| `SERVICE_UNAVAILABLE` | 503 | health check failed |
| `INTERNAL_ERROR` | 500 | anything unexpected |

### 18.2 Mechanics
1. Services raise `DomainError` subclasses carrying `code`, `message`, `http_status`.
2. Handlers in `main.py` convert: `DomainError`, `RequestValidationError` (flattened to `details[{field, message}]`), Starlette HTTP errors (404/405), authentication failures (adds `WWW-Authenticate`), and a catch-all `Exception` → `INTERNAL_ERROR`.
3. The catch-all logs the stack trace with the request id and returns only a generic message plus `request_id`.
4. Database errors are translated in repositories by constraint name; anything unmapped becomes `INTERNAL_ERROR`.
5. Every failure path rolls back the transaction before the response is produced.

---

## 19. TDD and Testing Strategy

### 19.1 TDD is the development method, not a final phase **[A][J]**
Every behaviour in §9 is built in vertical slices using this loop:

| Step | Action | Evidence |
|---|---|---|
| 1. **Red** | Write one failing test for the next smallest behaviour | Run it; confirm it fails **for the expected reason** (assertion/404/missing function — not a typo or import error). Record the observed failure in the commit body |
| 2. **Green** | Write the minimum code to pass | Run the new test: passes |
| 3. **Refactor** | Remove duplication, improve names, extract functions — no behaviour change | Run the relevant suite: still green |
| 4. **Regress** | Run the full backend (or frontend) suite and linters before merging | CI green |

Rules: no production code without a failing test first; no claiming red unless observed; when AI writes tests or code, the human runs the red step personally and reads the diff; bug fixes start with a test that reproduces the bug. Frontend follows the same loop (RTL test first), at slightly coarser granularity.

### 19.2 Test layers and responsibilities

| Layer | Tools | Scope | DB | Responsibility |
|---|---|---|---|---|
| Backend unit | pytest | Pure rules, schemas, security helpers, clock | none | Fast feedback on logic: code normalisation, bookability, price maths, JWT expiry, hash verify |
| Backend DB/schema | pytest + SQLAlchemy | Constraints, migrations | PostgreSQL | Prove the database rejects invalid states; migrations up/down/up; no drift |
| Backend integration (API) | pytest + HTTPX (`TestClient`) | Full request → service → DB | PostgreSQL | Contract, status codes, auth, validation, business rules, rollback |
| Backend concurrency | pytest + threads / `httpx.AsyncClient` | Races on inventory | PostgreSQL | Oversell, double cancel, lost update; INV-2 after every run |
| Frontend unit | Vitest | `lib/*`, API client | none | Date/money helpers, error mapping, header injection |
| Frontend component/page | Vitest + RTL + user-event | Pages and dialogs with mocked API module | none | Forms, states, role-based UI, booking/cancel flows |
| End-to-end (**P3**) | Playwright | Real browser + API + DB | PostgreSQL | One smoke flow: register → admin creates → user books → cancels |

### 19.3 Test infrastructure (backend)
- **Real PostgreSQL** `tickets_test` from Docker Compose (DEC-006); the suite refuses to run if the database name does not end in `_test`.
- Session-scoped fixture runs `alembic upgrade head` once (this also validates migrations); function-scoped fixture runs `TRUNCATE users, events, bookings RESTART IDENTITY CASCADE`. Truncate (not rolled-back transactions) is used so that concurrency tests, which need committed data across several connections, behave like production.
- `app.dependency_overrides` replaces `get_session` (test sessionmaker) and `get_clock` (`FixedClock`, default `2030-01-01T00:00:00Z`; tests advance it explicitly).
- `factories.py`: plain functions `make_user`, `make_admin`, `make_event`, `make_booking`, `auth_headers_for(user)`; they insert directly, so **past or started events can be created** even though the API forbids it (FR-EVENT-007).
- API tests use `fastapi.testclient.TestClient` (an `httpx.Client`). Async/concurrent API tests use `httpx.AsyncClient` with `ASGITransport` and the `anyio` pytest plugin that ships with Starlette.
- **Concurrency test mechanics:** the engine pool must be at least as large as the concurrency level (set `DB_POOL_SIZE=40`); FastAPI's sync endpoints run in a threadpool (default 40 workers), so stress tests use ≤ 40 simultaneous requests. A `threading.Barrier` releases threads together to maximise overlap. All futures have timeouts so a deadlock fails the test instead of hanging.
- After every concurrency test, assert INV-1 and INV-2 directly with SQL.
- **Negative control (recommended, one-off):** on a throwaway branch, temporarily replace the conditional `UPDATE` with a naive read-check-write and confirm TC-CONC-001/003 *fail*; record the result in the README. This demonstrates the tests can actually detect the bug. Never commit the naive code to `main`.

### 19.4 Backend test matrix

Level: **U** unit · **D** DB · **I** integration (API) · **C** concurrency.

#### Authentication and authorization (FR-AUTH-*, FR-ADMIN-002)

| ID | Scenario | Lvl | Expected |
|---|---|---|---|
| TC-AUTH-001 | Register valid user | I | 201, role `user`, no hash in response |
| TC-AUTH-002 | Password stored hashed | I | stored value ≠ plaintext, Argon2 prefix |
| TC-AUTH-003 | Duplicate email, different case/whitespace | I | 409 `EMAIL_ALREADY_REGISTERED`, one row |
| TC-AUTH-004 | Invalid email format | I | 422 |
| TC-AUTH-005 | Password < 8 and > 128 chars | I | 422 |
| TC-AUTH-006 | `role: "admin"` in register body | I | 422 (no escalation) |
| TC-AUTH-007 | Login valid | I | 200, token decodes, `exp` ≈ now+60 min, `sub` = user id |
| TC-AUTH-008 | Login wrong password | I | 401 `INVALID_CREDENTIALS` |
| TC-AUTH-009 | Login unknown email | I | 401, body identical to TC-AUTH-008 |
| TC-AUTH-010 | Protected route: missing / non-Bearer / malformed header | I | 401 `UNAUTHENTICATED` |
| TC-AUTH-011 | Expired token (clock advanced) | I | 401 |
| TC-AUTH-012 | Token signed with wrong secret / `alg: none` | I | 401 |
| TC-AUTH-013 | Valid token, user no longer exists | I | 401 |
| TC-AUTH-014 | Regular user on each admin endpoint | I | 403 `FORBIDDEN` (parametrised ×4) |
| TC-AUTH-015 | No token + invalid body on protected route | I | 401, not 422 |
| TC-AUTH-016 | Non-admin + invalid body on admin route | I | 403, not 422 |
| TC-AUTH-017 | Error bodies never contain password/hash/token text | I | assertion over all error responses |
| TC-AUTH-018 | JWT create/decode round-trip; wrong secret; expiry boundary | U | per spec |
| TC-AUTH-019 | Hash/verify; different salts for same password | U | per spec |
| TC-AUTH-020 | Name blank or > 100 chars | I | 422 |
| TC-AUTH-021 | Login for unknown email still runs a hash verification | U | dummy verify invoked |

#### Events and search (FR-EVENT-*)

| ID | Scenario | Lvl | Expected |
|---|---|---|---|
| TC-EVENT-001 | Admin creates event | I | 201; `seats_available == capacity` |
| TC-EVENT-002 | Code `" tech-1 "` | I/U | stored `TECH-1` |
| TC-EVENT-003 | Duplicate code | I | 409 `EVENT_CODE_EXISTS`, one row |
| TC-EVENT-004 | Duplicate code differing by case | I | 409 |
| TC-EVENT-005 | Invalid code format | I | 422 |
| TC-EVENT-006 | Missing required fields | I | 422 with per-field details |
| TC-EVENT-007 | Unknown category | I | 422 |
| TC-EVENT-008 | Negative price; > 2 decimals; price `0` | I | 422; 422; 201 |
| TC-EVENT-009 | Capacity 0, −1, 1.5, "10", > max | I | 422 |
| TC-EVENT-010 | `starts_at` naive; `starts_at` in the past | I | 422 |
| TC-EVENT-011 | Create as user / unauthenticated | I | 403 / 401 |
| TC-EVENT-012 | List returns only upcoming, ordered ascending | I | correct set and order |
| TC-EVENT-013 | Event with `starts_at == now` | I | excluded |
| TC-EVENT-014 | Pagination defaults, `page_size` 101, `page` 0 | I | defaults 1/20; 422 |
| TC-EVENT-015 | Sold-out upcoming event | I | listed with 0 seats |
| TC-EVENT-016 | Search by name (partial, case-insensitive) | I | match |
| TC-EVENT-017 | Search by venue | I | match |
| TC-EVENT-018 | Search by category | I | match |
| TC-EVENT-019 | Date range inclusive; naive date; from > to | I | match; 422; 422 |
| TC-EVENT-020 | Price range inclusive; min > max | I | match; 422 |
| TC-EVENT-021 | Combined filters | I | AND semantics |
| TC-EVENT-022 | `%` and `_` in search text | I | matched literally |
| TC-EVENT-023 | No match | I | 200, empty `items`, `total 0` |
| TC-EVENT-024 | `/events/search` not treated as `/events/{id}` | I | 200, not 422 |
| TC-EVENT-025 | Search excludes past events | I | excluded |
| TC-EVENT-026 | Admin updates event | I | 200; seats/capacity untouched |
| TC-EVENT-027 | Update to another event's code; to own code | I | 409; 200 |
| TC-EVENT-028 | Update unknown id | I | 404 |
| TC-EVENT-029 | Update body contains `capacity`/`seats_available` | I | 422 |
| TC-EVENT-030 | Update started event | I | 409 `EVENT_ALREADY_STARTED` |
| TC-EVENT-031 | Price update after bookings | I | old bookings unchanged |
| TC-EVENT-032 | Update as user / unauthenticated | I | 403 / 401 |
| TC-EVENT-033 | Delete event with no bookings | I | 204, gone |
| TC-EVENT-034 | Delete with confirmed booking | I | 409 `EVENT_HAS_BOOKINGS`, data intact |
| TC-EVENT-035 | Delete with only cancelled bookings | I | 409 (history preserved) |
| TC-EVENT-036 | Delete unknown id / as user | I | 404 / 403 |
| TC-EVENT-037 | Non-integer path id | I | 422 |

#### Admin (FR-ADMIN-*)

| ID | Scenario | Lvl | Expected |
|---|---|---|---|
| TC-ADMIN-001 | Add seats | I | capacity and seats both + n |
| TC-ADMIN-002 | `seats` 0, −1, 1.5, "5", 100001 | I | 422 |
| TC-ADMIN-003 | Unknown event / non-admin / started event | I | 404 / 403 / 409 |
| TC-ADMIN-004 | Would exceed capacity limit | I | 409 `CAPACITY_LIMIT_EXCEEDED` |
| TC-ADMIN-005 | Add seats then book newly added seats | I | succeeds, INV-2 holds |
| TC-ADMIN-006 | `create_admin` creates / is idempotent / rejects weak password | I | per spec |
| TC-ADMIN-007 | No admin or credentials created by migrations | D | none |

#### Booking (FR-BOOK-001…005)

| ID | Scenario | Lvl | Expected |
|---|---|---|---|
| TC-BOOK-001 | Book valid quantity | I | 201; seats reduced; one confirmed row |
| TC-BOOK-002 | `19.99 × 3` | I | total `59.97` exactly |
| TC-BOOK-003 | Price changed after booking, then second booking | I | first keeps old price; second uses new |
| TC-BOOK-004 | `tickets` 0, −1, 1.5, "2", true, null, missing | I | 422; seats unchanged; no row |
| TC-BOOK-005 | `tickets` > available | I | 409 `INSUFFICIENT_SEATS`; unchanged |
| TC-BOOK-006 | `tickets` == available | I | 201; seats 0 |
| TC-BOOK-007 | Sold-out event | I | 409 `INSUFFICIENT_SEATS` |
| TC-BOOK-008 | Started event | I | 409 `EVENT_ALREADY_STARTED`; unchanged |
| TC-BOOK-009 | Event starting exactly now | I | 409 |
| TC-BOOK-010 | Unknown event | I | 404 |
| TC-BOOK-011 | Unauthenticated | I | 401 |
| TC-BOOK-012 | `booked_at` equals clock; status `confirmed` | I | per clock |
| TC-BOOK-013 | **Rollback:** force failure on booking insert | I | seats restored, no row |
| TC-BOOK-014 | Admin can book | I | 201 |
| TC-BOOK-015 | My bookings returns only caller's, newest first | I | scoped, ordered |
| TC-BOOK-016 | My bookings empty | I | 200, empty |
| TC-BOOK-017 | Includes cancelled; `can_cancel` false when cancelled/started | I | flags correct |
| TC-BOOK-018 | My bookings unauthenticated | I | 401 |
| TC-BOOK-019 | My bookings pagination | I | envelope, bounds |

#### Cancellation (FR-BOOK-006/007)

| ID | Scenario | Lvl | Expected |
|---|---|---|---|
| TC-CANCEL-001 | Owner cancels | I | 200; status `cancelled`; `cancelled_at`; seats + tickets |
| TC-CANCEL-002 | Another user cancels | I | 404; nothing changes |
| TC-CANCEL-003 | Unknown booking | I | 404 |
| TC-CANCEL-004 | Cancel twice | I | 409 `BOOKING_ALREADY_CANCELLED`; seats restored once |
| TC-CANCEL-005 | Event started | I | 409 `CANCELLATION_WINDOW_CLOSED` |
| TC-CANCEL-006 | Event starts exactly now | I | 409 |
| TC-CANCEL-007 | Unauthenticated; admin cancelling another's booking | I | 401; 404 |
| TC-CANCEL-008 | Seats never exceed capacity after cancel | I/D | INV-1 holds |
| TC-CANCEL-009 | **Rollback:** force failure in seat restore | I | booking still `confirmed` |
| TC-CANCEL-010 | Cancel then rebook | I | seats consistent |
| TC-CANCEL-011 | Cancel, another user books freed seats | I | succeeds, INV-2 holds |

#### Concurrency (FR-BOOK-008, NFR-INT-01)

| ID | Scenario | Lvl | Expected |
|---|---|---|---|
| TC-CONC-001 | 10 seats; simultaneous requests for 7 and 5 (repeated N times) | C | exactly one success; seats 3 or 5; INV-2 |
| TC-CONC-002 | **Deterministic interleave:** session A reserves but has not committed; B's booking runs in a thread and blocks; A commits | C | B fails with `INSUFFICIENT_SEATS`; proves lock + re-check |
| TC-CONC-003 | 20 seats; 40 concurrent single-ticket bookings | C | exactly 20 succeed, 20 get 409; seats 0 |
| TC-CONC-004 | Random mixed quantities across users | C | INV-1, INV-2 hold |
| TC-CONC-005 | Two concurrent cancels of one booking | C | one 200, one 409; seats restored once |
| TC-CONC-006 | Cancel and book racing on a full event | C | all outcomes valid; INV-2 holds |
| TC-CONC-007 | N concurrent add-seats | C | capacity and seats equal sum; no lost update |
| TC-CONC-008 | HTTP-level 7 vs 5 using `AsyncClient` + `gather` | C | one 201, one 409 |
| TC-CONC-009 | Delete vs booking race | C | exactly one wins; no orphan |

#### Database constraints (INV-*)

| ID | Scenario | Lvl | Expected |
|---|---|---|---|
| TC-DB-001 | `seats_available < 0` | D | `IntegrityError` (`ck_events_seats_nonneg`) |
| TC-DB-002 | `seats_available > capacity` | D | `IntegrityError` |
| TC-DB-003 | capacity out of range | D | `IntegrityError` |
| TC-DB-004 | duplicate `event_code` | D | `IntegrityError` (`uq_events_event_code`) |
| TC-DB-005 | `tickets < 1`; `total ≠ unit × tickets` | D | `IntegrityError` |
| TC-DB-006 | invalid `status`; `cancelled_at` inconsistent with status | D | `IntegrityError` |
| TC-DB-007 | delete event that has bookings | D | FK violation |
| TC-DB-008 | migrate up → down → up; `alembic check` shows no drift | D | passes |

#### Security and operations

| ID | Scenario | Lvl | Expected |
|---|---|---|---|
| TC-SEC-001 | SQL-injection-style strings in search/inputs | I | treated as data |
| TC-SEC-002 | Forced unhandled exception | I | 500 generic envelope; no stack trace; logged |
| TC-SEC-003 | CORS: allowed vs disallowed origin | I | header only for allowed |
| TC-SEC-004 | Missing/short `JWT_SECRET` outside dev/test | U | startup fails |
| TC-SEC-005 | Error envelope shape for 401/403/404/405/409/422/500 | I | consistent contract |
| TC-SEC-006 | Login/register responses never include hash | I | absent |
| TC-SEC-007 | Logs contain no password/token | I | assertion on captured logs |
| TC-SEC-008 | Health: DB up → 200; DB down → 503 | I | per spec |

### 19.5 Frontend test matrix (Vitest + RTL; API module mocked; fake timers for time-dependent cases)

| ID | Scenario | Expected |
|---|---|---|
| TC-FE-001 | Register: empty fields | required messages |
| TC-FE-002 | Register: bad email, short password | inline messages; submit blocked |
| TC-FE-003 | Register success | redirect to login with banner |
| TC-FE-004 | Register 409 | message on email field |
| TC-FE-005 | Login success | session stored, redirect to `/` |
| TC-FE-006 | Login 401 | generic error; no token stored |
| TC-FE-007 | Unauthenticated visit to `/`, `/bookings` | redirect to login; return after login |
| TC-FE-008 | Logout | session cleared, redirect |
| TC-FE-009 | Any API 401 | session cleared, "expired" message |
| TC-FE-010 | Nav shows admin link only for admin | per role |
| TC-FE-011 | User opens `/admin/events` | redirected / forbidden |
| TC-FE-012 | Dashboard loading | skeletons |
| TC-FE-013 | Dashboard events render | name, venue, category, local date, price, seats |
| TC-FE-014 | Dashboard empty | empty state |
| TC-FE-015 | Dashboard error + Retry | error panel; retry refetches |
| TC-FE-016 | Filters submit / reset | correct query params |
| TC-FE-017 | Filter range errors | message; no request |
| TC-FE-018 | Search no results | "no events match" |
| TC-FE-019 | Pagination controls | page changes request |
| TC-FE-020 | Book enabled for available upcoming event | enabled, "Book" |
| TC-FE-021 | Sold out | disabled, "Sold out" |
| TC-FE-022 | Started (fake timers cross start time) | disabled, "Started" |
| TC-FE-023 | Quantity stepper bounds; live total | 1…seats; total updates |
| TC-FE-024 | Manual invalid quantity (0, 1.5, > seats) | error; confirm disabled |
| TC-FE-025 | Booking success | confirmation, list refetched, toast |
| TC-FE-026 | 409 `INSUFFICIENT_SEATS` | message; seats refetched; dialog usable |
| TC-FE-027 | 409 `EVENT_ALREADY_STARTED` | message |
| TC-FE-028 | Network error | retryable message; dialog open |
| TC-FE-029 | My Bookings content | status badges, snapshot price, totals |
| TC-FE-030 | Cancel visible only if `can_cancel` | per flag |
| TC-FE-031 | Cancel confirm / dismiss | API called only on confirm; row updates |
| TC-FE-032 | Cancel 409 | message |
| TC-FE-033 | My Bookings loading/empty/error | states |
| TC-FE-034 | Admin table renders actions | per row |
| TC-FE-035 | Event form validation; create success | per rules; list refreshed |
| TC-FE-036 | Duplicate code 409 | field error |
| TC-FE-037 | Edit prefilled; payload excludes inventory | per spec |
| TC-FE-038 | Delete confirm; `EVENT_HAS_BOOKINGS` message | per spec |
| TC-FE-039 | Add seats validation and success | counts refreshed |
| TC-FE-040 | Dialog accessibility: role, label, focus trap, Esc, focus return; fields labelled | per spec |
| TC-FE-041 | API client: bearer header, error envelope → `ApiError`, network failure | per spec |
| TC-FE-042 | `datetime` helpers: local ↔ UTC, formatting | per spec |
| TC-FE-043 | `money` helper formatting | per spec |

**End-to-end (P3):** E2E-001 register → admin creates event → user books → sees booking → cancels; E2E-002 sold-out state; E2E-003 admin add seats. If skipped, a manual smoke checklist is executed and documented in the test report.

### 19.6 Coverage and quality targets **[R]**
Behavioural correctness outranks the percentage. Targets: backend ≥ 90 % line **and** branch coverage on `services/` and `rules/`, ≥ 85 % overall; frontend ≥ 80 % on `src/` (excluding entry files). CI enforces `--cov-fail-under` for the overall threshold only. Every business rule in §10 must map to at least one named test. Mutation-style spot checks (negative control, §19.3) are preferred to chasing 100 %.

### 19.7 Test report deliverable **[A]**
Generated from real runs: backend `pytest` with JUnit XML, `--cov` terminal and HTML reports; frontend `vitest run --coverage` with JUnit output. Raw artifacts go to git-ignored `reports/` and are uploaded as CI artifacts. A human-readable summary `docs/TEST_REPORT.md` is committed with the real command output, counts, coverage, date and commit SHA — produced from the final run, never hand-written numbers.

---

## 20. Git and Development Workflow

### 20.1 Rules **[A][J]**
- **Fresh repository** created for this assessment; first commit dated after the receipt date recorded in §1. No code or history copied from earlier projects.
- Small, focused commits; each commit does one thing and its message says what and why.
- **No fabricated history:** no back-dated commits, no `--date` tricks, no reconstructing "TDD" after the fact. If a slice was implemented without a test first, the history stays honest and the slice is retro-tested in a clearly labelled commit.
- Never squash-merge or rewrite pushed history; the red → green → refactor sequence must remain visible.

### 20.2 Commit message convention (Conventional Commits) **[R]**
`<type>(<scope>): <imperative summary>` with types `test`, `feat`, `fix`, `refactor`, `docs`, `chore`, `build`, `ci`. Scopes: `auth`, `events`, `bookings`, `db`, `core`, `ui`, `infra`.

| Phase | Commit | Body |
|---|---|---|
| Red | `test(events): reject duplicate event code` | `Red: POST /api/events with existing code returns 201 (expected 409).` — the *observed* failure |
| Green | `feat(events): return 409 for duplicate event code` | brief rationale |
| Refactor | `refactor(events): extract normalize_event_code` | `No behaviour change; suite green.` |

Example sequences are templates only; real messages must describe real observations.

### 20.3 AI co-author trailer **[A]**
Every commit in which an AI tool materially helped (code, tests, docs, commit text) ends with **two empty lines** followed by the trailer, using the exact format given in the assessment (`Co-authored-by: <AI tool name> <AI@users.noreply.github.com>`), naming the tool actually used on that commit (e.g. Antigravity, ChatGPT, Claude, Gemini). Commits written entirely by hand carry no trailer — adding it everywhere would itself be misleading. The author, not the agent, makes the commits so the trailer is applied deliberately; a `.gitmessage` template helps remember the format. **Before the first commit, re-read the assessment's trailer wording and copy it verbatim**; if it differs from this paraphrase, the assessment wins. **Practical note:** by default Git collapses consecutive blank lines in a commit message, so use `git commit --cleanup=verbatim -F <message-file>` (or a helper that does) to keep the two empty lines exactly as the assessment specifies; verify with `git log -1 --format=%B`.

### 20.4 Branching and merging **[R]**
- `main` stays releasable. Work happens on short-lived branches `feat/<slice>` / `fix/<topic>` / `docs/<topic>`.
- Each branch contains its red/green/refactor commits; merge with `git merge --no-ff` after the suite is green. No squash.
- CI runs on every push to every branch: it is *expected* to be red on a red commit and green on the green commit, which is genuine, inspectable TDD evidence.
- Milestone tags (`v0.1-auth`, `v0.2-events`, …) mark reviewable states.

### 20.5 Implementation phases (reviewable, in order)

| Phase | Scope | First failing tests | Exit criteria |
|---|---|---|---|
| P0 | Repo, `.gitignore`, `.editorconfig`, README skeleton, SRS, `prompts/`, Compose DB, backend/frontend scaffolds, linters, CI skeleton | *(scaffold; no business logic)* | CI green on empty suites; DB starts |
| P1 | Core: settings, clock, errors/envelope, DB session, test fixtures, health | TC-SEC-005, TC-SEC-008 | Envelope contract tested |
| P2 | Schema + Alembic `0001` + models | TC-DB-001…008 | Constraints proven; migration up/down |
| P3 | Auth: register, login, JWT, `current_user`, `require_admin`, `create_admin` | TC-AUTH-001… | All AUTH tests green |
| P4 | Events (admin): create, update, delete, add-seats | TC-EVENT-001…, TC-ADMIN-001… | Admin tests green |
| P5 | Events (read): list, search | TC-EVENT-012… | Read tests green |
| P6 | Booking | TC-BOOK-001… | Booking tests green incl. rollback |
| P7 | Cancellation + my bookings | TC-CANCEL-001…, TC-BOOK-015… | Green |
| P8 | Concurrency suite + negative control | TC-CONC-001… | INV-1/INV-2 proven under load |
| P9 | Frontend: client, auth, guards, then screens (dashboard → booking → my bookings → admin) | TC-FE-* in order | Component tests green |
| P10 | Polish: responsive/a11y pass, screenshots, seed script, README, test report, optional E2E | — | §26 checklist complete |
| P11 | *Optional:* deployment | — | Only if all else is done |

### 20.6 Quality checks before each push
`ruff check`, `ruff format --check`, `pytest` (relevant subset, full suite before merge), `eslint`, `tsc --noEmit`, `vitest run`. Optionally enforced locally by a `pre-push` hook; always enforced by CI.

### 20.7 Time-boxing and cut lines **[R]**
When the schedule is tight, work strictly in tiers and do not start a tier until the one above is complete and verified. Cut lines may drop *recommendations*, never assessment requirements.

| Tier | Contents |
|---|---|
| **1 — Must ship** (assessment-mandated) | Phases P0–P9 (CI may be a minimal skeleton): all 11 endpoints built test-first; core business-rule tests; concurrency tests TC-CONC-001…005; every required React screen (FR-UI-001…013) with the key component tests; screenshots from the real app; `docs/TEST_REPORT.md` from a real run; complete `prompts/`; README with setup, API quick reference and "My AI Usage"; co-author trailers |
| **2 — Should ship** | Full CI workflow; remaining TC-FE and TC-CONC cases; coverage targets (§19.6); negative-control experiment; seed script; accessibility/responsive polish pass |
| **3 — Only if everything above is done** | Playwright E2E, mypy, live deployment, extra tooling |

Rules: backend first (its tests are the TDD evidence), then frontend. Never trade test-first discipline, trailers or `prompts/` completeness for speed. If a Tier 2 area is dropped, state it under "Known limitations" in the README instead of implying coverage. Save each AI session to `prompts/` as it ends, not at the end.

---

## 21. AI Usage and Transparency

### 21.1 Tools and intended roles **[A]**

| Tool | Role |
|---|---|
| Claude | Requirements analysis and SRS generation |
| ChatGPT | Planning, learning, technical review, debugging |
| Antigravity IDE | AI-assisted implementation and test writing under TDD |
| Gemini | Assessment analysis and independent review of this SRS. Its suggestions were checked against the assessment before being applied |

### 21.2 Obligations

| Requirement | How this project satisfies it |
|---|---|
| Complete, unedited AI history in root `prompts/` | One file per session, e.g. `prompts/2026-12-11_claude_srs-generation.md`, `prompts/<date>_gemini_srs-review.md`, saved exactly as the tool exports it (`.md`, `.json`, `.jsonl`, `.txt`) or given as public share links; if a tool cannot export or store history, a complete paste of each conversation goes in a file that names the tool. Include the session that produced this SRS (including attached-file analysis) and every later session. **No trimming, summarising, editing or converting** (summarised or edited history may cause immediate rejection). Redact only credentials, personal data and local filesystem paths, marking each redaction visibly |
| Co-author trailers | §20.3 |
| README section titled exactly **`My AI Usage`** | Contains: every tool actually used (Claude, ChatGPT, Antigravity, Gemini, and any other); what each was used for; examples of prompts/outcomes; how output was verified (running red tests, reading diffs, manual testing); mistakes or limitations encountered **(written from real experience at the end)**; reflection on benefits, risks and human responsibility |
| Honesty | Never describe AI help that did not happen, nor hide help that did; never fabricate conversations, commit history, or test evidence |

### 21.3 Rules for AI-assisted implementation
1. The SRS is the specification; deviations need a recorded decision (§29).
2. The agent must write a failing test first and **show the failing run** before implementing; the human re-runs it.
3. Minimal implementation, then refactor; no unrequested features; no new dependencies without approval.
4. The human reviews every diff, runs linters/tests, and commits (with trailer where applicable).
5. Generated code the author cannot explain is not committed; the author can defend each design decision at interview (§12.5 especially).
6. Suggested file `AGENTS.md`/agent rules in the repo repeating rules 1–5 for Antigravity (itself part of the transparent record).

---

## 22. DevOps and Reproducibility

### 22.1 Local workflow **[R]**

```bash
# 1. Database (Docker Compose; creates `tickets` and `tickets_test`)
docker compose up -d db

# 2. Backend
cd backend
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env                                  # set JWT_SECRET (>= 32 chars)
alembic upgrade head
python -m scripts.create_admin --email admin@example.com --name "Admin"   # prompts for password
python -m scripts.seed_demo                           # optional demo events
uvicorn app.main:app --reload                         # http://localhost:8000/docs

# 3. Frontend
cd ../frontend
npm ci && cp .env.example .env
npm run dev                                           # http://localhost:5173

# 4. Tests
cd ../backend && pytest
cd ../frontend && npm test
```
If Docker is unavailable, the README documents installing PostgreSQL locally and creating the two databases.

### 22.2 Docker Compose (database only)
```yaml
services:
  db:
    image: postgres:16
    environment:
      POSTGRES_USER: tickets
      POSTGRES_PASSWORD: tickets_dev_password   # development only, not a secret
      POSTGRES_DB: tickets
    ports: ["5432:5432"]
    volumes:
      - pgdata:/var/lib/postgresql/data          # persistent data
      - ./docker/postgres/init-test-db.sql:/docker-entrypoint-initdb.d/init-test-db.sql:ro
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U tickets -d tickets"]
      interval: 5s
      timeout: 5s
      retries: 10
volumes:
  pgdata:
```
`init-test-db.sql`: `CREATE DATABASE tickets_test;`. The backend and frontend run on the host in development; containerising them is not needed (and would add nothing the assessment asks for).

### 22.3 Migrations
`alembic upgrade head` is the only way schema changes reach any database (dev, test, CI). Each change: write the test/model first, create a migration, hand-check constraints, verify up/down/up (TC-DB-008) and `alembic check`.

### 22.4 Environment variables
See §13.4 (backend). Frontend: `VITE_API_BASE_URL` (default `http://localhost:8000/api`), `VITE_CURRENCY` (default `INR`). Only `VITE_`-prefixed values reach the browser; no secret ever does.

### 22.5 Continuous integration (GitHub Actions) **[R]**

| Job | Steps |
|---|---|
| `backend` | checkout → set up Python → install deps → start `postgres:16` service (creates test DB) → `ruff check` → `ruff format --check` → `alembic upgrade head` → `alembic check` → `pytest` with coverage + JUnit → upload reports |
| `frontend` | checkout → set up Node → `npm ci` → `eslint` → `tsc --noEmit` → `vitest run --coverage` → `vite build` → upload reports |
| (optional) `e2e` | only if Playwright is adopted |

Triggers: push to any branch and pull requests. No secrets are needed beyond a throwaway test `JWT_SECRET` defined in the workflow.

### 22.6 Health and verification
`GET /api/health` supports a quick "is it up and connected" check. Build verification = `vite build` + `pytest` + `alembic upgrade head` on an empty DB succeeding in CI.

### 22.7 Deployment (optional, P3) **[A]**
Considered only after §26 is complete: static frontend on a free static host, backend + managed PostgreSQL on a free-tier platform, `CORS_ALLOWED_ORIGINS` and `VITE_API_BASE_URL` set accordingly, migrations run on release. Failure to deploy has no effect on the mandatory deliverables; the README must still document local setup fully.

---

## 23. Assumptions and Constraints

### 23.1 Constraints (fixed by the assessment) **[A]**
Permitted backend stacks only; persistent (non in-memory) database; React + HTML5 + CSS3 + Tailwind; token-based auth; endpoint paths and methods as listed; business rules in §10; TDD with Red-Green-Refactor history; co-author trailers; "My AI Usage" README section; `prompts/` folder; test report; fresh repository with first commit after receipt; no plagiarism.

### 23.2 General assumptions **[S]**
- Single-instance deployment, single currency, single organiser; no multi-tenancy.
- English-only UI; modern evergreen browsers.
- Dataset small (thousands of events at most).
- The author has Docker or can install PostgreSQL locally.

### 23.3 Ambiguity and assumption register

| ID | Source ambiguity | Recommended decision | Rationale | Impact | Requires human approval? |
|---|---|---|---|---|---|
| AMB-01 | The "Events (Protected)" heading does not say whether read endpoints need a token | **All event endpoints require a valid token** (any role may read) | Literal reading of "Protected"; matches the login-first UI; one dependency to relax later | API, UI route guards, tests | **Yes** |
| AMB-02 | Delete event when bookings exist | Block with **409 `EVENT_HAS_BOOKINGS`**; FK `RESTRICT`; no soft delete | Preserves booking history (INV-4); simplest safe behaviour | API, DB, admin UI message | **Yes** |
| AMB-03 | Event-code case/whitespace/format | Trim + upper-case; pattern `^[A-Z0-9][A-Z0-9_-]{2,29}$`; unique | Prevents near-duplicates; DB-enforceable | API, DB | **Yes** (low risk) |
| AMB-04 | Timezone handling | Store UTC `TIMESTAMPTZ`; require tz-aware input; emit ISO-8601 UTC; UI shows local; injectable clock | Removes an entire class of bugs; testable | Everywhere with dates | No (standard practice) |
| AMB-05 | How admins are created | `scripts/create_admin` only; register cannot set role; no seeded credentials | Prevents privilege escalation | Script, README, tests | **Yes** |
| AMB-06 | Only "seats available" exists; how do add-seats/update interact with a total | Add `capacity`; add-seats raises both; **PUT cannot change inventory**; no shrinking | Enables INV-1/INV-2; single code path for inventory | DB, API, PUT schema | **Yes** |
| AMB-07 | Pagination and sorting not specified | Envelope `{items,page,page_size,total}`; defaults 1/20, max 100; events by `starts_at ASC`; bookings newest first | Predictable, bounded responses | Response shape, UI pagination | **Yes** (changes JSON shape) |
| AMB-08 | Event changes after bookings exist | Descriptive fields editable until start; price change never touches existing bookings; started events immutable; `starts_at` must stay future | Snapshot protects users; keeps history meaningful | API, tests | **Yes** |
| AMB-09 | Search semantics unspecified | Params `name, venue, category, date_from, date_to, min_price, max_price`; AND; substring case-insensitive; inclusive ranges; upcoming only; tz-aware datetimes | Covers all listed criteria unambiguously | API, UI filters | **Yes** |
| AMB-10 | May events be created/updated with past dates | Rejected with 422 (tests create past events via factories) | Prevents meaningless events | API, test setup | **Yes** |
| AMB-11 | Registration fields unspecified | `name`, `email`, `password`; unknown fields rejected | Minimal sensible identity | API, UI form | **Yes** (low risk) |
| AMB-12 | Non-owner cancel: 403 or 404 | **404 `BOOKING_NOT_FOUND`** | Avoids confirming other users' booking IDs; ownership checked inside the SQL | API, tests, UI copy | **Yes** (reviewer may expect 403; trivial to change) |
| AMB-13 | Category list ("e.g.") | Controlled list `concert, conference, sports, theatre, other` | Reliable filtering; easy dropdown | DB `CHECK`, UI | **Yes** |
| AMB-14 | Price rules / currency | `0 ≤ price ≤ 1,000,000.00`, 2 decimals, free events allowed; single implicit currency, UI default `INR` via env | Avoids float/currency scope | DB, UI formatting | **Yes** (low risk) |
| AMB-15 | May admins book tickets | Yes (no rule forbids it) | Simplicity | None | No |
| AMB-16 | No `GET /events/{id}` in the assessment | Do not add it; no separate details page; details on card/dialog | "Do not silently change endpoints" | UI scope | **Yes** |
| AMB-17 | "Already passed"/"before the event starts" at the exact start instant | Bookable/cancellable only while `now < starts_at` | Single consistent boundary | Rules, tests | **Yes** (low risk) |
| AMB-18 | Token lifetime and storage | 60-minute access token; `sessionStorage`; no refresh | Simple; trade-offs in §17.3 | Security, UI | **Yes** |
| AMB-19 | Booking status values | Only `confirmed` and `cancelled` | Exactly as assessment | DB | No |
| AMB-20 | Add-seats limits and on started events | 1…100,000 per call; capacity ≤ 1,000,000; 409 if started | Prevent overflow / meaningless changes | API, DB | **Yes** (low risk) |
| AMB-21 | Partial cancellation | Not supported; whole booking only | Not asked for | Scope | No |
| AMB-22 | Co-author trailer layout ("two empty lines") vs usual Git trailer layout | Follow the assessment literally; copy its wording verbatim | Assessment is authoritative | Commit hygiene | No |
| AMB-23 | Test report format unspecified | JUnit XML + coverage HTML as artifacts; committed `docs/TEST_REPORT.md` from real output | Verifiable and readable | Docs, CI | **Yes** |
| AMB-24 | "Received" date unknown to this SRS | Receipt time recorded in §1: 2026-12-10 22:14 IST | Mandatory rule needs evidence | Process | No — **done** |
| AMB-25 | Chat tools (e.g. Claude.ai) may lack native export | Save in tool's own export format or share link; else full paste naming the tool | Matches assessment fallback | `prompts/` | **Yes** (author must act) |
| AMB-26 | Route prefix | `/api` prefix on all routes | Assessment paths already begin with `/api` | None | No |
| AMB-27 | JD names Java, Rails, Bootstrap, Angular | Not adopted; context only | Hierarchy: assessment > JD | Stack | No |
| AMB-28 | The assessment's admin UI must delete events, but the only list endpoint returns upcoming events | Admin UI manages upcoming events only; started events cannot be edited or deleted from the UI (documented limitation) | Avoids adding an endpoint not in the assessment | Admin UI scope | **Yes** (low risk) |
| AMB-29 | "Whole number" ticket count: is JSON `2.0` valid | Rejected: `tickets` must be a JSON integer (`2`); `2.0`, `"2"`, `true` → 422 | Strict, unambiguous contract | API, tests | No |

---

## 24. Risks and Mitigations

| ID | Risk | Likelihood / impact | Mitigation |
|---|---|---|---|
| RSK-01 | Overselling bug or regression in booking logic | Low / **Critical** | Conditional `UPDATE`, `CHECK`s, INV-2 asserted in all concurrency tests, negative-control experiment |
| RSK-02 | TDD evidence thin because AI writes code before tests | Medium / High | §21.3 rules; human runs every red step; commit convention; CI history |
| RSK-03 | `prompts/` incomplete or edited → rejection | Medium / **Critical** | Save each session immediately after it ends; checklist item; no editing |
| RSK-04 | Missing/incorrect co-author trailers | Medium / Medium | `.gitmessage` template; AI-involvement check before commit; final `git log` audit |
| RSK-05 | First commit before receipt date, or reused repo | Low / **Critical** | Record receipt date; `git init` fresh after it; no copying from earlier kata |
| RSK-06 | Scope creep or running out of time | Medium / High | Non-goals §5.3; phase plan §20.5; P3 items last |
| RSK-07 | Flaky concurrency tests | Medium / Medium | Deterministic interleave test (TC-CONC-002); barriers; timeouts; sized pool |
| RSK-08 | Timezone/boundary bugs | Medium / Medium | UTC-only, injectable clock, boundary tests (`starts_at == now`) |
| RSK-09 | No rate limiting → brute-force login | Medium / Low | Argon2 cost; documented limitation in README |
| RSK-10 | Token theft via XSS (`sessionStorage`) | Low / Medium | React escaping, no third-party scripts, short expiry; trade-off documented |
| RSK-11 | Reviewer cannot run the project (no Docker/Postgres) | Medium / High | README: Compose path and local-Postgres path; `.env.example`; CI proves a clean run |
| RSK-12 | Application vs DB clock skew if scaled out | Low / Low | Single instance assumed; switch to SQL `now()` if scaled |
| RSK-13 | Alembic autogenerate misses `CHECK` constraints | High / Medium | Hand-written migrations; TC-DB tests; `alembic check` |
| RSK-14 | SQLAlchemy identity-map staleness after bulk `UPDATE` | Medium / Medium | Core statements for inventory; no pre-loading; tests read fresh data |
| RSK-15 | AI-generated code the author cannot explain | Medium / High | Rule: not committed unless explained; review diffs; keep design small |
| RSK-16 | Assumption that auth runs before validation is wrong in FastAPI | Low / Medium | TC-AUTH-015/016 fail loudly; adjust dependency order |
| RSK-17 | Secrets committed | Low / High | `.gitignore`, `.env.example`, pre-push review |
| RSK-18 | Reviewer disagrees with an [S] decision (e.g. 404 vs 403, pagination envelope) | Medium / Low | Decisions documented with rationale; each is a small isolated change |

---

## 25. Requirements Traceability Matrix

Frontend screens: **Reg** Register · **Log** Login · **Dash** Dashboard (+ filters, booking dialog) · **MyB** My Bookings · **Adm** Admin events (+ dialogs).

| Source requirement | Requirement ID(s) | Business rule | API | DB entity | Screen | Test cases |
|---|---|---|---|---|---|---|
| AR-AUTH-01 Register | FR-AUTH-001 | — | `POST /api/auth/register` | `users` | Reg | TC-AUTH-001…006, 019, 020; TC-FE-001…004 |
| AR-AUTH-02 Login | FR-AUTH-002 | — | `POST /api/auth/login` | `users` | Log | TC-AUTH-007…009, 018, 021; TC-FE-005/006 |
| AR-TECH-04 Token auth | FR-AUTH-003, FR-AUTH-004 | SEC-02…04 | all protected | `users` | all | TC-AUTH-010…017; TC-FE-007…009 |
| AR-API-03 Create event | FR-EVENT-001, 007 | BR-EVT-01…06 | `POST /api/events` | `events` | Adm | TC-EVENT-001…011; TC-FE-035/036 |
| AR-API-04 List upcoming | FR-EVENT-003 | BR-EVT-10 | `GET /api/events` | `events` | Dash | TC-EVENT-012…015; TC-FE-012…015, 019 |
| AR-API-05 Search | FR-EVENT-004 | AMB-09 | `GET /api/events/search` | `events` | Dash | TC-EVENT-016…025; TC-FE-016…018 |
| AR-API-06 Update | FR-EVENT-005 | BR-EVT-01, 07, 09 | `PUT /api/events/{id}` | `events` | Adm | TC-EVENT-026…032; TC-FE-037 |
| AR-API-07 Delete | FR-EVENT-006 | BR-EVT-08, INV-4 | `DELETE /api/events/{id}` | `events`, `bookings` | Adm | TC-EVENT-033…037; TC-DB-007; TC-CONC-009; TC-FE-038 |
| AR-API-08 Book | FR-BOOK-001, 002, 003, 004, 008 | BR-BOOK-01…08, INV-1…3 | `POST /api/events/{id}/book` | `events`, `bookings` | Dash | TC-BOOK-001…014; TC-CONC-001…004, 008; TC-FE-020…028 |
| AR-API-09 Add seats | FR-ADMIN-001 | INV-1, INV-2 | `POST /api/events/{id}/add-seats` | `events` | Adm | TC-ADMIN-001…005; TC-CONC-007; TC-FE-039 |
| AR-API-10 My bookings | FR-BOOK-005 | SEC-05 | `GET /api/bookings/me` | `bookings` | MyB | TC-BOOK-015…019; TC-FE-029, 033 |
| AR-API-11 Cancel | FR-BOOK-006, 007 | BR-CAN-01…07 | `POST /api/bookings/{id}/cancel` | `bookings`, `events` | MyB | TC-CANCEL-001…011; TC-CONC-005/006; TC-FE-030…032 |
| AR-EVT-01 Event attributes | FR-EVENT-007 | BR-EVT-03…05 | events endpoints | `events` | Dash, Adm | TC-EVENT-005…010; TC-DB-001…004 |
| AR-BR-01 Unique code | FR-EVENT-002 | BR-EVT-01, 02 | create, update | `events.event_code` | Adm | TC-EVENT-003/004/027; TC-DB-004; TC-FE-036 |
| AR-BR-02 Ticket count | FR-BOOK-002 | BR-BOOK-01…03 | book | `events`, `bookings` | Dash | TC-BOOK-004…007; TC-FE-023/024 |
| AR-BR-03 No past events | FR-BOOK-003 | BR-BOOK-04 | book | `events.starts_at` | Dash | TC-BOOK-008/009; TC-FE-022 |
| AR-BR-04 Booking record | FR-BOOK-004 | BR-BOOK-05…07, INV-3 | book, my bookings | `bookings` | MyB | TC-BOOK-001…003, 012; TC-DB-005/006 |
| AR-BR-05 Cancellation | FR-BOOK-006/007 | BR-CAN-01…07, INV-2, INV-5 | cancel | `bookings`, `events` | MyB | TC-CANCEL-001…011 |
| AR-FE-01 Stack | §8 | — | — | — | all | build + lint in CI |
| AR-FE-02 Auth forms | FR-UI-001, 002 | — | register, login | — | Reg, Log | TC-FE-001…006 |
| AR-FE-03 Dashboard | FR-UI-004 | BR-EVT-10 | list | `events` | Dash | TC-FE-012…015 |
| AR-FE-04 Search/filter | FR-UI-005 | AMB-09 | search | `events` | Dash | TC-FE-016…018 |
| AR-FE-05 Book button | FR-UI-006, 007 | BR-BOOK-01…04 | book | — | Dash | TC-FE-020…028 |
| AR-FE-06 My Bookings | FR-UI-008, 009 | BR-CAN-* | my bookings, cancel | `bookings` | MyB | TC-FE-029…033 |
| AR-FE-07 Admin UI | FR-UI-010…013 | BR-EVT-* | admin endpoints | `events` | Adm | TC-FE-034…039 |
| AR-FE-08 Design/UX | FR-UI-014…016 | — | — | — | all | TC-FE-040; manual a11y/responsive checklist; screenshots |
| AR-PR-01 TDD | §19, §20 | — | — | — | — | Git history, CI runs, TEST_REPORT |
| AR-PR-02 Clean code | §13, NFR-MNT-* | — | — | — | — | Lint, review |
| AR-PR-03 Git | §20 | — | — | — | — | `git log` audit |
| AR-PR-04 Co-author | §20.3 | — | — | — | — | `git log` audit |
| AR-PR-05 My AI Usage | §21.2 | — | — | — | — | README review |
| AR-DL-01…08 Deliverables | §26 | — | — | — | — | Checklist |

---

## 26. Submission Checklist

Verification column states how to *prove* each item before submitting.

| ☐ | Item | Source | Verify by |
|---|---|---|---|
| ☐ | Receipt date/time of the assessment recorded in §1 | AR-DL-06 | Matches the email/portal timestamp |
| ☐ | **New** repository; first commit dated after receipt; nothing reused from earlier katas (e.g. Sweet Shop, Car Dealership) | AR-DL-06 | `git log --reverse --format='%H %ad' \| head -1` |
| ☐ | All 11 endpoints implemented with the paths/methods in §16 | AR-API-* | Integration tests; `/docs` |
| ☐ | Persistent PostgreSQL; migrations create schema from empty | AR-TECH-03 | CI job; `alembic upgrade head` |
| ☐ | JWT auth, admin-only enforcement server-side | AR-TECH-04 | TC-AUTH-* |
| ☐ | All business rules tested incl. concurrency | AR-BR-* | Test report |
| ☐ | React + HTML5 + CSS3 + Tailwind SPA with every required screen | AR-FE-* | Manual walkthrough + screenshots |
| ☐ | Backend and frontend suites green; linters clean | AR-PR-01/02 | CI green on final commit |
| ☐ | Visible Red-Green-Refactor in backend history | AR-PR-01 | `git log --oneline --graph` |
| ☐ | Frequent, descriptive commits | AR-PR-03 | `git log` |
| ☐ | Co-author trailer (two empty lines + exact format) on **every** AI-assisted commit | AR-PR-04 | `git log --format=%B` audit |
| ☐ | README: project explanation | AR-DL-02 | Review |
| ☐ | README: API quick reference with example request bodies for all 11 endpoints (create-event takes `capacity`, not `seats_available`); OpenAPI examples present | AR-DL-02 | Each README payload works when sent with `curl`/`/docs` |
| ☐ | README: detailed backend **and** frontend setup/run instructions, tested on a clean clone | AR-DL-02 | Follow steps on a fresh clone |
| ☐ | README: screenshots of the final app in action (stored in `docs/screenshots/`) | AR-DL-02 | Images render on GitHub |
| ☐ | README: section titled exactly **"My AI Usage"** — tools, how used, reflection | AR-PR-05 | Heading text check |
| ☐ | Test report showing suite results (`docs/TEST_REPORT.md` + artifacts) from the final run | AR-DL-03 | Matches final commit SHA |
| ☐ | `prompts/` at repo root with **every** AI session, unedited, exactly as exported (or public share links; or full paste naming the tool); only credentials/personal info/local paths redacted | AR-DL-04 | Compare against the list of sessions used (Claude, ChatGPT, Antigravity, Gemini, any other) |
| ☐ | No secrets, `.env`, tokens or personal data in the repo or history | RSK-17 | Search history before pushing |
| ☐ | No copied code from other repositories/developers | AR-DL-07 | Self-review |
| ☐ | Author can explain every design decision (esp. §12.5, §8) | AR-PR-06 | Mock interview |
| ☐ | **Either** public GitHub repository link **or** bundle: commit everything; `git bundle create <your-full-name>.bundle --all`; `git bundle verify <your-full-name>.bundle` reports OK; upload via the provided link | AR-DL-01/08 | Verify output |
| ☐ | *(Optional)* live deployment link | AR-DL-05 | Link opens; does not replace local setup docs |

---

## 27. Acceptance Criteria (system level)

| ID | Scenario |
|---|---|
| SA-01 | **Given** an event with 10 seats left and two users, **when** they simultaneously request 7 and 5 tickets, **then** exactly one request succeeds, the other receives 409 `INSUFFICIENT_SEATS`, and `seats_available` is 3 or 5, equal to `capacity − Σ confirmed tickets`. |
| SA-02 | **Given** a user books 3 tickets at 19.99, **when** the admin later changes the price to 25.00, **then** the booking still shows unit 19.99 and total 59.97, and a new booking uses 25.00. |
| SA-03 | **Given** a confirmed booking for a future event, **when** its owner cancels, **then** the booking is `cancelled`, the tickets return to the event, and a second cancel returns 409 without changing seats. |
| SA-04 | **Given** a booking, **when** another user (or an admin) attempts to cancel it, **then** the response is 404 and nothing changes. |
| SA-05 | **Given** an event whose start time has passed (or equals now), **when** a user books or cancels, **then** the request is rejected with 409 and no state changes; the UI shows "Started" and no Cancel button. |
| SA-06 | **Given** an invalid ticket count (0, −1, 1.5, text) or one above availability, **when** booking, **then** a clear error is returned and seats are unchanged. |
| SA-07 | **Given** an existing event code, **when** an admin creates or updates another event to use it (any case), **then** the request is rejected with 409 `EVENT_CODE_EXISTS`. |
| SA-08 | **Given** a non-admin token, **when** any admin endpoint is called, **then** 403 is returned before any change, regardless of UI. |
| SA-09 | **Given** an event with bookings, **when** an admin deletes it, **then** 409 is returned and all data remains. |
| SA-10 | **Given** an expired or malformed token, **when** a protected endpoint is called, **then** 401 is returned and the UI returns the user to login with a message. |
| SA-11 | **Given** a clean clone, **when** the README steps are followed, **then** the database migrates, the backend and frontend start, and both test suites pass. |
| SA-12 | **Given** the repository history, **when** a reviewer reads it, **then** backend features show test-first commits, AI-assisted commits carry trailers, and `prompts/` holds the complete sessions. |

---

## 28. Definition of Done

### 28.1 Per slice (feature increment)
- [ ] Failing test(s) written first; failure observed and recorded in the red commit body.
- [ ] Minimal implementation; tests green; refactor done with tests green.
- [ ] Related FR, BR and error codes match this SRS (or a decision is logged in §29).
- [ ] Linters/type checks clean; no dead code, commented-out code or debug output.
- [ ] Public functions documented; comments explain *why*.
- [ ] CI green on the branch before merge; merged with `--no-ff`.
- [ ] AI session saved to `prompts/`; trailer added where AI helped.

### 28.2 Project (final)
- [ ] Every FR in §9 implemented; every TC in §19 exists and passes (or P3 items explicitly deferred in the README).
- [ ] INV-1…INV-6 proven by DB and concurrency tests; negative control recorded.
- [ ] Coverage targets in §19.6 met or deviations explained.
- [ ] Responsive and accessibility checklist (§14.8) walked through; screenshots taken from the real app.
- [ ] `docs/TEST_REPORT.md` generated from the final commit's run.
- [ ] README complete (explanation, setup for both parts, screenshots, design decisions, limitations, **My AI Usage**).
- [ ] §26 checklist fully ticked; Tier 1 of §20.7 complete before any Tier 2/3 work.

---

## 29. Open Questions and Decision Register

### 29.1 Decisions

| ID | Decision | Status | Owner |
|---|---|---|---|
| DEC-001 | Python + FastAPI, Pydantic, SQLAlchemy, Alembic, pytest + HTTPX; React + Tailwind + Vitest/RTL | **Approved** (2026-12-11) | Author |
| DEC-002 | PostgreSQL | Proposed (accepted with DEC-001 unless changed) | Author |
| DEC-003 | Synchronous SQLAlchemy | Proposed | Author |
| DEC-004 | Argon2id password hashing | Proposed | Author |
| DEC-005 | `/api` prefix | Proposed | Author |
| DEC-006 | Real PostgreSQL in tests | Proposed | Author |
| DEC-007 | Concurrency strategy: conditional atomic `UPDATE … RETURNING` in READ COMMITTED (§12.5) | Proposed | Author |
| DEC-008 | `capacity` column and INV-2 | Proposed (AMB-06) | Author |
| DEC-009 | Commit convention, `--no-ff` merges, no squash | Proposed | Author |

### 29.2 Items needing your explicit approval or action
Mark each **Approved / Changed (with the new value)** in this table before implementation starts. Silence means the recommended default in §23.3 applies.

| # | Question | Default if unanswered |
|---|---|---|
| 1 | Event read endpoints require login (AMB-01)? | Yes |
| 2 | Block event deletion when bookings exist (AMB-02)? | Yes, 409 |
| 3 | Add `capacity`; PUT cannot edit inventory (AMB-06)? | Yes |
| 4 | Paginated envelope on list endpoints (AMB-07)? | Yes |
| 5 | Non-owner cancel returns 404 rather than 403 (AMB-12)? | 404 |
| 6 | Controlled category list incl. `other` (AMB-13)? | Yes |
| 7 | Past dates rejected on create/update; started events immutable (AMB-08, AMB-10)? | Yes |
| 8 | No `GET /events/{id}`; no separate details page (AMB-16)? | Correct |
| 9 | `sessionStorage` token, 60-minute expiry (AMB-18)? | Yes |
| 10 | Display currency default `INR` (AMB-14)? | `INR` |
| 11 | Assessment receipt time recorded in §1 | **Done:** 2026-12-10 22:14 IST |
| 12 | **Action:** decide how Claude.ai/ChatGPT/Antigravity sessions will be exported into `prompts/` (AMB-25) | Export or share links; else full paste |
| 13 | Admin UI manages upcoming events only (AMB-28)? | Yes |
| 14 | Include optional Playwright smoke test (P3)? | Only if time remains |
| 15 | Attempt optional deployment (P3)? | No, unless everything else is done |

---

## Appendix A — Assessment and JD Requirements Checklist

Extracted from the two source documents; used as the basis for IDs in §25 and the audit in Appendix B.

### A.1 Assessment (authoritative) **[A]**

| ID | Requirement (paraphrased from the assessment) |
|---|---|
| AR-TECH-01 | Backend is one of: Node/TS (Express/NestJS), Python (Django/FastAPI), Ruby (Rails) |
| AR-TECH-02 | RESTful backend API |
| AR-TECH-03 | Connects to a database (e.g. PostgreSQL, MongoDB, SQLite); in-memory is not sufficient |
| AR-TECH-04 | Token-based auth (e.g. JWT) securing certain endpoints |
| AR-AUTH-01 | Users can register |
| AR-AUTH-02 | Users can log in |
| AR-API-01 | `POST /api/auth/register` |
| AR-API-02 | `POST /api/auth/login` |
| AR-API-03 | `POST /api/events` (admin only) |
| AR-API-04 | `GET /api/events` — all upcoming events |
| AR-API-05 | `GET /api/events/search` — by name, venue, category, date range, price range |
| AR-API-06 | `PUT /api/events/:id` (admin only) |
| AR-API-07 | `DELETE /api/events/:id` (admin only) |
| AR-API-08 | `POST /api/events/:id/book` with `{ "tickets": n }`; seats available decrease |
| AR-API-09 | `POST /api/events/:id/add-seats` with `{ "seats": n }` (admin only) |
| AR-API-10 | `GET /api/bookings/me` |
| AR-API-11 | `POST /api/bookings/:id/cancel` (only the booker) |
| AR-EVT-01 | Event has unique ID, event code, name, venue, category, date and time, ticket price, seats available |
| AR-BR-01 | Event code unique; add/update with an existing code rejected with a clear error |
| AR-BR-02 | Tickets: whole number ≥ 1, ≤ seats available; invalid → clear error; seats unchanged |
| AR-BR-03 | Past events cannot be booked |
| AR-BR-04 | Booking stores user, event, tickets, total (price at booking × tickets), booking date/time, status (confirmed/cancelled) |
| AR-BR-05 | Cancel: only owner, only before event starts; marks cancelled; returns seats; no double cancel |
| AR-FE-01 | SPA using HTML5, CSS3, Tailwind, React |
| AR-FE-02 | Registration and login forms |
| AR-FE-03 | Dashboard/homepage of upcoming events |
| AR-FE-04 | Search and filter events |
| AR-FE-05 | "Book" button per event with ticket count choice; disabled if sold out or started |
| AR-FE-06 | "My Bookings" page with "Cancel" on cancellable bookings |
| AR-FE-07 | Admin UI to add, update, delete events and add seats |
| AR-FE-08 | Visually appealing, responsive, great UX |
| AR-PR-01 | Tests first; visible Red-Green-Refactor in history (esp. backend); high, meaningful coverage |
| AR-PR-02 | Clean code, SOLID, meaningful comments and naming |
| AR-PR-03 | Frequent commits with clear, descriptive messages |
| AR-PR-04 | AI co-author trailer on every AI-assisted commit (two empty lines + trailer, exact format) |
| AR-PR-05 | README "My AI Usage": tools, how used, reflection |
| AR-PR-06 | Be prepared to discuss AI usage in the interview |
| AR-DL-01 | Public Git repo link **or** Git bundle |
| AR-DL-02 | README: project explanation, backend + frontend setup, screenshots, "My AI Usage" |
| AR-DL-03 | Test report of the test-suite results |
| AR-DL-04 | `prompts/` folder at root: every session, exactly as exported (or public share links); no summarising/editing/converting; redact only credentials, personal info, local paths; paste + name the tool if no export |
| AR-DL-05 | *(Optional)* deployed application link |
| AR-DL-06 | Fresh repository; first commit after receiving the assessment; no reuse of earlier Incubyte kata repos |
| AR-DL-07 | No plagiarism / copied code |
| AR-DL-08 | Bundle procedure: commit all; `git bundle create <your-full-name>.bundle --all`; `git bundle verify`; upload |

### A.2 Job description (context only) **[J]**

| ID | Expectation | Where reflected |
|---|---|---|
| JD-01 | Tests first, TDD and XP practices | §19, §20 |
| JD-02 | Clean, self-explanatory code; quality with pragmatism | §13, §5.3 (scope control) |
| JD-03 | AI tools used within a disciplined TDD workflow | §21 |
| JD-04 | Frequent, small releases | §20.4–20.5 (small commits, milestone tags) |
| JD-05 | Full-stack ownership incl. DevOps pipelines | §22 |
| JD-06 | User stories and technical documentation | §7, whole SRS |
| JD-07 | Extreme ownership (understand and defend your work) | BO-9, §21.3 |

*Technologies named in the JD (Java, Rails, Bootstrap, Angular) are not adopted (AMB-27).*

---

## Appendix B — Quality Audit

### B.1 Source-to-requirement audit

| Source ID | Covered in | Implementation path | Verification path | Status |
|---|---|---|---|---|
| AR-TECH-01 | §8.2, DEC-001 | FastAPI app | — (decision) | ✔ |
| AR-TECH-02 | §16 | Routers | Integration tests | ✔ |
| AR-TECH-03 | §8.3, §15, §22.2 | PostgreSQL + Alembic | TC-DB-*, CI | ✔ |
| AR-TECH-04 | FR-AUTH-003/004, §17 | JWT dependency | TC-AUTH-007…017 | ✔ |
| AR-AUTH-01/02, AR-API-01/02 | FR-AUTH-001/002, §16.4 #1–2 | auth module | TC-AUTH-001…009 | ✔ |
| AR-API-03 | FR-EVENT-001, §16.4 #3 | events module | TC-EVENT-001…011 | ✔ |
| AR-API-04 | FR-EVENT-003, #4 | events module | TC-EVENT-012…015 | ✔ |
| AR-API-05 | FR-EVENT-004, #5 | events repository | TC-EVENT-016…025 | ✔ |
| AR-API-06 | FR-EVENT-005, #6 | events service | TC-EVENT-026…032 | ✔ |
| AR-API-07 | FR-EVENT-006, #7 | events service + FK | TC-EVENT-033…037 | ✔ |
| AR-API-08 | FR-BOOK-001…004, 008, #8 | bookings service | TC-BOOK-001…014, TC-CONC-* | ✔ |
| AR-API-09 | FR-ADMIN-001, #9 | events service | TC-ADMIN-001…005 | ✔ |
| AR-API-10 | FR-BOOK-005, #10 | bookings repository | TC-BOOK-015…019 | ✔ |
| AR-API-11 | FR-BOOK-006/007, #11 | bookings service | TC-CANCEL-* | ✔ |
| AR-EVT-01 | FR-EVENT-007, §15.2 | `events` table | TC-EVENT-005…010, TC-DB-* | ✔ |
| AR-BR-01 | FR-EVENT-002, BR-EVT-01 | `UNIQUE` + mapping | TC-EVENT-003/004/027 | ✔ |
| AR-BR-02 | FR-BOOK-002, BR-BOOK-01…03 | Pydantic + conditional `UPDATE` | TC-BOOK-004…007 | ✔ |
| AR-BR-03 | FR-BOOK-003, BR-BOOK-04 | `starts_at > now` in SQL | TC-BOOK-008/009 | ✔ |
| AR-BR-04 | FR-BOOK-004, §15.3 | `bookings` table | TC-BOOK-001…003, TC-DB-005/006 | ✔ |
| AR-BR-05 | FR-BOOK-006/007, §12.5.4 | claim + restore | TC-CANCEL-*, TC-CONC-005 | ✔ |
| AR-FE-01 | §8.4, §14 | Vite + React + TS + Tailwind | CI build | ✔ |
| AR-FE-02 | FR-UI-001/002 | pages | TC-FE-001…006 | ✔ |
| AR-FE-03 | FR-UI-004 | Dashboard | TC-FE-012…015 | ✔ |
| AR-FE-04 | FR-UI-005 | EventFilters | TC-FE-016…018 | ✔ |
| AR-FE-05 | FR-UI-006/007 | BookingDialog, EventCard | TC-FE-020…028 | ✔ |
| AR-FE-06 | FR-UI-008/009 | MyBookings | TC-FE-029…033 | ✔ |
| AR-FE-07 | FR-UI-010…013 | Admin page | TC-FE-034…039 | ✔ |
| AR-FE-08 | FR-UI-014…016, §14.8 | Tailwind responsive design | Manual checklist, screenshots | ✔ |
| AR-PR-01 | §19, §20.2, §20.5 | workflow | Git history, CI, report | ✔ |
| AR-PR-02 | §13, NFR-MNT-* | layering, SOLID | lint, review | ✔ |
| AR-PR-03 | §20 | conventions | `git log` | ✔ |
| AR-PR-04 | §20.3 | trailer procedure | log audit (§26) | ✔ |
| AR-PR-05 | §21.2 | README section | checklist | ✔ |
| AR-PR-06 | BO-9, §21.3, §26 | — | mock interview | ✔ |
| AR-DL-01…08 | §26 | — | checklist | ✔ |

### B.2 Audit checklist

| Check | Result |
|---|---|
| Every mandatory assessment requirement has a requirement ID, implementation path and verification path | ✔ (B.1, §25) |
| All 11 endpoints present with assessment paths/methods (only `/api` prefix and one labelled operational health route added) | ✔ §16.3 |
| All business rules represented | ✔ §10 |
| All frontend requirements covered | ✔ §9.6, §14 |
| Persistent database addressed; in-memory forbidden | ✔ §8.3, §15 |
| Concurrent booking safety specified with a concrete PostgreSQL strategy | ✔ §12.5 |
| Cancellation integrity specified | ✔ §12.5.4 |
| Authentication and authorization specified | ✔ §9.2, §17 |
| TDD demonstrable through workflow, commit convention and CI | ✔ §19, §20 |
| AI usage and Git requirements included | ✔ §20.3, §21 |
| Every deliverable and submission instruction (incl. bundle commands, fresh repo, plagiarism) listed | ✔ §26 |
| No unsupported requirement presented as mandatory (non-assessment items are tagged [R]/[S]) | ✔ §8.4, §23.3 |
| No technology outside permitted choices introduced silently | ✔ §8; frontend extras tagged recommendation |
| Internally consistent (IDs, error codes, status codes, field names) | ✔ checked at drafting; re-check when the SRS is edited |

### B.3 Honest limits of this audit
The audit was performed by the drafting AI against the two source files re-read at the end of drafting. It is a completeness check, not a substitute for the author's own read-through. Deliberate deviations from literal assessment wording are limited to the [S] items in §23.3, each flagged for approval. Several design choices (e.g. 404 for non-owner cancel, paginated envelopes, controlled categories) are judgment calls a reviewer could reasonably make differently.

*End of document.*
