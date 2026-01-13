"""Local development entrypoint for Flask."""

from app import create_app
from app.config import DevelopmentConfig

# Flask's built-in server is fine for local iteration.
# Use wsgi.py (Gunicorn) for production.
app = create_app(DevelopmentConfig)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
