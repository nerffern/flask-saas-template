"""Application factory for the WTS Flask app."""

import importlib
import logging
import os

from flask import Flask
from werkzeug.middleware.proxy_fix import ProxyFix

from app.blueprints.main import main_blueprint
from app.config import DevelopmentConfig


def _load_dotenv_if_available() -> bool:
    """Attempt to load a .env file if python-dotenv is installed.

    Returns True when a .env file was found and loaded, otherwise False.
    """

    if importlib.util.find_spec("dotenv") is None:
        return False

    load_dotenv = importlib.import_module("dotenv").load_dotenv
    return load_dotenv()


def _apply_proxy_fix(app: Flask) -> None:
    """Apply ProxyFix when running behind a reverse proxy."""

    if os.getenv("WTS_PROXY_FIX", "false").lower() not in {"true", "1", "yes"}:
        return

    # Each X_* value is the number of proxies that set the header.
    # Keep these at 1 unless your request chain is more complex.
    x_for = int(os.getenv("WTS_PROXY_FIX_X_FOR", "1"))
    x_proto = int(os.getenv("WTS_PROXY_FIX_X_PROTO", "1"))
    x_host = int(os.getenv("WTS_PROXY_FIX_X_HOST", "1"))
    x_port = int(os.getenv("WTS_PROXY_FIX_X_PORT", "1"))
    x_prefix = int(os.getenv("WTS_PROXY_FIX_X_PREFIX", "1"))

    app.wsgi_app = ProxyFix(
        app.wsgi_app,
        x_for=x_for,
        x_proto=x_proto,
        x_host=x_host,
        x_port=x_port,
        x_prefix=x_prefix,
    )
    app.logger.info(
        "ProxyFix enabled (x_for=%s, x_proto=%s, x_host=%s, x_port=%s, x_prefix=%s)",
        x_for,
        x_proto,
        x_host,
        x_port,
        x_prefix,
    )


def create_app(config_object=DevelopmentConfig) -> Flask:
    """Create and configure the Flask application.

    Keeping the app creation in a factory allows blueprints and extensions
    to be registered cleanly as the codebase grows.
    """

    dotenv_loaded = _load_dotenv_if_available()
    os.environ.setdefault("WTS_DOTENV_LOADED", str(dotenv_loaded))

    app = Flask(
        __name__,
        static_folder="../static",
        template_folder="templates",
    )

    # Load configuration from the provided config object.
    app.config.from_object(config_object)

    # Store a flag for debugging when .env values were applied.
    app.config["DOTENV_LOADED"] = dotenv_loaded

    # Register the main blueprint (future blueprints can follow this pattern).
    app.register_blueprint(main_blueprint)

    _apply_proxy_fix(app)

    # Log whether dotenv was used so operators can confirm configuration source.
    app.logger.setLevel(logging.INFO)
    app.logger.info("Dotenv loaded: %s", dotenv_loaded)

    return app
