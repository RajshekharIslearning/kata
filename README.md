# Event Ticket Booking System (`TicketKata`)

A full-stack Event Ticket Booking System built for the **Incubyte Software Craftsperson Apprentice** TDD assessment. The application provides a FastAPI + PostgreSQL backend with atomic, concurrency-safe ticket reservations and a React + TypeScript + Tailwind CSS single-page frontend.

---

## Overview

### Problem Statement
Event ticketing systems must handle concurrent ticket purchases and cancellations without overselling seats, losing booking history, or exposing administrative controls to regular users.

### Objectives & Main Capabilities
- **Safe Concurrent Reservations:** Prevent overselling and double-cancellation using single-transaction PostgreSQL conditional atomic `UPDATE ... RETURNING` statements and foreign-key constraints.
- **Role-Based Access Control:** Separate customer booking workflows from administrator event and inventory management on the backend (`JWT` + `require_admin`) and frontend (`ProtectedRoute` / `AdminRoute`).
- **Historical Price Integrity:** Snapshot `ticket_price_at_booking` and `total_price` on every booking so later price edits do not alter past orders.
- **Test-Driven Development:** Built incrementally with Red–Green–Refactor commits, real PostgreSQL integration/concurrency tests, and React Testing Library UI tests.

---

## Architecture

```mermaid
flowchart LR
  User["Browser (React + Tailwind SPA)"] -->|HTTPS/JSON + Bearer JWT| API["FastAPI App (routers -> services -> repositories)"]
  API -->|SQLAlchemy 2.x + psycopg| DB[("PostgreSQL 17")]
  Alembic["Alembic Migrations"] -->|Schema DDL| DB
```

- **Backend (`backend/`):** Modular monolith organized by feature (`auth`, `users`, `events`, `bookings`, `health`, `core`). Each feature follows `router.py -> service.py -> repository.py`, with pure domain calculations in `rules.py` and standardized JSON error envelopes (`error.code`, `error.message`, `error.details`, `error.request_id`).
- **Frontend (`frontend/`):** React 19 + TypeScript + Vite SPA with `AuthContext` (`sessionStorage`), a centralized `apiRequest` client that attaches `Authorization: Bearer <token>` and handles `401` session expiration, and Tailwind CSS v4 responsive views.
- **Database:** PostgreSQL 17 managed exclusively via Alembic migrations (`backend/migrations/`). Development (`event_booking`) and test (`event_booking_test`) databases are isolated, and test fixtures enforce a `_test` suffix guard.
- **Authentication & Authorization:** Passwords are hashed with **Argon2id** (`argon2-cffi`). Login issues signed **HS256 JWT** access tokens (`PyJWT`) with an injectable UTC `Clock`. Protected endpoints verify the token via `current_user`; admin endpoints enforce `role == "admin"` via `require_admin`.
- **Booking & Inventory Integrity:** Booking decrements `events.seats_available` atomically (`WHERE id = :id AND starts_at > :now AND seats_available >= :tickets RETURNING *`) and inserts the `bookings` row in the same transaction. Cancellation atomically transitions `status` from `'confirmed'` to `'cancelled'` (`WHERE ... AND status = 'confirmed' AND starts_at > :now`) before restoring seats.

---

## Features

### Customer Functionality
- Register a new account (always assigned role `user`) and sign in with JWT authentication.
- Browse upcoming events with loading skeletons, empty/error states, and pagination.
- Search and filter upcoming events by name, venue, category, date range, and price range with client-side range validation.
- View event details and real-time seat availability; `Book` button automatically disables as `Sold out` or `Started`.
- Book tickets via an accessible modal dialog with bounded quantity stepper, live total calculation, and `INSUFFICIENT_SEATS` refresh handling.
- View **My Bookings** with status badges (`confirmed` / `cancelled`), snapshot unit price, total price, and confirmation-gated cancellation for eligible upcoming bookings.

### Administrator Functionality
- Protected `/admin/events` route (`AdminRoute` in UI, `require_admin` on API).
- Create new events with uppercase event-code normalization and duplicate-code error feedback.
- Edit existing upcoming event details (excluding inventory fields `capacity` and `seats_available`).
- Add seats atomically to upcoming events (`POST /api/events/{id}/add-seats`).
- Delete events that have no bookings (events with bookings return `409 EVENT_HAS_BOOKINGS`).
- Provision or promote admin accounts securely via `python -m scripts.create_admin`.

