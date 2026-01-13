# Flask SaaS Starter Template

A neutral, reusable Flask SaaS starter template for internal teams. This repository
provides a production-minded baseline (auth, RBAC, security headers, and a
bootstrapped admin user) without embedding any product-specific behavior.

## Quick start

1. Copy the example environment file and adjust values:

   ```bash
   cp .env.example .env
   ```

2. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

3. Run the development server:

   ```bash
   python run.py
   ```

## Architecture overview

- **Flask application factory** (`app/__init__.py`)
  - Configures the app, registers blueprints, applies security headers, and
    runs startup validation before requests are served.
- **Blueprints** (`app/blueprints`)
  - `main` for general pages, `auth` for login/admin flows, `api` for JSON APIs.
- **Startup checks** (`app/startup.py`)
  - Linear, readable checks that verify configuration, database connectivity,
    and bootstrap core roles/admin account.
- **Database helper** (`app/db.py`)
  - A shared SQLAlchemy engine and connection context for consistent settings
    across the codebase.
- **Static assets + templates** (`static`, `app/templates`)
  - Bootstrap-based UI and PWA assets that can be rebranded for new products.

## Startup lifecycle

At startup, the application validates prerequisites before serving requests.
If any step fails, all routes (except `/health`) return a startup error page.

1. Load environment variables (including `.env` when `python-dotenv` is present).
2. Validate required variables (secret key, database settings, admin bootstrap
   credentials).
3. Verify database connectivity.
4. Ensure foundational tables exist (`roles`, `web_users`).
5. Ensure system roles exist (`admin`, `user`).
6. Ensure the admin user exists, optionally resetting the password when the
   explicit recovery flag is enabled.

The checks are intentionally linear so teams can insert new steps as their
product grows.

## Auth & RBAC design

- **Session-based auth** with admin and standard user roles.
- **System roles** (`admin`, `user`) are marked as `is_system` so they cannot be
  removed accidentally.
- **Admin-only views** live behind role checks in the `auth` blueprint.
- **Password safety** uses hashed passwords and a forced change flag for
  bootstrap/recovery flows.

## Security features

- **CSRF protection** enabled for session-backed forms (Flask-WTF).
- **Session invalidation** via a forced password change for bootstrap or
  recovery events.
- **Security headers** (CSP, HSTS, X-Frame-Options, X-Content-Type-Options,
  Referrer-Policy) applied centrally.
- **Strict CSP defaults in production**, with relaxed settings for development.

## Configuration

See `.env.example` for an example configuration. The file includes:

- PostgreSQL connection settings (or `DATABASE_URL`).
- Flask secrets and environment toggles.
- **Bootstrap admin credentials** (required for the first run).
- Optional reverse proxy and CSP settings.

Admin bootstrap credentials are required on first run so the template can
provision the initial admin user predictably.

The template retains `WTS_*` environment variable names for bootstrap and proxy
settings; treat the prefix as an internal legacy namespace and keep it in place
when creating new products.

## Extending the template

- Add new startup checks in `app/startup.py` to validate dependencies or seed
  data.
- Build new features as blueprints that follow the existing `auth`/`main`/`api`
  structure.
- Rebrand the templates and static assets without changing core application
  behavior.

## What not to change

- **Do not bypass startup validation.** It protects against incomplete or
  insecure deployments.
- **Do not disable CSRF protection** for session-backed forms in production.
- **Do not remove system role safeguards** without replacing them with an
  equivalent control.

## Entrypoints

- **`run.py`** → local development (uses Flask's built-in server).
- **`wsgi.py`** → production (used by Gunicorn or other WSGI servers).

If you're unsure, start with `run.py` locally and deploy with `gunicorn wsgi:app`
in production.

## Environment variables

All environment variables are documented in `.env.example`. This includes
Postgres connection details, Flask secrets, and optional reverse-proxy settings.
The app loads `.env` automatically if `python-dotenv` is installed and logs
whether the file was loaded at startup.

### Security defaults

- Development uses a relaxed CSP (report-only + inline script allowance).
- Production enforces a strict CSP and security headers (HSTS, secure cookies).

You can tune these settings in `app/config.py`.

### CSRF protection (required for session-based forms)

This template enables Flask-WTF CSRF protection by default to protect any
session-authenticated POSTs (login, admin forms). CSRF works by generating a
per-session token that must be submitted with each HTML form, blocking
cross-site form submissions from other origins.

To add CSRF protection to new forms, include the hidden field:

```html
<input type="hidden" name="csrf_token" value="{{ csrf_token() }}">
```

If you need to disable CSRF in tests or for API-only deployments, set
`WTS_CSRF_ENABLED=false` (or `CSRF_ENABLED=false`) in the environment.

## Database notes (PostgreSQL)

The app is designed to connect to PostgreSQL. A future startup step will create
the target database if it does not already exist. For now, ensure the database
is available and credentials are correct in `.env`.

**Placeholder (planned):** automatic database creation + migrations on startup
will live here once the database layer is added.

### Initial database setup

Before running the app for the first time, create the database user and schema.
You can run the following commands as a Postgres superuser:

```sql
CREATE USER template_user WITH PASSWORD 'changeme';
CREATE DATABASE template_app OWNER template_user;
GRANT ALL PRIVILEGES ON DATABASE template_app TO template_user;
```

Update the values to match your `.env` (or `DATABASE_URL`) if you use different
credentials.

### Database helper guidance

As the data layer grows, prefer a shared database connection helper (for example,
an SQLAlchemy engine or pooled connection factory) that is imported wherever
queries are executed. Centralizing the connection lifecycle avoids duplicate
configuration, ensures consistent pooling/timeouts, and makes it easier to add
cross-cutting concerns (tracing, retries, read/write splitting) later.

This repository now ships a simple helper in `app/db.py` that provides a shared
SQLAlchemy engine and a context-managed connection. Import and use it like this
when you start wiring up queries:

```python
from app.db import get_connection


def fetch_something() -> None:
    with get_connection() as connection:
        connection.execute("SELECT 1")
```

The helper wraps the connection in a transaction, so writes are automatically
committed when the context exits successfully and rolled back on error.
Connection configuration uses `DATABASE_URL` when set, or the individual `DB_*`
variables otherwise. Pool configuration is controlled by `DB_POOL_SIZE`,
`DB_MAX_OVERFLOW`, and `DB_POOL_TIMEOUT` in `.env`.

### Passwords, tokens, and sensitive values

Store user passwords using a slow, adaptive password hash (bcrypt or Argon2).
Use a per-password salt and an appropriate work factor, and never store
plaintext passwords or reversible ciphertext. For API tokens or secrets that
must be verifiable, store a hash (e.g., bcrypt) and compare on access so the
raw value is never persisted.

### SECRET_KEY expectations

`SECRET_KEY` must be stable across restarts and shared by all running instances
(including Kubernetes replicas) so that session cookies and CSRF tokens remain
valid. Avoid generating a random key at startup in production, because each new
instance would invalidate existing sessions across the cluster.

## Production

```bash
gunicorn wsgi:app
```
