# Antigravity Execution Playbook — Event Ticket Booking System

How to drive Antigravity through the SRS **one small, test-first step at a time**, so that (a) the code is correct, (b) the Git history shows genuine Red-Green-Refactor, (c) every AI session and trailer is documented as the assessment requires, and (d) you understand what was built.

You commit. The agent never does. That is what keeps the trailers, the history and your understanding honest.

---

## 0. How the prompts are designed (prompt-engineering principles used)

| Principle | How it shows up |
|---|---|
| **One task per prompt** | Every prompt is a single stage (RED, GREEN or REFACTOR) of a single slice |
| **Ground in sources, by ID** | Prompts point to files and SRS IDs (`FR-AUTH-001`, `TC-AUTH-003`), so nothing is invented |
| **Explicit role and audience** | Senior engineer + TDD coach, explaining to a learner |
| **Stage gates and stop conditions** | "Write tests only… then STOP." You verify the red before GREEN is allowed |
| **Constraints stated positively and negatively** | What to do *and* what not to do (no commits, no new deps, no extra endpoints) |
| **Verification built in** | The agent must run the tests and paste real output |
| **Fixed output format** | Same report every time, easy to review and to archive in `prompts/` |
| **Ask, don't guess** | Conflicts and gaps must be raised, not silently resolved |
| **Pre-approved scope** | Each step lists allowed dependencies, so it does not stall or sprawl |

---

## 1. Target repository structure

Folders are created **when a test first needs them**, not all at once. Only what exists at the end of Step 0 is listed as "now".

```text
kata/                                  ← repository root
├─ AGENTS.md                           ← NOW. Agent rules (file provided alongside this playbook)
├─ README.md                           ← NOW (stub). Completed in Step 17
├─ .gitignore                          ← NOW (add lines in §3)
├─ .editorconfig                       ← optional
├─ compose.yaml                        ← exists. PostgreSQL 17
├─ .env                                ← exists, git-ignored. Used by Docker Compose
├─ .reference/                         ← NOW, **git-ignored**. Assessment + JD (agent reads, never committed)
│   ├─ Event_Ticket_Booking_System_Incubyte_Assessment.md
│   └─ Software_Craftsperson_Apprentice_Job_Description_.md
├─ docs/
│   ├─ SRS.md                          ← NOW. The specification
│   ├─ TEST_REPORT.md                  ← Step 17 (generated from real runs)
│   └─ screenshots/                    ← Step 16 (you take them)
├─ prompts/                            ← NOW. Unedited AI session exports (see §4)
├─ docker/postgres/init-test-db.sql    ← NOW. `CREATE DATABASE event_booking_test;`
├─ backend/
│   ├─ pyproject.toml                  ← NOW (pytest config)
│   ├─ requirements.txt                ← moved here (runtime deps)
│   ├─ requirements-dev.txt            ← later (pytest, httpx, pytest-cov, ruff)
│   ├─ .env                            ← git-ignored, app settings
│   ├─ .env.example                    ← committed, placeholders only
│   ├─ app/
│   │   ├─ __init__.py  main.py        ← exist
│   │   ├─ core/        config.py database.py security.py clock.py errors.py logging.py   (Steps 2–5)
│   │   ├─ auth/        router.py schemas.py service.py dependencies.py                   (Step 5)
│   │   ├─ users/       models.py repository.py                                           (Steps 4–5)
│   │   ├─ events/      router.py schemas.py service.py repository.py models.py rules.py  (Steps 4, 6–7)
│   │   ├─ bookings/    router.py schemas.py service.py repository.py models.py rules.py (Steps 4, 8–9)
│   │   └─ health/      router.py                                                         (Step 4b)
│   ├─ migrations/     (Alembic)                                                          (Step 4)
│   ├─ scripts/        create_admin.py seed_demo.py                                       (Step 5d, 16)
│   └─ tests/
│       ├─ conftest.py factories.py
│       ├─ unit/  db/  integration/  concurrency/
├─ frontend/                           ← Step F0 (Vite + React + TS + Tailwind + Vitest)
└─ .github/workflows/ci.yml            ← Tier 2 (only after Tier 1 is done)
```

What goes where, in one line each:
- **Assessment and JD** → `.reference/` (git-ignored, so you do not republish the assessment text; the agent can still read them).
- **SRS** → `docs/SRS.md` (committed; it is part of your engineering record).
- **AI chat exports** → `prompts/`, unedited, one file per session.
- **Agent rules** → `AGENTS.md` at the root. Also paste it into Antigravity's workspace rules if that setting exists; the kickoff prompt repeats the key rules, so you are covered either way.

---

## 2. Time plan (to the Sunday 10 PM IST deadline)

Use the tiers from SRS §20.7. **Tier 1 is non-negotiable; do not start Tier 2/3 until Tier 1 is done and verified.** Durations are estimates; the order matters more than the numbers.