### Backend Capabilities
- Standardized error envelope (`400`/`401`/`403`/`404`/`409`/`422`/`500`/`503`) with `X-Request-ID` correlation and sensitive-data log redaction.
- Database-aware health endpoint (`GET /api/health`) executing `SELECT 1`.
- CORS middleware configured via `CORS_ALLOWED_ORIGINS` (no wildcard `*`).
- OpenAPI schema with request/response examples at `/docs`.

---

## Technology Stack

| Layer | Technology | Role |
|---|---|---|
| Backend API | Python 3.13, FastAPI, Pydantic v2 | REST endpoints, request/response validation, OpenAPI docs |
| Persistence | PostgreSQL 17, SQLAlchemy 2.x, psycopg 3, Alembic | Relational storage, atomic SQL updates, schema migrations |
| Security | `argon2-cffi`, `PyJWT` | Argon2id password hashing and JWT token signing/verification |
| Backend QA | `pytest`, `pytest-cov`, `httpx`, `ruff` | Unit, integration, DB constraint, concurrency tests, linting |
| Frontend UI | React 19, TypeScript, Vite 7, Tailwind CSS v4, React Router v7 | Responsive SPA, routing, forms, accessible dialogs |
| Frontend QA | `vitest`, `@testing-library/react`, `@vitest/coverage-v8`, `eslint`, `prettier` | Component/integration tests, coverage, linting, formatting |
| Container DB | Docker Compose (`postgres:17`) | Local PostgreSQL database and `_test` database initialization |

---

## Project Structure

```text
kata/
├── .github/
│   └── workflows/
│       └── ci.yml                 # GitHub Actions CI for backend & frontend
├── backend/
│   ├── alembic.ini                # Alembic configuration
│   ├── migrations/                # Alembic env.py and 0001_initial_schema.py
│   ├── pyproject.toml             # Pytest & Ruff configuration
│   ├── requirements.txt           # Runtime Python dependencies
│   ├── requirements-dev.txt       # Development & test Python dependencies
│   ├── scripts/
│   │   └── create_admin.py        # Idempotent CLI to create/promote admins
│   ├── app/
│   │   ├── main.py                # FastAPI app factory, CORS, X-Request-ID
│   │   ├── core/                  # Config, DB session, clock, security, errors
│   │   ├── auth/                  # Register, login, JWT & role dependencies
│   │   ├── users/                 # User SQLAlchemy model & repository
│   │   ├── events/                # Event model, schemas, service, repo, router
│   │   ├── bookings/              # Booking model, rules, service, repo, router
│   │   └── health/                # GET /api/health endpoint
│   └── tests/                     # unit/, db/, integration/, concurrency/
├── docker/
│   └── postgres/
│       └── init-test-db.sql       # Creates event_booking_test database
├── docs/
│   ├── SRS.md                     # Software Requirements Specification
│   ├── TEST_REPORT.md             # Real-run backend & frontend test report
│   └── screenshots/               # Application screenshots
├── frontend/
│   ├── .env.example               # Frontend env template (VITE_API_BASE_URL)
│   ├── package.json               # Scripts & dependencies
│   └── src/
│       ├── api/                   # Fetch client, types, auth/events/bookings APIs
│       ├── auth/                  # AuthContext, sessionStorage, route guards
│       ├── components/            # Navbar, EventCard, BookingDialog, EventFormDialog
│       ├── lib/                   # datetime, money, focusTrap helpers
│       └── pages/                 # Login, Register, Dashboard, MyBookings, AdminEvents
├── prompts/                       # Complete, unedited AI conversation exports
├── compose.yaml                   # PostgreSQL 17 service definition
└── README.md
```

---

## Prerequisites

- **Python:** 3.13+ (verified with `3.13.1`)
- **Node.js & npm:** Node.js 24+ / npm 11+ (verified with `v24.13.1` / `11.8.0`)
- **Docker Desktop** (for PostgreSQL 17 via `compose.yaml`) or a local **PostgreSQL 17** instance

---

## Backend Setup (Windows PowerShell)

1. **Create and activate the virtual environment** (from the repository root):
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

2. **Install Python dependencies**:
   ```powershell
   pip install -r backend\requirements-dev.txt
   ```

