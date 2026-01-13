# wts-platform

WTS – Work Time Services - Multi-tenant work sheet & overtime management system.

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

## Startup validation + bootstrap (beginner-friendly overview)

The app runs a short startup checklist before serving requests. This ensures
the environment and database are ready before anyone can sign in. If a check
fails, the app serves a technical error page for every route except `/health`.

The startup sequence currently does the following (in order):

1. Loads environment variables (including `.env` if `python-dotenv` is present).
2. Validates required variables (`SECRET_KEY`, database settings, admin credentials).
3. Verifies database connectivity.
4. Creates foundational tables (`roles`, `web_users`) if missing.
5. Ensures the `admin` and `user` system roles exist.
6. Ensures the admin user (from `WTS_ADMIN_USERNAME` / `WTS_ADMIN_PASSWORD`) exists.

All of these checks live in `app/startup.py` and are intentionally easy to read
so you can add new checks later.

## Admin bootstrap credentials (required)

Set these in your `.env` file before the first run so the admin user can be
provisioned automatically:

```bash
WTS_ADMIN_USERNAME=admin
WTS_ADMIN_PASSWORD=change-me-now
```

If these values are missing, the app will not start normally and will display
the startup error page.

### Forced password change (admin bootstrap safety)

When the admin user is created from `WTS_ADMIN_PASSWORD` or reset via
`WTS_ADMIN_RESET_PASSWORD`, the account is flagged to force a password update
on next login. The admin must provide the current password and set a new one
before accessing any other routes.

### Admin password recovery (explicit, opt-in)

If you lose access to the admin account, you can explicitly reset the admin
password on the next startup:

```bash
WTS_ADMIN_RESET_PASSWORD=true
WTS_ADMIN_PASSWORD=your-new-strong-password
```

When `WTS_ADMIN_RESET_PASSWORD` is set to `true`, startup will **only** reset
the admin user's password and log a clear security warning. No other users are
modified. Leave it unset (or `false`) during normal operation.

### Destructive actions require password confirmation

User and role deletions require the current admin password to be entered again
as a safety check. This reduces the chance of accidental or hijacked deletions
in shared admin sessions.

## Initial database setup (PostgreSQL)

Before running the app for the first time, create the database user and schema.
You can run the following commands as a Postgres superuser:

```sql
CREATE USER wts_user WITH PASSWORD 'changeme';
CREATE DATABASE wts_platform OWNER wts_user;
GRANT ALL PRIVILEGES ON DATABASE wts_platform TO wts_user;
```

Update the values to match your `.env` (or `DATABASE_URL`) if you use different
credentials.

## Which entrypoint should I use?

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