| Block | Steps | Est. | Tier |
|---|---|---|---|
| A. Setup | 0, 1 | 1.5 h | 1 |
| B. Backend foundations | 2, 3, 4, 4b, 4c | 3.5 h | 1 |
| C. Auth | 5a–5d | 3 h | 1 |
| D. Events | 6a–6f, 7a–7b | 4 h | 1 |
| E. Booking | 8a–8c, 9a–9c | 3.5 h | 1 |
| F. Concurrency | 10 (TC-CONC-001…005) | 1.5 h | 1 |
| G. Backend checkpoint | 11 | 0.5 h | 1 |
| H. Frontend | F0–F7 | 9 h | 1 |
| I. Smoke test, polish, screenshots, docs, submission | 12, 16–19 | 4 h | 1 |
| J. Buffer | — | 3 h | — |
| K. CI, remaining tests, negative control, a11y polish | 13, 14, F8 | as time allows | 2 |

Rough total ≈ 30 h. **Aim to submit by Sunday afternoon**, leaving the evening as safety margin. If you fall behind, cut Tier 2 items and note them under "Known limitations" in the README.

### 2b. Compressed plan (use this one if you have under ~24 productive hours left)
The slices in §5 are small so you can learn from them. When time is short, keep the same discipline (failing test first, you run it, you commit, then code) but make each RED/GREEN pair cover a whole endpoint:

| Do this | Instead of |
|---|---|
| Step 2 (finish it), then Step 4 (schema), 4b (health), 4c (CORS and 500 handler). The clock and the error envelope are built inside the first slices that need them | Steps 3, 4b, 4c as separate stages |
| 5a register (+ error envelope), 5b login + JWT, 5c guards | 5a–5d (move `create_admin` to Step 16) |
| 6a create + validation + duplicate code (one pair), 6b update + delete (one pair), 6c add-seats | 6a–6f |
| 7: list + search (one pair) | 7a, 7b |
| 8a booking happy path + snapshot, 8b rejections + rollback | 8a–8c |
| 9a my bookings, 9b cancel (all rules), 9d OpenAPI examples | 9a–9c |
| 10: TC-CONC-001…005 | — |
| F0+F1 scaffold and API client, F2 auth, F3+F4 dashboard and filters, F5 booking, F6 my bookings, F7 admin | F0–F8 |

Skip REFACTOR commits unless something is genuinely messy; do not invent them. **Never skip:** test before code, you running each red, the trailers, saving each session to `prompts/`, the concurrency tests, Step 12 (smoke test), the README, and your own "My AI Usage" text.

Checkpoints: **Saturday:** backend finished through Step 9 and the concurrency tests. **Sunday morning:** frontend through F7. **Sunday midday:** Step 12, screenshots, README, test report. **Submit by about 6 PM** and keep the rest as buffer.

---

## 3. Step 0 — Housekeeping (you, ~30 min, no agent)

Run from the repo root in PowerShell.

