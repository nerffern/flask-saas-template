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

## Production

```bash
gunicorn wsgi:app
```
