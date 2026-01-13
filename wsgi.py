"""WSGI entrypoint for production servers like gunicorn."""

from app import create_app
from app.config import ProductionConfig

# Create the app with production settings (Gunicorn entrypoint).
app = create_app(ProductionConfig)