**3.1 Folders and moves**
```powershell
New-Item -ItemType Directory -Force backend, docs, prompts, docker\postgres, .reference | Out-Null
git mv app backend/app
git mv tests backend/tests
git mv requirements.txt backend/requirements.txt
```
Copy the two source files into `.reference\` and the SRS into `docs\SRS.md`; copy `AGENTS.md` to the root.

**3.2 Append to `.gitignore`**
```text
.reference/
reports/
.env
.venv/
__pycache__/
.pytest_cache/
.coverage
htmlcov/
node_modules/
dist/
```

**3.3 `backend/pyproject.toml`**
```toml
[tool.pytest.ini_options]
testpaths = ["tests"]
pythonpath = ["."]
```
From now on run backend commands from `backend\`:
```powershell
cd backend
..\.venv\Scripts\Activate.ps1
python -m pytest -v        # the existing /health test must still pass
```

**3.4 Test database (so tests never touch your dev data)**
```powershell
# replace `db` with your service name from compose.yaml
docker compose exec db psql -U event_admin -d event_booking -c "CREATE DATABASE event_booking_test;"
```
Also create `docker/postgres/init-test-db.sql` containing `CREATE DATABASE event_booking_test;` and mount it as shown in SRS §22.2 (for fresh volumes).

**3.5 `backend/.env.example` (commit) and `backend/.env` (do not commit)**
```text
ENVIRONMENT=dev
DATABASE_URL=postgresql+psycopg://event_admin:CHANGE_ME@localhost:5432/event_booking
TEST_DATABASE_URL=postgresql+psycopg://event_admin:CHANGE_ME@localhost:5432/event_booking_test
JWT_SECRET=CHANGE_ME_TO_A_RANDOM_STRING_OF_AT_LEAST_32_CHARACTERS
ACCESS_TOKEN_EXPIRE_MINUTES=60
CORS_ALLOWED_ORIGINS=http://localhost:5173
```
Copy it to `backend\.env` and fill in your real password and a random secret.

**3.6 The commit helper (paste into your PowerShell session each time, or into your `$PROFILE`)**

Git collapses repeated blank lines by default. The assessment says *two empty lines* before the trailer, so this helper uses `--cleanup=verbatim`:
```powershell
function Commit-AI {
    param(
        [Parameter(Mandatory)][string]$Subject,
        [string]$Body = "",
        [string[]]$Tool = @("Antigravity")
    )
    $head = $Subject
    if ($Body) { $head += "`n`n$Body" }
    $trailers = ($Tool | ForEach-Object { "Co-authored-by: $_ <AI@users.noreply.github.com>" }) -join "`n"
    $msg = "$head`n`n`n$trailers`n"
    $file = Join-Path $env:TEMP "commitmsg.txt"
    [System.IO.File]::WriteAllText($file, $msg, (New-Object System.Text.UTF8Encoding $false))
    git commit --cleanup=verbatim -F $file
    Remove-Item $file
}
```
Usage (always `git status` first, and add explicit paths). **The paths below assume your prompt is in the repo root. If your prompt shows `...\kata\backend>`, drop the leading `backend/` (for example `git add tests/unit/test_config.py`), or run `cd ..` first.**
```powershell
git add backend/tests/integration/test_register.py
Commit-AI -Subject "test(auth): reject duplicate email on register" -Body "Red: second POST /api/auth/register returned 201 (expected 409)."
git log -1 --format=%B        # verify: two blank lines, then Co-authored-by
```
- Use `-Tool "ChatGPT"` or `-Tool "Antigravity","ChatGPT"` to name whichever AI actually helped. A commit with **no** AI help uses plain `git commit -m "…"` and **no** trailer.
- Housekeeping commit for this step: `Commit-AI -Subject "chore: restructure into backend/, add docs and agent rules" -Tool "ChatGPT","Claude"` (name only the tools that actually helped).

**3.7 `prompts/` habit.** After **every** agent session, export or copy the whole conversation into `prompts/` unedited, e.g. `prompts/2026-12-11_antigravity_step-02a-red.md`. Also add the ChatGPT, Claude (the SRS chats) and Gemini sessions you already had. Redact only credentials, personal data and local paths. If a tool has no export, paste the full conversation and name the tool in the file.

**3.8 Verify the environment before Step 2 (10 min; skipping this wasted time once already)**
```powershell
docker compose up -d
docker ps                                   # the postgres:17 container should say (healthy)
Get-NetTCPConnection -LocalPort 5432 -State Listen | ForEach-Object { Get-Process -Id $_.OwningProcess } | Select-Object Id, ProcessName
```
- Only **one** PostgreSQL may own port 5432. If a native Windows `postgres` process answers, stop that service (`Get-Service *postgres*`, then `Stop-Service <name>` in an Administrator PowerShell) so the Docker one is used.
- The password in `backend/.env` (both URLs) must equal the container's password. Use letters and digits only, because characters like `@ # / : %` break URLs.
- Both `event_booking` and `event_booking_test` must exist: `docker compose exec db psql -U event_admin -l`.
- **Back up your work:** `git remote -v`, `git branch -vv`; if the upstream is gone, `git push -u origin main` (no force). Push at the end of every step.

---

## 4. Prompt toolkit (copy, fill the `{{…}}` fields)

### 4.1 P-KICKOFF — use once (Step 1)

```text
<role>
You are my pair-programming partner: a senior Python/FastAPI engineer and TDD coach. I am a student completing a timed hiring assessment and I want to understand everything we build. Explain in plain, beginner-friendly language.
</role>

<sources_of_truth priority="highest first">
1. .reference/Event_Ticket_Booking_System_Incubyte_Assessment.md  (the assessment)
2. docs/SRS.md  (our specification; IDs FR-*, BR-*, INV-*, TC-*, AMB-*, DEC-*)
3. .reference/Software_Craftsperson_Apprentice_Job_Description_.md  (context only)
4. AGENTS.md  (working rules)
If they conflict, the assessment wins. Tell me instead of guessing.
</sources_of_truth>

<task>
Orientation only. Do NOT create or edit any file. Only read-only commands are allowed (directory listing, git status, git log -3, python --version).
1. Read all four files completely.
2. Reply with:
   a) What we are building, in at most 12 bullets, naming the rules most likely to be implemented wrongly (cite IDs).
   b) The 8 hardest or most error-prone requirements in the SRS and why.
   c) Any contradiction or gap between the SRS and the assessment.
   d) The TDD stage-gate workflow from AGENTS.md in 5 lines, in your own words.
   e) The current repository state as you observe it.
   f) At most 5 questions for me.
</task>

<constraints>
- No code, no installs, no commits.
- Do not summarise from memory: read the files.
</constraints>
```
**Your gate:** check (c) and (f). If it found something real, decide before Step 2. If an answer looks wrong, point it to the SRS section and ask again.

### 4.2 T-RED — failing tests only

