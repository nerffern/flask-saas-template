# wts-platform

WTS – Work Time Services - Multi-tenant work sheet & overtime management system.

## Local development

```bash
python run.py
```

Create a `.env` file to store environment-specific settings such as database
credentials and secret keys.

## Production

```bash
gunicorn wsgi:app
```
