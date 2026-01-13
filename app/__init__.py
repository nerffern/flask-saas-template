"""Application factory for the WTS Flask app."""

from flask import Flask

from app.config import DevelopmentConfig
from app.blueprints.main import main_blueprint


def create_app(config_object=DevelopmentConfig) -> Flask:
    """Create and configure the Flask application.

    Keeping the app creation in a factory allows blueprints and extensions
    to be registered cleanly as the codebase grows.
    """

    app = Flask(
        __name__,
        static_folder="../static",
        template_folder="templates",
    )

    # Load configuration from the provided config object.
    app.config.from_object(config_object)

    # Register the main blueprint (future blueprints can follow this pattern).
    app.register_blueprint(main_blueprint)

    return app