```text
<role>Senior Python/FastAPI engineer and TDD coach, explaining to a learner.</role>

<context>
Read AGENTS.md first. Then read these SRS parts: {{SRS_SECTIONS}}.
Assessment rules relevant here: {{ASSESSMENT_RULE}}.
Already built and committed: {{WHAT_EXISTS}}.
</context>

<task>
STAGE: RED. Slice: {{SLICE_NAME}}.
Write failing tests for {{TC_IDS}} in {{TEST_FILE}}.
{{EXTRA}}
</task>

<constraints>
- Tests only (plus fixtures/factories they strictly need). NO production code.
- One coherent behaviour group; one assertion focus per test; test names describe behaviour.
- Put requirement IDs in each test's docstring or comment.
- Use the fixtures and real PostgreSQL described in SRS §19.3. No mocks for the database.
- Dependencies pre-approved for this step: {{DEPS}}. Ask before anything else.
</constraints>

<verify>
Run: python -m pytest {{TEST_FILE}} -v   (from backend/, venv active).
Show the full failing output. For each failing test explain why it fails and confirm the reason is "behaviour missing", not a bug in the test.
</verify>

<output>Use the report format in AGENTS.md.</output>

<stop>STOP after reporting. Do not implement anything.</stop>
```
**Your gate (do this yourself):** run the same command; read the failure; ask yourself "does it fail for the right reason?" Then commit the RED:
```powershell
git add <test files>
Commit-AI -Subject "test({{scope}}): {{behaviour}}" -Body "Red: <what you actually observed>"
```

### 4.3 T-GREEN — minimum implementation

```text
<context>
The RED tests for slice "{{SLICE_NAME}}" are committed and I confirmed they fail for the right reason: {{OBSERVED_FAILURE}}.
</context>

<task>
STAGE: GREEN. Write the minimum production code that makes exactly those tests pass.
Follow SRS §13 layering and, where relevant, {{DESIGN_REFS}}.
{{EXTRA}}
</task>

<constraints>
- Do not add behaviour that no test covers. Do not touch the tests, except to report a genuine test bug (explain it first).
- No new dependencies beyond: {{DEPS}}.
- Small functions, type hints, docstrings on public functions, comments explain why.
</constraints>

<verify>
Run the new tests, then the entire suite (python -m pytest -v). Show both outputs.
</verify>

<output>AGENTS.md report format. Include a beginner-level walkthrough of the code you wrote.</output>
<stop>STOP after reporting. Do not refactor yet.</stop>
```
**Your gate:** run the suite yourself; read the diff until you can explain it. Commit:
```powershell
git add <files>
Commit-AI -Subject "feat({{scope}}): {{behaviour}}" -Body "Green: <tests now passing>"
```

### 4.4 T-REFACTOR — cleanup with tests green

```text
<task>
STAGE: REFACTOR for slice "{{SLICE_NAME}}". No behaviour change.
1. Review the new code and tests for: duplication, unclear names, long functions, layering violations (SRS §13), missing docstrings or why-comments, naming consistency.
2. List at most 5 proposed improvements with one line of reasoning each. Do NOT apply anything yet. Stop and wait for my instruction ("apply 1 and 3").
</task>
```
After you approve: ask it to apply the chosen items, run the full suite and `ruff check`, show output. Commit as `refactor({{scope}}): …`. Skip the refactor step if there is nothing worth doing; do not invent one.

### 4.5 T-CHECK — requirement audit (use at Steps 6, 9, 11 and before submission)

```text
<task>
Read-only audit. Compare the code and tests in backend/ with docs/SRS.md sections {{SRS_SECTIONS}} and the assessment's business rules.
List: (1) every requirement ID in scope with the test that proves it, (2) requirements with no test, (3) behaviour in the code that no requirement asks for, (4) deviations from SRS error codes, status codes or paths.
Do not change any file.
</task>
```

### 4.6 What to say when the agent misbehaves

| Problem | Reply |
|---|---|
| It wrote production code during RED | "Stop. RED means tests only. Revert the production code, show me only the failing tests." |
| It tried to commit or push | "Do not run git add/commit/push. I do that. Propose a message only." |
| It added a feature/endpoint/dependency | "That is outside the SRS. Remove it and tell me which SRS ID you thought required it." |
| It claims tests pass without output | "Run them now and paste the real output." |
| It changed a test to make it pass | "Revert that. Explain why you think the test is wrong, citing the SRS ID, and wait." |
| You do not understand something | "Explain the last change step by step, assuming I know basic Python only." |

---

## 5. Backend steps (each slice = RED → you verify/commit → GREEN → you verify/commit → optional REFACTOR)

**Dependency hygiene (every step):** whenever a step installs or removes a package, update `backend/requirements.txt` in the same commit (`pip freeze > requirements.txt` is fine) so a fresh clone can run the tests. Replace `passlib`, `bcrypt` and `python-jose` with `argon2-cffi` and `PyJWT` in slices 5a and 5b.

Branching (optional but recommended): `git switch -c feat/step-05-auth`; when the step is green, `git switch main; git merge --no-ff feat/step-05-auth`. If short of time, commit straight to `main`: the red→green order in the log is what matters. **Never squash.**

### Step 1 — Orientation
Run **P-KICKOFF**. No commit. Save the session to `prompts/`.

