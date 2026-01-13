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

## Environment variables

All environment variables are documented in `.env.example`. This includes
Postgres connection details, Flask secrets, and optional reverse-proxy settings.
The app loads `.env` automatically if `python-dotenv` is installed and logs
whether the file was loaded at startup.

## Database notes (PostgreSQL)

The app is designed to connect to PostgreSQL. A future startup step will create
the target database if it does not already exist. For now, ensure the database
is available and credentials are correct in `.env`.

## Production

```bash
gunicorn wsgi:app
```
