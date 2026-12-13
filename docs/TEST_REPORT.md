# Test & Verification Report

- **Verification Date:** 2026-12-13
- **Verified Commit:** `37f884f` (`test(concurrency): capture IDs before session expiration`)
- **Environment:** Windows 11, Python `3.13.1`, Node.js `v24.13.1`, npm `11.8.0`, PostgreSQL `17` (Docker container `event_booking_db`)

---

## 1. Summary

| Suite | Command | Result | Coverage |
|---|---|---|---|
| Backend (`pytest`) | `python -m pytest -v --cov=app --cov-branch` | **219 passed, 1 warning** (59.40s) | **97%** (838 stmts / 110 branches) |
| Backend Lint (`ruff`) | `ruff check .` | **Passed** (`All checks passed!`) | — |
| Backend Format (`ruff`) | `ruff format --check .` | **Passed** (`63 files already formatted`) | — |
| Frontend (`vitest`) | `npx vitest run --coverage` | **12 files, 56 passed** (15.22s) | **87.63%** stmts/lines, **86.94%** branches, **83.62%** funcs |
| Frontend Lint (`eslint`) | `npm run lint` | **Passed** (`0` errors) | — |
| Frontend Format (`prettier`) | `npm run format:check` | **Passed** (`All matched files use Prettier code style!`) | — |
| Frontend Build (`tsc` + `vite`) | `npm run build` | **Passed** (`62 modules transformed`, `1.50s`) | — |

---

## 2. Backend Verification

### Test Execution (`backend/`)
Command:
```powershell
python -m pytest -v --cov=app --cov-branch
```
Output summary:
```text
======================= 219 passed, 1 warning in 59.40s =======================
```

- **Tests covered:**
  - `tests/unit/` — clock, config/settings, JWT lifecycle, Argon2id password security (`22` tests)
  - `tests/db/` — SQLAlchemy models (`User`, `Event`, `Booking`), PostgreSQL constraints, `_test` DB guard, Alembic `upgrade`/`downgrade`/`check` (`25` tests)
  - `tests/integration/` — registration, login, auth dependencies, `create_admin` CLI, health endpoint, error envelopes, CORS, log redaction (`TC-SEC-007`), event CRUD/search/add-seats, booking/history/cancellation, OpenAPI specs (`163` tests)
  - `tests/concurrency/` — 7 vs 5 oversell protection, deterministic lock interleaving, 40 concurrent bookings, mixed quantities, concurrent add-seats, HTTP-level async concurrency, delete-vs-booking race (`TC-CONC-009`), concurrent cancellations, cancel-vs-book race (`9` tests)
- **Concurrency Regression Note:** `test_delete_vs_booking_race_leaves_no_orphan` was additionally verified across **20/20** independent `pytest` runs (`EXIT=0`) after fixing the expired ORM `event.id` access in commit `37f884f`.

### Backend Coverage (`--cov=app --cov-branch`)

| Module | Stmts | Miss | Branch | BrPart | Cover |
|---|---:|---:|---:|---:|---:|
| `app/auth/dependencies.py` | 31 | 0 | 8 | 0 | 100% |
| `app/auth/router.py` | 17 | 0 | 0 | 0 | 100% |
| `app/auth/schemas.py` | 53 | 2 | 6 | 2 | 93% |
| `app/auth/service.py` | 24 | 0 | 4 | 0 | 100% |
| `app/bookings/models.py` | 17 | 0 | 0 | 0 | 100% |
| `app/bookings/repository.py` | 31 | 0 | 2 | 0 | 100% |
| `app/bookings/router.py` | 29 | 0 | 0 | 0 | 100% |
| `app/bookings/rules.py` | 6 | 0 | 0 | 0 | 100% |
| `app/bookings/schemas.py` | 31 | 0 | 0 | 0 | 100% |
| `app/bookings/service.py` | 48 | 0 | 12 | 0 | 100% |
| `app/core/clock.py` | 23 | 0 | 4 | 0 | 100% |
| `app/core/config.py` | 21 | 0 | 2 | 0 | 100% |
| `app/core/database.py` | 29 | 10 | 2 | 0 | 68% |
| `app/core/errors.py` | 113 | 1 | 10 | 2 | 98% |
| `app/core/security.py` | 32 | 1 | 4 | 1 | 94% |
| `app/events/models.py` | 19 | 0 | 0 | 0 | 100% |
| `app/events/repository.py` | 72 | 2 | 18 | 2 | 96% |
| `app/events/router.py` | 35 | 0 | 0 | 0 | 100% |
| `app/events/schemas.py` | 67 | 3 | 12 | 3 | 92% |
| `app/events/service.py` | 61 | 1 | 24 | 1 | 98% |
| `app/health/router.py` | 14 | 0 | 0 | 0 | 100% |
| `app/main.py` | 30 | 0 | 0 | 0 | 100% |
| `app/users/models.py` | 13 | 0 | 0 | 0 | 100% |
| `app/users/repository.py` | 22 | 1 | 2 | 1 | 92% |
| **TOTAL** | **838** | **21** | **110** | **12** | **97%** |

### Backend Warnings & Quality Checks
- **Warning (1):** `StarletteDeprecationWarning: Using 'httpx' with 'starlette.testclient' is deprecated; install 'httpx2' instead.` (originating inside `fastapi/testclient.py`).
- `ruff check .` → `All checks passed!`
- `ruff format --check .` → `63 files already formatted`

---

## 3. Frontend Verification

### Test Execution & Coverage (`frontend/`)
Command:
```powershell
npx vitest run --coverage
```
Output summary:
```text
 Test Files  12 passed (12)
      Tests  56 passed (56)
   Start at  10:31:31
   Duration  15.22s
```

| Scope | % Stmts | % Branch | % Funcs | % Lines |
|---|---:|---:|---:|---:|
| **All files** | **87.63** | **86.94** | **83.62** | **87.63** |
| `src/App.tsx` | 100 | 100 | 100 | 100 |
| `src/api/client.ts` | 93.25 | 73.07 | 100 | 93.25 |
| `src/auth/` | 92.85 | 87.50 | 100 | 92.85 |
| `src/components/` | 92.72 | 91.93 | 95.45 | 92.72 |
| `src/lib/` | 89.24 | 69.56 | 100 | 89.24 |
| `src/pages/` | 88.68 | 86.95 | 84.48 | 88.68 |

### Frontend Lint, Format & Production Build
- `npm run lint` (`eslint .`) → passed (`0` errors).
- `npm run format:check` (`prettier --check .`) → `All matched files use Prettier code style!`
- `npm run build` (`tsc -b && vite build`) → `✓ 62 modules transformed. ✓ built in 1.50s`

### Known Frontend Test Warning
- `src/pages/AuthFlow.test.tsx` (`TC-FE-009`) logs React `act(...)` warnings to `stderr` when `DashboardPage` mounts concurrently with the simulated `401` session-expiration request; all assertions pass.

---

## 4. Known Limitations

- Frontend page integration tests mock `src/api/*` modules rather than hitting a live HTTP backend; end-to-end API integration is verified via backend `pytest` against real PostgreSQL 17, and live UI-to-API flows were exercised end-to-end during browser screenshot capture.
- Automated Playwright/browser E2E tests (`E2E-001`..`003`) are not part of the repository.