### Step 2 — Settings and database connection
| Field | Value |
|---|---|
| SRS_SECTIONS | §13.4 (configuration), §15 intro, §19.3 (test infrastructure) |
| TC_IDS | TC-SEC-004; plus a connectivity test (connect to `TEST_DATABASE_URL`, run `SELECT 1`) |
| TEST_FILE | `tests/unit/test_config.py`, `tests/db/test_connection.py` |
| DEPS | `sqlalchemy`, `psycopg[binary]`, `pydantic-settings`, `pytest` and `httpx` (already installed) |
| EXTRA (RED) | "Settings load from environment and from `backend/.env`. `JWT_SECRET` is required and ≥ 32 chars when `ENVIRONMENT` is not `dev`/`test`. Add a guard test: the test database URL must end with `_test`, otherwise tests refuse to run." |
| DESIGN_REFS (GREEN) | SRS §13.4, DEC-003 (synchronous SQLAlchemy 2.x) |
| Commits | `test(core): …` → `feat(core): settings and database engine` |

### Step 3 — Clock and error envelope
| Field | Value |
|---|---|
| SRS_SECTIONS | §12.4 (time), §13.5 (error design), §16.1 (envelope), §18 |
| TC_IDS | TC-SEC-005 (404, 405, 422 shapes), clock unit tests |
| TEST_FILE | `tests/unit/test_clock.py`, `tests/integration/test_error_envelope.py` |
| DEPS | none |
| EXTRA | "Introduce `create_app()` while keeping the existing `/health` test passing. Add `X-Request-ID` echo. Unknown route → `NOT_FOUND` envelope; wrong method → `METHOD_NOT_ALLOWED`; validation failure → `VALIDATION_ERROR` with `details[{field,message}]`." |
| Commits | RED then GREEN |

### Step 4 — Schema, models and Alembic migration (special)
| Field | Value |
|---|---|
| SRS_SECTIONS | §15 (all), §10.4 (INV-1…6), §19.3 |
| TC_IDS | TC-DB-001…008, TC-ADMIN-007 |
| TEST_FILE | `tests/db/test_constraints.py`, `tests/db/test_migrations.py`, `tests/conftest.py` |
| DEPS | `alembic` |

**EXTRA for RED:**
```text
Create tests/conftest.py with: a session-scoped fixture that refuses to run unless the database name ends in "_test", then runs `alembic upgrade head` against it; and a function-scoped fixture that TRUNCATEs users, events, bookings (RESTART IDENTITY CASCADE). Then write the constraint tests: each INSERT that violates a rule must raise IntegrityError naming the constraint listed in SRS §15 (seats negative, seats > capacity, capacity range, duplicate event_code, tickets < 1, total ≠ unit × tickets, bad status, cancelled_at/status mismatch, FK RESTRICT on event delete). Also a migration test: up → down → up works.
```
**EXTRA for GREEN:**
```text
Create SQLAlchemy models (users, events, bookings) and a HAND-WRITTEN Alembic migration 0001 with every constraint, index and naming-convention name from SRS §15. Do NOT rely on autogenerate for CHECK constraints (it misses them). Do not seed any user or credentials. Use NUMERIC for money and TIMESTAMPTZ for times.
```
Commits: `test(db): constraints and migration`, `feat(db): schema and migration 0001`.

### Step 4b — Health endpoint with DB check
| Field | Value |
|---|---|
| SRS_SECTIONS | §16.4 (Health), NFR-OBS-02 |
| TC_IDS | TC-SEC-008 |
| EXTRA | "Change `/health` to `GET /api/health`, returning 200 `{status: ok}` after `SELECT 1`, and 503 `SERVICE_UNAVAILABLE` envelope if the DB is unreachable. Update the existing health test deliberately and say so in the commit body: this is a planned change, not a failing-test cover-up." |

### Step 4c — Error handling, CORS and security basics (needed before the frontend)
| Field | Value |
|---|---|
| SRS_SECTIONS | §17.1 SEC-10, SEC-11, §18.2 |
| TC_IDS | TC-SEC-002 (unhandled error → generic 500 envelope, logged), TC-SEC-003 (CORS) |
| DEPS | none |
| EXTRA | "CORS allow-list comes from `CORS_ALLOWED_ORIGINS` (never `*`), methods GET/POST/PUT/DELETE/OPTIONS, headers Authorization and Content-Type. A catch-all handler returns `INTERNAL_ERROR` with no stack trace and logs the exception with the request id." |
| Later security tests | TC-SEC-001 with Step 7 (search), TC-SEC-006 with Step 5, TC-SEC-007 (no secrets in logs) with Step 8 |

### Step 5 — Authentication (four slices)
| Slice | SRS_SECTIONS | TC_IDS | DEPS | Notes |
|---|---|---|---|---|
| 5a Register + password hashing | FR-AUTH-001, §17 SEC-01, §16.4 #1 | TC-AUTH-001…006, 019, 020 | `argon2-cffi`, `email-validator` | Reject `role` via `extra="forbid"`; normalise email; no hash in responses |
| 5b Login + JWT | FR-AUTH-002, SEC-02/03/12 | TC-AUTH-007…009, 018, 021 | `PyJWT` | Same 401 body for unknown email and wrong password; dummy hash verification; inject the clock for expiry |
| 5c Current user + admin guard | FR-AUTH-003/004, §12.3, §12.8 | TC-AUTH-010…017 | none | Do NOT add production endpoints just to test this. In tests, build a small app with two probe routes using the real dependencies. Include the ordering tests (401 before 422, 403 before 422) |
| 5d `create_admin` script | FR-ADMIN-003 | TC-ADMIN-006 | none | Password from prompt or `ADMIN_PASSWORD` env var, never a CLI argument; idempotent |

