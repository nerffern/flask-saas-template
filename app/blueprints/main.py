"""Main blueprint for public-facing routes."""

from flask import (
    Blueprint,
    current_app,
    jsonify,
    make_response,
    render_template,
    send_from_directory,
)

main_blueprint = Blueprint("main", __name__)


@main_blueprint.route("/")
def home():
    """Render the primary marketing/landing page."""

    return render_template("index.html")


@main_blueprint.route("/offline")
def offline():
    """Simple offline fallback page used by the service worker."""

    return render_template("offline.html")


@main_blueprint.route("/manifest.json")
def manifest():
    """Serve the web app manifest from the static directory."""

    response = make_response(
        send_from_directory(current_app.static_folder, "manifest.json")
    )
    response.headers["Content-Type"] = "application/manifest+json"
    return response


@main_blueprint.route("/service-worker.js")
def service_worker():
    """Serve the service worker from the app root to control the full scope."""

    response = make_response(
        send_from_directory(current_app.static_folder, "js/service-worker.js")
    )
    # Service workers should bypass cache so updates are picked up quickly.
    response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    response.headers["Content-Type"] = "application/javascript"
    return response


@main_blueprint.route("/favicon.ico")
def favicon():
    """Expose the favicon in the expected root location."""

    return send_from_directory(current_app.static_folder, "icons/favicon.ico")


@main_blueprint.route("/health")
def health():
    """Lightweight health endpoint used by startup validation."""

    startup_errors = current_app.config.get("STARTUP_ERRORS", [])
    if startup_errors:
        return jsonify({"status": "error", "errors": startup_errors}), 503
    return jsonify({"status": "ok"}), 200
