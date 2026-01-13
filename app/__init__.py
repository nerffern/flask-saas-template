"""Application factory for the Flask SaaS template app."""

import importlib
import logging
import os

from flask import Flask, render_template, request
from flask_wtf.csrf import CSRFProtect
from werkzeug.middleware.proxy_fix import ProxyFix

from app.blueprints.auth import auth_blueprint
from app.blueprints.main import main_blueprint
from app.blueprints.api import api_blueprint
from app.config import DevelopmentConfig
from app.startup import run_startup_checks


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


def _build_csp(app: Flask) -> str:
    """Build a CSP string based on environment-specific settings."""

    allow_inline = app.config.get("CSP_ALLOW_INLINE_SCRIPTS", False)
    script_src = "'self'{}".format(" 'unsafe-inline'" if allow_inline else "")

    return (
        "default-src 'self'; "
        f"script-src {script_src}; "
        "style-src 'self'; "
        "img-src 'self' data:; "
        "connect-src 'self'; "
        "manifest-src 'self'; "
        "worker-src 'self'; "
        "object-src 'none'; "
        "base-uri 'self'; "
        "frame-ancestors 'none';"
    )


def _apply_security_headers(app: Flask) -> None:
    """Apply security headers for CSP, HSTS, and related settings."""

    @app.after_request
    def add_security_headers(response):  # type: ignore[override]
        csp = _build_csp(app)
        if app.config.get("CSP_REPORT_ONLY", False):
            response.headers["Content-Security-Policy-Report-Only"] = csp
        else:
            response.headers["Content-Security-Policy"] = csp

        if not app.debug:
            hsts = f"max-age={app.config.get('HSTS_MAX_AGE', 0)}"
            if app.config.get("HSTS_INCLUDE_SUBDOMAINS", False):
                hsts += "; includeSubDomains"
            if app.config.get("HSTS_PRELOAD", False):
                hsts += "; preload"
            response.headers["Strict-Transport-Security"] = hsts

        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        return response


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

    # Allow environment overrides for CSP toggles.
    if "CSP_REPORT_ONLY" in os.environ:
        app.config["CSP_REPORT_ONLY"] = os.getenv("CSP_REPORT_ONLY", "false").lower() in {
            "true",
            "1",
            "yes",
        }
    if "CSP_ALLOW_INLINE_SCRIPTS" in os.environ:
        app.config["CSP_ALLOW_INLINE_SCRIPTS"] = os.getenv(
            "CSP_ALLOW_INLINE_SCRIPTS", "false"
        ).lower() in {"true", "1", "yes"}

    # Store a flag for debugging when .env values were applied.
    app.config["DOTENV_LOADED"] = dotenv_loaded
    # CSRF protection is enabled by default to protect session-authenticated forms.
    # Set WTS_CSRF_ENABLED=false (or CSRF_ENABLED=false) in tests to disable.
    app.config.setdefault("CSRF_ENABLED", True)
    if "WTS_CSRF_ENABLED" in os.environ:
        app.config["CSRF_ENABLED"] = os.getenv("WTS_CSRF_ENABLED", "true").lower() in {
            "true",
            "1",
            "yes",
        }
    if "CSRF_ENABLED" in os.environ:
        app.config["CSRF_ENABLED"] = os.getenv("CSRF_ENABLED", "true").lower() in {
            "true",
            "1",
            "yes",
        }

    # Register the main blueprint (future blueprints can follow this pattern).
    app.register_blueprint(main_blueprint)
    app.register_blueprint(auth_blueprint)
    app.register_blueprint(api_blueprint)

    # Enable CSRF protection for session-backed forms. API endpoints should
    # remain JSON-only, so we explicitly exempt the API blueprint.
    if app.config["CSRF_ENABLED"]:
        csrf = CSRFProtect(app)
        csrf.exempt(api_blueprint)

    startup_errors = run_startup_checks()
    app.config["STARTUP_ERRORS"] = startup_errors

    if startup_errors:
        app.logger.error("Startup validation failed: %s", startup_errors)

        @app.before_request
        def block_requests_during_startup_failure():  # type: ignore[override]
            """Block requests when startup validation fails."""

            if request.path == "/health":
                return None
            return render_template("startup_error.html", errors=startup_errors), 503

    _apply_proxy_fix(app)
    _apply_security_headers(app)

    # Log whether dotenv was used so operators can confirm configuration source.
    app.logger.setLevel(logging.INFO)
    app.logger.info("Dotenv loaded: %s", dotenv_loaded)

    return app