Run **T-CHECK** at the end of Step 5 for FR-AUTH.

### Step 6 — Events, admin side (six slices)
| Slice | SRS_SECTIONS | TC_IDS | Notes |
|---|---|---|---|
| 6a Create (happy path, shape, authz) | FR-EVENT-001/007, §16.4 #3 | TC-EVENT-001, 002, 011 | Create takes `capacity`; `seats_available` is response-only. Code normalised to upper case |
| 6b Create validation | FR-EVENT-007 | TC-EVENT-005…010 | Table-driven (`pytest.mark.parametrize`). Strict integer capacity; decimal price ≤ 2 places; tz-aware future `starts_at` |
| 6c Duplicate code | FR-EVENT-002 | TC-EVENT-003, 004 | Rely on the DB `UNIQUE` constraint and map the violation by constraint name to 409. No check-then-insert |
| 6d Update | FR-EVENT-005 | TC-EVENT-026…032 | `PUT` cannot change inventory (422 for extra fields); started events → 409 |
| 6e Delete | FR-EVENT-006 | TC-EVENT-033…037 | 409 `EVENT_HAS_BOOKINGS` from the FK `RESTRICT` |
| 6f Add seats | FR-ADMIN-001 | TC-ADMIN-001…005 | One atomic `UPDATE` raising both `capacity` and `seats_available` (SRS §12.5.5) |

Run **T-CHECK** at the end of Step 6.

### Step 7 — Events, read side
| Slice | SRS_SECTIONS | TC_IDS | Notes |
|---|---|---|---|
| 7a List upcoming | FR-EVENT-003, §16.1 pagination | TC-EVENT-012…015 | Envelope `{items,page,page_size,total}`; `starts_at ASC, id ASC`; `starts_at == now` excluded |
| 7b Search | FR-EVENT-004, §16.4 #5 | TC-EVENT-016…025 | `/events/search` declared before `/events/{id}` routes; escape `%`, `_`, `\` in `ILIKE`; tz-aware dates; AND semantics |

### Step 8 — Booking (the heart of the project; go slowly)
| Slice | SRS_SECTIONS | TC_IDS | Notes |
|---|---|---|---|
| 8a Happy path + snapshot | FR-BOOK-001/004, §12.5.2, BR-BOOK-05…08 | TC-BOOK-001…003, 012, 014 | **Must** use the single conditional `UPDATE … RETURNING ticket_price` then `INSERT`, one transaction (SRS §12.5.2). Money as `Decimal` |
| 8b Rejections | FR-BOOK-002/003 | TC-BOOK-004…011 | `StrictInt` for `tickets` (rejects `2.0`, `"2"`, `true`); error precedence 404 → started 409 → insufficient 409; seats unchanged on every failure |
| 8c Rollback | NFR-REL-01, BR-BOOK-08 | TC-BOOK-013 | Force a failure after the reservation (e.g. monkeypatch the booking insert) and assert seats are restored |

Prompt reminder for 8a GREEN (append to EXTRA):
```text
Do NOT implement this as "SELECT seats, check in Python, then UPDATE". That is the race condition the whole kata is testing. Follow SRS §12.5.2 literally and explain to me why READ COMMITTED plus a conditional UPDATE prevents overselling.
```
Run **T-CHECK** at the end of Step 8.

### Step 9 — My bookings and cancellation
| Slice | SRS_SECTIONS | TC_IDS | Notes |
|---|---|---|---|
| 9a My bookings | FR-BOOK-005, §16.2 Booking | TC-BOOK-015…019 | Scope by the token's user id; `can_cancel` computed server-side; newest first |
| 9b Cancel: owner, restore, double-cancel | FR-BOOK-006/007, §12.5.4 | TC-CANCEL-001…004, 007, 008, 010, 011 | Claim with `UPDATE … WHERE status='confirmed' AND user_id=… AND event not started`, then restore seats, one transaction. Non-owner → 404 |
| 9c Cancel: time boundary + rollback | BR-CAN-02, BR-CAN-06 | TC-CANCEL-005, 006, 009 | Exactly-at-start is rejected |

### Step 9d — OpenAPI examples (small; makes the README quick reference easy)
Add `json_schema_extra` examples to all 11 request models so `/docs` shows working payloads (create-event shows `capacity`). One parametrised test: `GET /openapi.json` contains an example for every request body. RED then GREEN, one pair.

### Step 10 — Concurrency (special; Tier 1 = TC-CONC-001…005)
| Field | Value |
|---|---|
| SRS_SECTIONS | §12.5 (all), §19.3 concurrency mechanics |
| TC_IDS | TC-CONC-001, 002, 003, 004, 005 (then 006…009 if time) |
| TEST_FILE | `tests/concurrency/test_booking_concurrency.py`, `tests/concurrency/test_cancel_concurrency.py` |
| DEPS | none |

