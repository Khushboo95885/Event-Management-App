# Event Management Platform

Organizations sign up, create events, publish a public page, and manage registrations. This repo currently has the local app setup and organization authentication.

## Tech stack

| Part | Choice | Why |
| --- | --- | --- |
| Frontend | React (Vite) | Simple component UI and a fast local dev server |
| UI | [Cloudscape Design System](https://cloudscape.design/) | Free React components (Apache 2.0) for forms, layout, and the signed-in app |
| Backend | Python FastAPI | Clear REST API and request validation |
| Database | SQLite | One file, no extra install, still a relational database |
| Auth | HTTP-only cookie with a signed JWT | The browser script cannot read the token. Passwords are stored with bcrypt |

The frontend calls `/api/...`. Vite proxies those requests to FastAPI on port 8000.

## Project layout

```
backend/app/     FastAPI app, database, and auth routes
frontend/src/    React pages
```

## Run it locally

Use two terminals. Python 3.12 and Node.js are required.

### 1. Backend

```powershell
cd backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
uvicorn app.main:app --reload --port 8000
```

API docs: http://127.0.0.1:8000/docs

### 2. Frontend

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

## Assumptions

- SQLite is enough for local development and for this assignment.
- The login cookie lasts 24 hours (`ACCESS_TOKEN_EXPIRE_MINUTES`).
- Organization logos are public files with unguessable names. Passwords and the signing key are not.
- Cloudscape is used for the signed-in product UI. Public event pages can use the same components, with custom section layout where a console-style control does not fit.
- Secrets stay in `.env`. `.env.example` lists the variable names only.
