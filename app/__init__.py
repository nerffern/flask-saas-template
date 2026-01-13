"""Application factory for the WTS Flask app."""

import logging
import os

from flask import Flask

from app.config import DevelopmentConfig
from app.blueprints.main import main_blueprint


def _load_dotenv_if_available() -> bool:
    """Attempt to load a .env file if python-dotenv is installed.

    Returns True when a .env file was found and loaded, otherwise False.
    """

    try:
        from dotenv import load_dotenv
    except ImportError:  # pragma: no cover - optional dependency
        return False

    return load_dotenv()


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

    # Log whether dotenv was used so operators can confirm configuration source.
    app.logger.setLevel(logging.INFO)
    app.logger.info("Dotenv loaded: %s", dotenv_loaded)

    return app