**EXTRA for RED:**
```text
Write the concurrency tests from SRS §19.4 (TC-CONC-001…005). Use threads with independent SQLAlchemy sessions and a threading.Barrier so requests start together; give every future a timeout so a deadlock fails instead of hanging. After EVERY test assert INV-1 and INV-2 with SQL: capacity == seats_available + sum(tickets of confirmed bookings), and 0 <= seats_available <= capacity. TC-CONC-002 must be deterministic: session A reserves but does not commit; booking B runs in a thread and blocks; then A commits; B must fail with INSUFFICIENT_SEATS.
```
These tests may **pass immediately** if Step 8 was done right. That is acceptable, but do not claim a "red" you did not observe. Instead run the **negative control** (Tier 2, 20 min): on a throwaway branch, temporarily replace the conditional `UPDATE` with read-check-write, confirm TC-CONC-001/003 fail, then discard the branch and note the result in the README. Do not commit the naive version.

### Step 11 — Backend checkpoint
1. Run **T-CHECK** for the whole backend against SRS §9–§10, §16.
2. `python -m pytest --cov=app --cov-branch -q` — read the coverage report; find untested branches in `services/`.
3. `ruff check .` and `ruff format --check .` (add Ruff to dev requirements if not yet there).
4. Tag: `git tag v0.1-backend`.
5. Split `requirements.txt` / `requirements-dev.txt` if not yet done.
6. Fix gaps with normal RED/GREEN slices.

---

## 6. Frontend steps (same RED → GREEN gates, coarser granularity)

Use **T-RED / T-GREEN** with these changes: role "senior React/TypeScript engineer and TDD coach"; test runner `npx vitest run <file>` from `frontend/`; tests use React Testing Library + user-event, query by role/label (not CSS classes), mock the `api/` module, and use fake timers for time-dependent cases; **the backend contract is SRS §16** — types in `frontend/src/api/types.ts` must match it exactly; no UI library beyond Tailwind; follow SRS §14 (routes, components, states, messages in §14.9, accessibility §14.8).

| Step | Slice | SRS_SECTIONS | TC_IDS | Notes / DEPS |
|---|---|---|---|---|
| F0 | Scaffold | §8.4, §14.3 | one smoke test | Vite + React + TypeScript, Tailwind, React Router, Vitest, RTL, jest-dom, user-event, ESLint, Prettier. Run the scaffold commands, then ask the agent to add the Vitest config and a single smoke test. Commit as `chore(ui): scaffold` |
| F1 | API client, types, helpers | §14.3, §14.10, §16 | TC-FE-041…043 | Bearer header, error envelope → `ApiError`, `NETWORK_ERROR`, 401 callback; local↔UTC date helpers; money helper |
| F2 | Auth: context, guards, Login, Register | FR-UI-001/002/003, §14.2, §14.4 | TC-FE-001…011 | Session in `sessionStorage`; redirect-back after login; admin-link only for admins |
| F3 | Dashboard: cards, states, pagination | FR-UI-004, §14.5 | TC-FE-012…015, 019 | Skeleton / empty / error+retry |
| F4 | Search and filters | FR-UI-005, §14.6 | TC-FE-016…018 | Range checks before any request |
| F5 | Booking: button states + dialog | FR-UI-006/007, §14.7 | TC-FE-020…028 | Fake timers for "Started"; live total from decimal strings; handle 409s per §14.9 |
| F6 | My Bookings + cancel | FR-UI-008/009 | TC-FE-029…033 | Cancel only when `can_cancel`; confirmation dialog |
| F7 | Admin UI | FR-UI-010…013 | TC-FE-034…039 | Shared create/edit form; edit payload excludes inventory; add-seats and delete dialogs |
| F8 | Polish (Tier 2) | §14.8 | TC-FE-040 | Responsive 360 px → desktop, focus management, contrast. Manual checklist |

**Visual design prompt (use once, after F3 works, to get a polished look without scope creep):**
```text
Improve the visual design of the existing pages using only Tailwind utility classes. Constraints: mobile-first, event grid 1/2/3 columns at the breakpoints in SRS §14.8, neutral slate palette with one accent colour, clear price and seats-left typography, visible focus rings, contrast ≥ 4.5:1, status never shown by colour alone. Do NOT add features, libraries, animations beyond subtle transitions, or change behaviour; all existing tests must still pass. Show me before/after screenshots if you can, otherwise describe each change.
```

---

## 7. Verification, documentation and submission steps

### Step 12 — Manual end-to-end smoke test (Tier 1; you, ~45 min)
Run backend and frontend together and walk the whole flow by hand: register → log in → admin creates an event → search/filter → book → see it in My Bookings → cancel → sold-out and "Started" states → admin edit, add seats, delete (blocked when bookings exist) → narrow the browser to phone width. Every bug you find gets a failing test first, then a fix (a normal RED/GREEN pair). This step finds the integration problems that unit tests do not.

