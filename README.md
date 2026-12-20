# DeskOps — IT Service Desk & Asset Management

[![CI](https://github.com/Anmolkhadka797/it-service-desk/actions/workflows/ci.yml/badge.svg)](https://github.com/Anmolkhadka797/it-service-desk/actions/workflows/ci.yml)

DeskOps is a service management workspace for handling employee support requests, tracking IT equipment, and maintaining troubleshooting documentation. It includes a React/TypeScript interface, FastAPI REST API, relational database, and a role-based ticket lifecycle.

**[Open the interactive demo](https://anmolkhadka797.github.io/it-service-desk/)** — it uses fictional records and browser storage; it does not connect to the authenticated backend or store real account passwords.

![DeskOps service overview displaying fictional tickets, priority metrics, SLA tracking, and asset inventory](docs/screenshots/dashboard-desktop.png)

[View the mobile dashboard](docs/screenshots/dashboard-mobile.png)

## What it does

| Capability | Implementation |
| --- | --- |
| Service requests | Create, search, filter, assign, comment on, and resolve tickets |
| SLA tracking | Priority-based deadlines, overdue indicators, status-based workload summary |
| Inventory | Asset tags, types, locations, maintenance and deployment states |
| Knowledge base | Search and publish troubleshooting articles |
| Access control | Employee, technician, and administrator permissions enforced on the API |
| Administration | Account creation and a recorded application activity log |
| Persistence | SQLAlchemy models with PostgreSQL for Compose and SQLite for local development |
| Verification | API permission and lifecycle tests, TypeScript build, browser interaction tests |

## Run the full application locally

Prerequisites: Docker with Docker Compose. This is intended as a local development and portfolio lab; it does not create cloud resources.

```bash
git clone https://github.com/Anmolkhadka797/it-service-desk.git
cd it-service-desk
cp .env.example .env
# Edit .env to choose a new local PostgreSQL password.
docker compose up -d --build
```

Create an administrator in the initialized database using an interactive password prompt:

```bash
docker compose exec api python -m app.seed --name "Local Administrator" --email admin@example.test
```

Or, on an empty local database, seed the fictional demonstration accounts, requests, equipment, and articles:

```bash
docker compose exec api python -m app.seed --demo
```

Open **http://127.0.0.1:8080**. The web container serves the frontend and proxies `/api/` to FastAPI; the database is not exposed on the host. Demo-only local credentials: `admin@example.test`, `technician@example.test`, or `employee@example.test`, each with password `deskops-demo-2026`. Do not use these accounts in a real deployment.

Stop the services with `docker compose down`. Database contents remain in the named `desk-data` volume. To wipe the local lab, remove that volume only when the data is no longer needed.

### Run without Docker

Requires Python 3.12+ and Node.js 22.12+.

Terminal 1:

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
python -m app.seed --demo
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Terminal 2:

```bash
cd frontend
npm ci
npm run dev
```

Open the Vite development URL (normally http://127.0.0.1:5173). Vite proxies API requests to port 8000. FastAPI's local interactive API documentation is at http://127.0.0.1:8000/docs. The default direct-development database is `backend/desk.db`.

For the standalone sample-data UI, run `VITE_DEMO=true npm run dev` in the frontend. No backend is required; role switching illustrates the workflows rather than providing a security boundary.

## Role permissions

| Operation | Employee | Technician | Admin |
| --- | :---: | :---: | :---: |
| Create tickets | ✓ | ✓ | ✓ |
| View own tickets and comment | ✓ | ✓ | ✓ |
| View all tickets and assign/update them | — | ✓ | ✓ |
| View and maintain inventory | — | ✓ | ✓ |
| Read knowledge articles | ✓ | ✓ | ✓ |
| Publish knowledge articles | — | ✓ | ✓ |
| Read team users and audit log | — | ✓ | ✓ |
| Create user accounts | — | — | ✓ |

A ticket starts as Open and may progress through In progress, Waiting, Resolved, and Closed. Resolved tickets may return to In progress; Closed is terminal. Closed tickets do not accept comments. SLA deadlines are target resolution times measured from creation: urgent 4 hours, high 12 hours, normal 48 hours, low 120 hours. Reprioritizing recalculates the deadline from the original creation timestamp. This is a simple elapsed-time model, not a business-hours SLA engine.

## Architecture

```mermaid
flowchart LR
  A[React + TypeScript] -->|Bearer token / JSON| B[FastAPI REST API]
  B --> C[Validation and role checks]
  C --> D[SQLAlchemy]
  D --> E[(PostgreSQL or SQLite)]
  C --> F[Ticket lifecycle & audit records]
  G[GitHub Pages demo] --> H[Separate fictional browser data]
```

| Directory | Responsibility |
| --- | --- |
| `frontend/src` | Dashboard, ticket workspace, forms, typed API client and isolated demo adapter |
| `backend/app` | Request validation, database models, authentication, authorization, ticket rules |
| `backend/tests` | API lifecycle, authorization, account, inventory and persistence tests |
| `frontend/tests` | Browser workflows for demo and authenticated local backend |
| `.github/workflows` | CI and static-demo deployment |
| `docs` | API and data-model design notes |

## Test the application

```bash
cd backend
python -m pytest -q
cd ../frontend
npm ci
npm run build
npx playwright install chromium
npm run test:e2e
```

The PostgreSQL test suite uses a **disposable test database** supplied through `TEST_DATABASE_URL`. The tests drop and recreate tables; never point this variable at a real database. The browser smoke test for the authenticated backend expects an API running on port 8000 with the fictional demo data seeded, and runs with `TEST_REAL=true npm run test:e2e`.

## Design boundaries

- Passwords are salted PBKDF2 hashes; sessions use random opaque bearer tokens with server-side digests, an eight-hour expiry, and explicit logout revocation.
- The real frontend keeps the bearer token in session storage rather than cookies. This avoids ambient cookie credentials but still requires XSS protection; browser storage is not a secure vault.
- API permission checks are independent of browser navigation and role controls. Employee records are scoped by requester ID.
- The audit log records application changes, not raw passwords or comment bodies. It is an application-level log, not an immutable security ledger.
- This is a functional **local lab**, not a production-ready service desk. It does not include SSO, MFA, email notifications, password recovery, distributed rate limiting, formal database migrations, pagination beyond bounded lists, TLS termination, or production monitoring.
- GitHub Pages cannot run FastAPI or PostgreSQL. The public demo uses separate local browser data and must not be used for real support information.

Do not commit private asset inventories, credentials, or employee data. Use synthetic records when sharing the demo.
