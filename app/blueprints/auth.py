"""Authentication-related routes (login, logout, password reset).

This blueprint is intentionally minimal for now. It provides a clear place for
future auth endpoints and lets the service worker skip caching these routes.
"""

from flask import Blueprint, render_template

auth_blueprint = Blueprint("auth", __name__, url_prefix="/auth")


@auth_blueprint.route("/login")
def login():
    """Placeholder login page (replace with real auth logic later)."""

    return render_template("auth/login.html")