3. **Configure environment variables**:
   Copy both environment templates and set matching local PostgreSQL passwords (do not commit `.env` files):
   ```powershell
   Copy-Item .env.example .env
   Copy-Item backend\.env.example backend\.env
   ```
   Update `POSTGRES_PASSWORD` in `.env` and the matching credentials in `backend\.env` (`DATABASE_URL` and `TEST_DATABASE_URL`), plus `JWT_SECRET`:
   ```env
   ENVIRONMENT=dev
   DATABASE_URL=postgresql+psycopg://<db_user>:<db_password>@localhost:5432/event_booking
   TEST_DATABASE_URL=postgresql+psycopg://<db_user>:<db_password>@localhost:5432/event_booking_test
   JWT_SECRET=<replace-with-random-dev-secret>
   JWT_ALGORITHM=HS256
   ACCESS_TOKEN_EXPIRE_MINUTES=60
   CORS_ALLOWED_ORIGINS=http://localhost:5173
   ```

4. **Start PostgreSQL**:
   ```powershell
   docker compose up -d
   ```

5. **Run Alembic migrations**:
   ```powershell
   Set-Location backend
   python -m alembic upgrade head
   ```

6. **Start the FastAPI development server**:
   ```powershell
   uvicorn app.main:app --reload --port 8000
   ```

7. **Run backend tests and quality checks** (from `backend/`):
   ```powershell
   python -m pytest -v
   ruff check .
   ruff format --check .
   ```

---

## Frontend Setup (Windows PowerShell)

1. **Install dependencies**:
   ```powershell
   Set-Location frontend
   npm install
   ```

2. **Configure environment variables**:
   ```powershell
   Copy-Item .env.example .env
   ```
   (`VITE_API_BASE_URL=http://localhost:8000`)

3. **Start the Vite development server**:
   ```powershell
   npm run dev
   ```
   The SPA runs at `http://localhost:5173`.

4. **Run tests, lint, formatting, and production build**:
   ```powershell
   npx vitest run --coverage
   npm run lint
   npm run format:check
   npm run build
   ```

---

## Database & Administrator Setup

- **Migrations:** Application tables (`users`, `events`, `bookings`) are created exclusively by Alembic (`python -m alembic upgrade head` from `backend/`), never automatically at FastAPI startup.
- **Test Isolation:** `tests/conftest.py` runs migrations against `TEST_DATABASE_URL` and enforces `validate_test_database_url()`, refusing to run unless the database name ends with `_test`.
- **Provisioning an Administrator:** No default admin account is seeded. Run the idempotent CLI from `backend/`:
  ```powershell
  python -m scripts.create_admin --email "admin@example.com" --name "Site Admin"
  ```
  The script reads `ADMIN_PASSWORD` from the environment if set, or prompts interactively via `getpass` (minimum 8 characters). Password arguments on the CLI are intentionally disallowed. Existing users promoted to `admin` keep their existing name and password hash.

---

## API Documentation

Interactive OpenAPI / Swagger UI is available when the backend is running at:
- `http://localhost:8000/docs` (ReDoc: `http://localhost:8000/redoc`)

| Method | Path | Auth | Description |
|---|---|---|---|
| `GET` | `/api/health` | Public | Checks PostgreSQL connectivity (`SELECT 1`) |
| `POST` | `/api/auth/register` | Public | Register a new `user` account (`201`) |
| `POST` | `/api/auth/login` | Public | Authenticate and receive JWT + user profile (`200`) |
| `GET` | `/api/events` | User | List upcoming events (paginated, ordered by `starts_at`) |
| `GET` | `/api/events/search` | User | Search upcoming events (`name`, `venue`, `category`, `date_from`, `date_to`, `min_price`, `max_price`, `page`, `page_size`) |
| `POST` | `/api/events` | Admin | Create a new event (`201`, initializes `seats_available = capacity`) |
| `PUT` | `/api/events/{event_id}` | Admin | Update upcoming event details (excludes inventory fields) |
| `DELETE` | `/api/events/{event_id}` | Admin | Delete an event with no bookings (`204`; `409` if bookings exist) |
| `POST` | `/api/events/{event_id}/add-seats` | Admin | Atomically add seats to an upcoming event (`200`) |
| `POST` | `/api/events/{event_id}/book` | User | Atomically reserve seats and create booking (`201`) |
| `GET` | `/api/bookings/me` | User | List authenticated user's bookings (paginated, newest first) |
| `POST` | `/api/bookings/{booking_id}/cancel` | Owner | Cancel an upcoming confirmed booking and restore seats (`200`) |

---

## Testing