### Step 13 — CI workflow (Tier 2)
Prompt: "Create .github/workflows/ci.yml per SRS §22.5: backend job with a postgres:17 service (creating the _test database), ruff, alembic upgrade head, pytest with coverage; frontend job with npm ci, eslint, tsc --noEmit, vitest, vite build. Use a throwaway JWT_SECRET defined in the workflow. Do not add other jobs." Check that it goes green on GitHub.

### Step 14 — Negative control and remaining tests (Tier 2)
Negative control and TC-CONC-006…009 as described in Step 10; remaining TC-FE cases; coverage gaps from Step 11.

### Step 16 — Demo data, admin script and screenshots (you + agent)
Use RED/GREEN for `scripts/create_admin.py` (slice 5d) if you skipped it earlier. Then:
1. Ask the agent (RED/GREEN as usual) for `scripts/seed_demo.py` that creates a few events with varied categories, prices and dates. Create your admin with `python -m scripts.create_admin`.
2. Run the app. Take clear screenshots into `docs/screenshots/`: register, login, dashboard, search with filters, booking dialog, booking success, sold-out event, My Bookings (including a cancelled one), admin events page, create/edit form, add-seats dialog, mobile width view.

### Step 17 — README, test report, My AI Usage
**README prompt (agent drafts structure and factual sections only):**
```text
Draft README.md for this repository using ONLY facts from the repository and docs/SRS.md. Sections: project explanation; features; tech stack; architecture summary (modular monolith, concurrency strategy in 10 lines); setup and run for backend AND frontend on Windows PowerShell (Docker Compose DB, create both databases, migrations, create admin, seed, start servers); how to run all tests; API quick reference with a working example request body for EVERY one of the 11 endpoints (note: create-event takes `capacity`, not `seats_available`); screenshots (links to docs/screenshots/*); known limitations (from SRS §5.3, AMB-28, no rate limiting, any Tier 2 items not done); link to docs/SRS.md and docs/TEST_REPORT.md. Leave a clearly marked placeholder for the "My AI Usage" section. Do not invent features, commands or results; verify every command by running it where possible.
```
**"My AI Usage" — you write this yourself, honestly.** Required by the assessment: (1) which tools you used (ChatGPT, Claude, Gemini, Antigravity, others), (2) how you used each one, with concrete examples, (3) your reflection on how AI changed your workflow. Strong content: what the AI got wrong and how you caught it, what you verified yourself, what you learned, what you would do differently.

**Test report prompt:**
```text
Run the backend suite with coverage and JUnit output (python -m pytest --cov=app --cov-branch --cov-report=term-missing --junitxml=reports/backend-junit.xml) and the frontend suite with coverage (npm run test -- --coverage). Then write docs/TEST_REPORT.md using ONLY the real output: date, commit SHA (git rev-parse --short HEAD), commands, test counts passed/failed/skipped for each suite, coverage percentages, and any known gaps. Paste the final summary lines verbatim in code blocks. Do not estimate or round numbers.
```

### Step 18 — Final verification (you, with T-CHECK)
Run **T-CHECK** across the whole repo, then walk the SRS §26 checklist line by line:
- Fresh-clone test: clone into a temp folder, follow the README exactly, run both test suites.
- `git log --format=%B` — every AI-assisted commit has the trailer after two blank lines; no secrets anywhere (search history for your password and `JWT_SECRET`).
- `git log --reverse --format='%H %ad'` — first commit is after 10 Dec 2026, 22:14 IST.
- `prompts/` contains **every** session: ChatGPT, Claude, Gemini, Antigravity (and any other). Unedited.
- README has a heading titled exactly `My AI Usage`.

### Step 19 — Submit
**Option 1 (GitHub link):** make the repository public; open it in a private browser window to confirm it is visible; submit the link.
**Option 2 (bundle):** commit everything, then from the repo root:
```powershell
git bundle create <your-full-name>.bundle --all
git bundle verify <your-full-name>.bundle      # must report the bundle is okay
```
Upload the `.bundle` at the link in the assessment email. Optional deployment only if everything else is complete.

---

## 8. The routine for every slice (print this)

1. **Prompt:** fill T-RED → paste → read the agent's report.
2. **Verify red yourself** (run the command, read the failure, understand why).
3. **Commit RED** with `Commit-AI` (body quotes the observed failure).
4. **Prompt:** T-GREEN → read the diff until you can explain it.
5. **Run the full suite yourself.**
6. **Commit GREEN.**
7. **Refactor** only if there is something real (T-REFACTOR → approve → run suite → commit).
8. **Save the session** to `prompts/`.
9. After each Step: `git log --oneline -10` — does it read like a story?

If a slice takes more than ~45 minutes, stop, ask the agent to explain what it is stuck on, and shrink the slice.

---

## 9. Mistakes that would cost you the assessment

- Letting the agent commit (wrong or missing trailers, no control over history).
- Writing the code first and the tests afterwards "to save time": the history will show it.
- Editing or summarising `prompts/` files, or leaving a session out (explicit rejection risk).
- Squashing or rewriting commits to make them tidy.
- Copying code from other repositories.
- Committing `.env`, passwords or the assessment text.
- Claiming a red you did not observe.
- Skipping the "My AI Usage" reflection or having an agent write it for you.
