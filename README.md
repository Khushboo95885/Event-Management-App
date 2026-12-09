# Event Management Platform

Organizations sign up, create events, publish a public page, and manage registrations. This repo currently has the local app setup and organization authentication.

## Tech stack

| Part | Choice | Why |
| --- | --- | --- |
| Frontend | React (Vite) | Simple component UI and a fast local dev server |
| UI | [Cloudscape Design System](https://cloudscape.design/) | Free React components (Apache 2.0) for forms, layout, and the signed-in app |
| Backend | Python FastAPI | Clear REST API and request validation |
| Database | PostgreSQL 16 | Use the existing local server or optional Docker Compose; Alembic owns schema changes |
| Auth | HTTP-only cookie with a signed JWT | The browser script cannot read the token. Passwords are stored with bcrypt |

The frontend calls `/api/...`. Vite proxies those requests to FastAPI on port 8000.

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

## Test account

Created automatically the first time the API starts.

| Field | Value |
| --- | --- |
| Email | demo@eventhub.local |
| Password | DemoPass123 |
| Organization | Demo Organization |

## Authentication

- `POST /api/auth/register` creates an organization (name, email, phone, password, description, optional logo) and signs it in.
- `POST /api/auth/login` checks the password and sets an HTTP-only cookie.
- `POST /api/auth/logout` clears that cookie.
- `GET /api/auth/me` returns the signed-in organization, or 401.

Passwords are hashed with bcrypt. The API never returns the hash. Later event and registration routes must use the signed-in organization id on the server, so one organization cannot read another's data.

## What is done

- Monorepo with React and FastAPI
- Organization sign-up, login, logout, and a profile dashboard
- Logo upload stored on disk under `backend/uploads/`

## What is next

- Organization dashboard stats, then event creation

The backend and Vite both load the single `.env` at the repository root, regardless of the working directory used to start them. Run Alembic migrations before starting the API.

## Database changes

Create and apply future schema changes with Alembic from `backend/`:

```powershell
alembic revision --autogenerate -m "describe the change"
alembic upgrade head
```

The app no longer creates tables at startup. The first migration creates the current organization account table when it is absent. If an older app already created that table, the migration checks its required columns and adopts it without replacing its rows. Existing SQLite data is not copied automatically; export and import it separately if it needs to be retained.

The complete target model, integrity rules, capacity transaction, relationship diagram, and decisions from the earlier design chats are documented in [backend/db/DATABASE_DESIGN.md](backend/db/DATABASE_DESIGN.md). `backend/db/schema.sql` is a PostgreSQL reference for future modules, not a script to run over a live database.

## Assumptions

- PostgreSQL is the source of truth for local development and deployment.
- The login cookie lasts 24 hours (`ACCESS_TOKEN_EXPIRE_MINUTES`).
- Organization logos are public files with unguessable names. Passwords and the signing key are not.
- Cloudscape is used for the signed-in product UI. Public event pages can use the same components, with custom section layout where a console-style control does not fit.
- Secrets stay in `.env`. `.env.example` lists the variable names only.