The test suite includes:
- **Unit tests:** Settings, clock, Argon2id hashing, PyJWT token lifecycle, frontend formatting & client helpers.
- **Database & Migration tests:** Real PostgreSQL constraints, foreign-key `RESTRICT` behavior, and Alembic `upgrade` / `downgrade` / `check`.
- **Integration tests:** All REST endpoints, error envelopes, log redaction, OpenAPI examples, and React Testing Library page flows.
- **Concurrency tests:** Multi-threaded and async HTTP tests verifying zero overselling, deterministic lock behavior, single seat restoration on concurrent cancel, and delete-vs-booking serialization.

See [docs/TEST_REPORT.md](docs/TEST_REPORT.md) for the complete recorded command outputs and coverage metrics.

---

## Screenshots

Screenshots of the live running application are stored in `docs/screenshots/`:

| Screen | Preview |
|---|---|
| Sign In | ![Sign In](docs/screenshots/01-login.png) |
| Registration | ![Registration](docs/screenshots/02-registration.png) |
| Event Discovery | ![Event Discovery](docs/screenshots/03-event-discovery.png) |
| Event Search & Filter | ![Event Search](docs/screenshots/04-event-search.png) |
| Event Details | ![Event Details](docs/screenshots/05-event-details.png) |
| Ticket Booking | ![Ticket Booking](docs/screenshots/06-ticket-booking.png) |
| Booking Confirmation | ![Booking Confirmation](docs/screenshots/07-booking-confirmation.png) |
| My Bookings | ![My Bookings](docs/screenshots/08-my-bookings.png) |
| Booking History (Cancelled) | ![Booking History](docs/screenshots/09-booking-history.png) |
| Admin Dashboard | ![Admin Dashboard](docs/screenshots/10-admin-dashboard.png) |
| Create / Edit Event | ![Create Event](docs/screenshots/11-create-event.png) |
| Add Seats | ![Add Seats](docs/screenshots/12-add-seats.png) |

---

## My AI Usage

### AI Tools Used
- **Claude:** Used during requirements analysis to draft and refine `docs/SRS.md` from the original assessment brief.
- **Gemini:** Independent review of the SRS; suggestions were checked against the assessment before applying.
- **ChatGPT:** Used for architectural planning, learning SQLAlchemy/PostgreSQL concurrency patterns, code review, and debugging guidance.
- **Antigravity IDE:** Used during implementation to execute the Red–Green–Refactor TDD slices for backend endpoints, Alembic migrations, React frontend components, tests, and documentation.

### How AI Was Used
- Translated high-level assessment requirements into concrete API contracts, database constraints, and test case matrices (`docs/SRS.md`).
- Generated initial test suites (RED) and minimal implementations (GREEN) step-by-step under strict TDD stage gates.
- Diagnosed issues such as ConfigParser `%` escaping in `conftest.py`, duplicate shadowed functions in `events/repository.py`, and SQLAlchemy `ObjectDeletedError` lifecycle behavior in concurrency tests.
- Applied `Co-authored-by` trailers to AI-assisted commits using `commit-ai.ps1`. *(Note: Only `a1cbd40` and `bfd166b` lack trailers in Git history; all other AI-assisted commits include accurate trailers.)*

### Reflection on Impact
Using AI tools accelerated boilerplate creation, edge-case test coverage (especially PostgreSQL concurrency and accessibility focus-trap tests), and refactoring discipline. At the same time, reviewing every generated diff and running real PostgreSQL and browser/Vitest checks remained essential—several subtle bugs (such as test-selector collisions, reused `Response` bodies in fetch mocks, and expired ORM attribute access after `expire_all()`) were caught and fixed only through hands-on verification.

---

## Project Limitations

- Single implicit display currency (`INR` via `VITE_CURRENCY`, no multi-currency conversion).
- No email verification, password reset flow, or payment gateway integration.
- `GET /api/health` checks PostgreSQL connectivity (`SELECT 1`) rather than Alembic migration state.
- Local-only deployment configuration (no live cloud deployment URL included).

---

## Repository & Assessment Information

- **GitHub Repository:** <https://github.com/RajshekharIslearning/kata>
- **Deliverables:**
  - Source code & TDD commit history (`main` branch)
  - `README.md` (with `My AI Usage` and setup instructions)
  - `docs/TEST_REPORT.md`
  - `docs/screenshots/`
  - `prompts/` (complete, unedited AI conversation exports)
