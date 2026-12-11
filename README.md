# Event Management Platform

Organizations sign up, create events, build and publish public pages, collect free registrations, and manage attendees from an organization-scoped dashboard.

## Tech stack

| Part | Choice | Why |
| --- | --- | --- |
| Frontend | React (Vite) | Simple component UI and a fast local dev server |
| UI | [Cloudscape Design System](https://cloudscape.design/) | Free React components (Apache 2.0) for forms, layout, and the signed-in app |
| Backend | Python FastAPI | Clear REST API and request validation |
| Database | PostgreSQL 16 | Use the existing local server or optional Docker Compose; Alembic owns schema changes |
| Auth | 15-minute JWT access token plus a 30-day opaque refresh session | Refresh secrets are HttpOnly cookies and only their hashes are stored in PostgreSQL; passwords use bcrypt |

The frontend calls `/api/...`. Vite proxies those requests to FastAPI on port 8000.

For production builds, the frontend uses `https://event-management-api-nmju.onrender.com` by default. Set `VITE_API_URL` in the frontend hosting provider's build environment to the API service origin if your API has a different URL. In the API hosting provider, set `CORS_ORIGINS` to include the deployed frontend origin (for example, `https://your-app.example.com`). The API normalizes trailing slashes and whitespace. After changing the API environment, redeploy/restart the API service so it reloads the setting. Uploaded logos are also loaded from the API host.

## Project layout

```
backend/app/     FastAPI app, database, and auth routes
frontend/src/    React pages
```

## Run it locally

Use three terminals. Python 3.12 and Node.js are required. Use the PostgreSQL server you installed through pgAdmin, or use Docker Compose as an alternative.

### 1. Configure the repository

From the repository root, create `.env` from the example if you do not already have a local `.env`. The example points to a local PostgreSQL database named `event_management`; set its password in `DATABASE_URL` to the password for your local PostgreSQL `postgres` role. URL-encode reserved characters in the password.

If PostgreSQL is already installed and running through pgAdmin, create the `event_management` database there and keep using that server. Do not also start the Compose database on the same port.

To use the optional Compose service instead, set `POSTGRES_PASSWORD` and the password portion of `DATABASE_URL` to the same local development value, then run:

```powershell
docker compose up -d
```

Wait for the `postgres` service health check to pass before continuing.

### 2. Backend

```powershell
cd backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

API docs: http://127.0.0.1:8000/docs

### 3. Frontend

```powershell
cd frontend
npm install
npm run dev
```

App: http://localhost:5173

To send confirmations and retry transient delivery failures, configure the `SMTP_*` values in `.env` and run a separate worker process from `backend`:

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
python -m app.workers.notification_worker
```

## Test account

Created automatically the first time the API starts.

| Field | Value |
| --- | --- |
| Email | demo@eventhub.local |
| Password | DemoPass123 |
| Organization | Demo Organization |

## Authentication

- `POST /api/auth/register` creates an organization (name, email, phone, password, description, optional logo) and signs it in.
- `POST /api/auth/login` checks the password and creates a refresh session.
- `POST /api/auth/refresh` rotates the refresh secret and returns a new short-lived access token.
- `POST /api/auth/logout` revokes the current refresh session and clears its cookies.
- `GET /api/auth/me` returns the signed-in organization, or 401.

Signed-in browser sessions expire after 30 minutes without activity. A warning dialog appears with a two-minute countdown. The API also enforces the idle limit; refresh sessions expire after 30 days. Apply Alembic revisions through `0003_organization_sessions` on each environment before starting the API.

Passwords are hashed with bcrypt. The API never returns the hash. Later event and registration routes must use the signed-in organization id on the server, so one organization cannot read another's data.

## What is done

- Monorepo with React and FastAPI
- Organization sign-up, login, logout, short access-token/refresh-session lifecycle, and idle timeout handling
- Organization dashboard, event create/edit, event media, page builder/preview, registration-form builder, ticket categories, registration windows and capacity
- Public event pages with dynamic participant registration, server-side validation, capacity-safe/idempotent signups, registration confirmation and confirmation-email outbox
- Per-event registration/category statistics, participant search and date/category filters, paginated detail view, CSV export, and publish/unpublish/close/cancel actions
- Event and page images stored under the configured upload directory

## Bonus items not included

- Platform-owner admin panel (bonus requirement)
- QR ticket downloads, registration check-in, charts, and file-upload form fields (bonus requirements)

The backend and Vite both load the single `.env` at the repository root, regardless of the working directory used to start them. Run Alembic migrations before starting the API.

## Database changes

Create and apply future schema changes with Alembic from `backend/`:

```powershell
alembic revision --autogenerate -m "describe the change"
alembic upgrade head
```

The app no longer creates tables at startup. The initial migrations adopt the current organization account table when present, then create the event-platform schema. If an older app already created the organization table, Alembic checks its required columns and adds the new tables without replacing its rows. Existing SQLite data is not copied automatically; export and import it separately if it needs to be retained.

The complete target model, integrity rules, capacity transaction, relationship diagram, and decisions from the earlier design chats are documented in [backend/db/DATABASE_DESIGN.md](backend/db/DATABASE_DESIGN.md). `backend/db/schema.sql` is the readable reference; Alembic migrations are the executable source of truth. Do not edit a versioned migration SQL asset after it has been applied.

## Assumptions

- PostgreSQL is the source of truth for local development and deployment.
- Access-token lifetime is capped at 15 minutes, even if an old `ACCESS_TOKEN_EXPIRE_MINUTES` deployment variable is still set to 1440.
- Organization logos are public files with unguessable names. Passwords and the signing key are not.
- Cloudscape is used for the signed-in product UI. Public event pages can use the same components, with custom section layout where a console-style control does not fit.
- Secrets stay in `.env`. `.env.example` lists the variable names only.
