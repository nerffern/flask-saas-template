"""API blueprint for JSON endpoints.

This module is a scaffold for future REST/GraphQL endpoints. It includes a
simple health check so you can validate routing and monitoring quickly.
"""

from flask import Blueprint, jsonify

api_blueprint = Blueprint("api", __name__, url_prefix="/api")


@api_blueprint.route("/health")
def health():
    """Basic health check endpoint for monitoring."""

    return jsonify(status="ok")
