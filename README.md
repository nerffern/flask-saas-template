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

## Database notes (PostgreSQL)

The app is designed to connect to PostgreSQL. A future startup step will create
the target database if it does not already exist. For now, ensure the database
is available and credentials are correct in `.env`.

**Placeholder (planned):** automatic database creation + migrations on startup
will live here once the database layer is added.

## Production

```bash
gunicorn wsgi:app
```
