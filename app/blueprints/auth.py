"""Authentication, authorization, and admin UI routes."""

from __future__ import annotations

from functools import wraps
from typing import Callable, Dict, Optional

from flask import (
    Blueprint,
    flash,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from sqlalchemy import text
from werkzeug.security import check_password_hash, generate_password_hash

from app.db import get_connection

auth_blueprint = Blueprint("auth", __name__, url_prefix="/auth")

# CSRF protection is enforced globally by Flask-WTF. We include tokens in
# every HTML form so browser-based POSTs are protected from cross-site attacks.


def _fetch_user_by_username(username: str) -> Optional[Dict[str, str]]:
    """Fetch a user record with role details by username."""

    with get_connection() as connection:
        # We join roles to avoid a second query later in the login flow.
        return (
            connection.execute(
                text(
                    """
                    SELECT web_users.id,
                           web_users.username,
                           web_users.password,
                           web_users.enabled,
                           web_users.must_change_password,
                           roles.id AS role_id,
                           roles.name AS role_name,
                           roles.enabled AS role_enabled,
                           roles.is_system AS role_is_system
                    FROM web_users
                    JOIN roles ON web_users.role_id = roles.id
                    WHERE web_users.username = :username
                    """
                ),
                {"username": username},
            )
            .mappings()
            .first()
        )


def _fetch_user_by_id(user_id: int) -> Optional[Dict[str, str]]:
    """Fetch a user record with role details by id."""

    with get_connection() as connection:
        # This query powers session hydration so we can show role-aware UI.
        return (
            connection.execute(
                text(
                    """
                    SELECT web_users.id,
                           web_users.username,
                           web_users.enabled,
                           web_users.must_change_password,
                           roles.id AS role_id,
                           roles.name AS role_name,
                           roles.enabled AS role_enabled,
                           roles.is_system AS role_is_system
                    FROM web_users
                    JOIN roles ON web_users.role_id = roles.id
                    WHERE web_users.id = :user_id
                    """
                ),
                {"user_id": user_id},
            )
            .mappings()
            .first()
        )


def _fetch_roles() -> list[Dict[str, str]]:
    """Return all roles sorted alphabetically for admin UI usage."""

    with get_connection() as connection:
        # Admin pages need a full list to populate dropdowns and tables.
        return (
            connection.execute(
                text(
                    """
                    SELECT id, name, description, is_system, enabled, created_at
                    FROM roles
                    ORDER BY name
                    """
                )
            )
            .mappings()
            .all()
        )


def _fetch_user_password_hash(user_id: int) -> Optional[str]:
    """Return the password hash for a user.

    We keep this separate so destructive actions can re-check the current
    admin password without reloading the full user profile.
    """

    with get_connection() as connection:
        result = connection.execute(
            text("SELECT password FROM web_users WHERE id = :user_id"),
            {"user_id": user_id},
        ).mappings().first()
    if not result:
        return None
    return result["password"]


def _admin_password_matches(current_user: Dict[str, str], password: str) -> bool:
    """Confirm the current admin password for destructive actions."""

    password_hash = _fetch_user_password_hash(int(current_user["id"]))
    if not password_hash:
        return False
    return check_password_hash(password_hash, password)


def _is_password_strong(password: str) -> bool:
    """Basic password strength validation.

    The rules are intentionally simple for a starter template:
    - At least 8 characters
    - Contains both letters and numbers
    """

    if len(password) < 8:
        return False
    has_letter = any(char.isalpha() for char in password)
    has_number = any(char.isdigit() for char in password)
    return has_letter and has_number


@auth_blueprint.before_app_request
def load_logged_in_user() -> None:
    """Load the logged-in user from the session into ``g`` for convenience."""

    user_id = session.get("user_id")
    if user_id is None:
        g.current_user = None
        return

    # This keeps templates and routes simple: use g.current_user everywhere.
    user = _fetch_user_by_id(int(user_id))
    # Immediate session invalidation is required so disabling or deleting a user
    # (or disabling a role) revokes access without waiting for session expiry.
    if not user or not user["enabled"] or not user["role_enabled"]:
        session.clear()
        g.current_user = None
        return

    g.current_user = user


@auth_blueprint.before_app_request
def enforce_password_change() -> Optional[object]:
    """Force password change when the user is flagged.

    This keeps sensitive accounts from browsing the app until they update
    the bootstrap or recovery password.
    """

    user = g.get("current_user")
    if not user or not user.get("must_change_password"):
        return None

    # Allow only the change-password flow (and logout) until the flag clears.
    allowed_endpoints = {"auth.change_password", "auth.logout", "static"}
    if request.endpoint in allowed_endpoints:
        return None

    return redirect(url_for("auth.change_password"))


def login_required(view: Callable) -> Callable:
    """Require a logged-in user before accessing the route."""

    @wraps(view)
    def wrapped_view(**kwargs):
        # If no session is present, redirect to the login page.
        if g.get("current_user") is None:
            flash("Please sign in to continue.", "warning")
            return redirect(url_for("auth.login"))
        return view(**kwargs)

    return wrapped_view


def role_required(*role_names: str) -> Callable:
    """Require the current user to have one of the provided role names."""

    def decorator(view: Callable) -> Callable:
        @wraps(view)
        def wrapped_view(**kwargs):
            user = g.get("current_user")
            if user is None:
                flash("Please sign in to continue.", "warning")
                return redirect(url_for("auth.login"))

            # The role check is by name to keep it readable for beginners.
            if user["role_name"] not in role_names:
                flash("You do not have permission to access that page.", "danger")
                return redirect(url_for("main.home"))
            return view(**kwargs)

        return wrapped_view

    return decorator


@auth_blueprint.route("/login", methods=["GET", "POST"])
def login():
    """Handle login using database-backed credentials."""

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        # Pull the user + role data and validate account/role status.
        user = _fetch_user_by_username(username)
        if not user or not user["enabled"] or not user["role_enabled"]:
            flash("Invalid credentials or disabled account.", "danger")
            return render_template("auth/login.html")

        # Use Werkzeug's password hash verification for safe comparisons.
        if not check_password_hash(user["password"], password):
            flash("Invalid credentials.", "danger")
            return render_template("auth/login.html")

        # Store just the user id in the session for minimal exposure.
        session.clear()
        session["user_id"] = user["id"]
        if user.get("must_change_password"):
            flash("Please update your password to continue.", "warning")
            return redirect(url_for("auth.change_password"))

        flash("Welcome back!", "success")
        return redirect(url_for("main.home"))

    return render_template("auth/login.html")


@auth_blueprint.route("/logout")
@login_required
def logout():
    """Clear the session and sign the user out."""

    session.clear()
    flash("You have been signed out.", "info")
    return redirect(url_for("auth.login"))


@auth_blueprint.route("/change-password", methods=["GET", "POST"])
@login_required
def change_password():
    """Force the current user to update their password."""

    if request.method == "POST":
        current_password = request.form.get("current_password", "")
        new_password = request.form.get("new_password", "")

        if not _is_password_strong(new_password):
            flash("Password must be at least 8 characters and include letters and numbers.", "danger")
            return render_template("auth/change_password.html")

        user = g.get("current_user")
        if not user:
            flash("Please sign in again.", "warning")
            return redirect(url_for("auth.login"))

        password_hash = _fetch_user_password_hash(int(user["id"]))
        if not password_hash or not check_password_hash(password_hash, current_password):
            flash("Current password is incorrect.", "danger")
            return render_template("auth/change_password.html")

        with get_connection() as connection:
            connection.execute(
                text(
                    """
                    UPDATE web_users
                    SET password = :password,
                        must_change_password = FALSE
                    WHERE id = :user_id
                    """
                ),
                {
                    "password": generate_password_hash(new_password),
                    "user_id": user["id"],
                },
            )

        flash("Password updated successfully.", "success")
        return redirect(url_for("main.home"))

    return render_template("auth/change_password.html")


@auth_blueprint.route("/admin")
@login_required
@role_required("admin")
def admin_dashboard():
    """Landing page for admin-only tooling."""

    # This page links to user and role management.
    return render_template("auth/admin/dashboard.html")


@auth_blueprint.route("/admin/users")
@login_required
@role_required("admin")
def admin_users():
    """List and manage users."""

    # Joining roles gives us each user's role name in one query.
    with get_connection() as connection:
        users = (
            connection.execute(
                text(
                    """
                    SELECT web_users.id,
                           web_users.username,
                           web_users.enabled,
                           web_users.created_at,
                           roles.name AS role_name,
                           roles.id AS role_id,
                           roles.is_system AS role_is_system
                    FROM web_users
                    JOIN roles ON web_users.role_id = roles.id
                    ORDER BY web_users.username
                    """
                )
            )
            .mappings()
            .all()
        )

    return render_template(
        "auth/admin/users.html",
        users=users,
        roles=_fetch_roles(),
    )


@auth_blueprint.route("/admin/users/create", methods=["POST"])
@login_required
@role_required("admin")
def admin_users_create():
    """Create a new user from the admin console."""

    username = request.form.get("username", "").strip()
    password = request.form.get("password", "")
    role_id = request.form.get("role_id", type=int)
    enabled = request.form.get("enabled") == "on"

    # Early validation keeps the form feedback friendly.
    if not username or not password or not role_id:
        flash("Username, password, and role are required.", "danger")
        return redirect(url_for("auth.admin_users"))

    if not _is_password_strong(password):
        flash("Password must be at least 8 characters and include letters and numbers.", "danger")
        return redirect(url_for("auth.admin_users"))

    with get_connection() as connection:
        # Prevent duplicate usernames to preserve unique constraint clarity.
        existing = connection.execute(
            text("SELECT id FROM web_users WHERE username = :username"),
            {"username": username},
        ).mappings().first()
        if existing:
            flash("That username is already in use.", "danger")
            return redirect(url_for("auth.admin_users"))

        # Avoid assigning disabled roles to new users.
        role = connection.execute(
            text("SELECT id, enabled FROM roles WHERE id = :role_id"),
            {"role_id": role_id},
        ).mappings().first()
        if not role or not role["enabled"]:
            flash("Selected role is not available.", "danger")
            return redirect(url_for("auth.admin_users"))

        connection.execute(
            text(
                """
                INSERT INTO web_users (username, password, role_id, enabled)
                VALUES (:username, :password, :role_id, :enabled)
                """
            ),
            {
                "username": username,
                "password": generate_password_hash(password),
                "role_id": role_id,
                "enabled": enabled,
            },
        )

    flash("User created successfully.", "success")
    return redirect(url_for("auth.admin_users"))


@auth_blueprint.route("/admin/users/<int:user_id>/toggle", methods=["POST"])
@login_required
@role_required("admin")
def admin_users_toggle(user_id: int):
    """Enable or disable a user account."""

    with get_connection() as connection:
        # Toggle the existing enabled flag.
        user = connection.execute(
            text("SELECT enabled FROM web_users WHERE id = :user_id"),
            {"user_id": user_id},
        ).mappings().first()
        if not user:
            flash("User not found.", "danger")
            return redirect(url_for("auth.admin_users"))

        connection.execute(
            text("UPDATE web_users SET enabled = :enabled WHERE id = :user_id"),
            {"enabled": not user["enabled"], "user_id": user_id},
        )

    flash("User status updated.", "success")
    return redirect(url_for("auth.admin_users"))


@auth_blueprint.route("/admin/users/<int:user_id>/role", methods=["POST"])
@login_required
@role_required("admin")
def admin_users_role(user_id: int):
    """Assign a new role to a user."""

    role_id = request.form.get("role_id", type=int)
    if not role_id:
        flash("Role selection required.", "danger")
        return redirect(url_for("auth.admin_users"))

    current_user = g.get("current_user")
    if current_user and current_user["id"] == user_id:
        # Admins cannot remove their own admin role.
        with get_connection() as connection:
            role = connection.execute(
                text("SELECT name FROM roles WHERE id = :role_id"),
                {"role_id": role_id},
            ).mappings().first()
            if role and role["name"] != "admin":
                flash("You cannot remove your own admin role.", "danger")
                return redirect(url_for("auth.admin_users"))

    with get_connection() as connection:
        # Only allow switching to enabled roles.
        role = connection.execute(
            text("SELECT id, enabled FROM roles WHERE id = :role_id"),
            {"role_id": role_id},
        ).mappings().first()
        if not role or not role["enabled"]:
            flash("Selected role is not available.", "danger")
            return redirect(url_for("auth.admin_users"))

        connection.execute(
            text("UPDATE web_users SET role_id = :role_id WHERE id = :user_id"),
            {"role_id": role_id, "user_id": user_id},
        )

    flash("User role updated.", "success")
    return redirect(url_for("auth.admin_users"))


@auth_blueprint.route("/admin/users/<int:user_id>/password", methods=["POST"])
@login_required
@role_required("admin")
def admin_users_password(user_id: int):
    """Reset a user's password."""

    password = request.form.get("password", "")
    # Keep password rules consistent with user creation.
    if not _is_password_strong(password):
        flash("Password must be at least 8 characters and include letters and numbers.", "danger")
        return redirect(url_for("auth.admin_users"))

    with get_connection() as connection:
        connection.execute(
            text("UPDATE web_users SET password = :password WHERE id = :user_id"),
            {"password": generate_password_hash(password), "user_id": user_id},
        )

    flash("Password updated.", "success")
    return redirect(url_for("auth.admin_users"))


@auth_blueprint.route("/admin/users/<int:user_id>/delete", methods=["POST"])
@login_required
@role_required("admin")
def admin_users_delete(user_id: int):
    """Delete a user account after confirming admin credentials."""

    current_user = g.get("current_user")
    if not current_user:
        flash("Please sign in again.", "warning")
        return redirect(url_for("auth.login"))

    if current_user["id"] == user_id:
        flash("You cannot delete your own account.", "danger")
        return redirect(url_for("auth.admin_users"))

    admin_password = request.form.get("admin_password", "")
    # Require password confirmation for destructive actions to reduce mistakes.
    if not admin_password or not _admin_password_matches(current_user, admin_password):
        flash("Admin password confirmation failed.", "danger")
        return redirect(url_for("auth.admin_users"))

    with get_connection() as connection:
        existing = connection.execute(
            text("SELECT id FROM web_users WHERE id = :user_id"),
            {"user_id": user_id},
        ).mappings().first()
        if not existing:
            flash("User not found.", "danger")
            return redirect(url_for("auth.admin_users"))

        connection.execute(
            text("DELETE FROM web_users WHERE id = :user_id"),
            {"user_id": user_id},
        )

    flash("User deleted.", "success")
    return redirect(url_for("auth.admin_users"))


@auth_blueprint.route("/admin/roles")
@login_required
@role_required("admin")
def admin_roles():
    """List and manage roles."""

    # The template renders the table and provides edit/toggle actions.
    return render_template("auth/admin/roles.html", roles=_fetch_roles())


@auth_blueprint.route("/admin/roles/create", methods=["POST"])
@login_required
@role_required("admin")
def admin_roles_create():
    """Create a custom role."""

    name = request.form.get("name", "").strip().lower()
    description = request.form.get("description", "").strip()
    # Role names are stored in lowercase for consistency.
    if not name:
        flash("Role name is required.", "danger")
        return redirect(url_for("auth.admin_roles"))

    with get_connection() as connection:
        # Prevent duplicate roles to keep permissions clear.
        existing = connection.execute(
            text("SELECT id FROM roles WHERE name = :name"),
            {"name": name},
        ).mappings().first()
        if existing:
            flash("That role already exists.", "danger")
            return redirect(url_for("auth.admin_roles"))

        connection.execute(
            text(
                """
                INSERT INTO roles (name, description, is_system, enabled)
                VALUES (:name, :description, FALSE, TRUE)
                """
            ),
            {"name": name, "description": description},
        )

    flash("Role created.", "success")
    return redirect(url_for("auth.admin_roles"))


@auth_blueprint.route("/admin/roles/<int:role_id>/edit", methods=["POST"])
@login_required
@role_required("admin")
def admin_roles_edit(role_id: int):
    """Update role description."""

    description = request.form.get("description", "").strip()
    with get_connection() as connection:
        connection.execute(
            text("UPDATE roles SET description = :description WHERE id = :role_id"),
            {"description": description, "role_id": role_id},
        )

    flash("Role updated.", "success")
    return redirect(url_for("auth.admin_roles"))


@auth_blueprint.route("/admin/roles/<int:role_id>/toggle", methods=["POST"])
@login_required
@role_required("admin")
def admin_roles_toggle(role_id: int):
    """Enable or disable a custom role."""

    with get_connection() as connection:
        # System roles are protected and cannot be disabled.
        role = connection.execute(
            text("SELECT enabled, is_system FROM roles WHERE id = :role_id"),
            {"role_id": role_id},
        ).mappings().first()
        if not role:
            flash("Role not found.", "danger")
            return redirect(url_for("auth.admin_roles"))

        if role["is_system"]:
            flash("System roles cannot be disabled.", "warning")
            return redirect(url_for("auth.admin_roles"))

        connection.execute(
            text("UPDATE roles SET enabled = :enabled WHERE id = :role_id"),
            {"enabled": not role["enabled"], "role_id": role_id},
        )

    flash("Role status updated.", "success")
    return redirect(url_for("auth.admin_roles"))


@auth_blueprint.route("/admin/roles/<int:role_id>/delete", methods=["POST"])
@login_required
@role_required("admin")
def admin_roles_delete(role_id: int):
    """Delete a custom role after confirming admin credentials."""

    current_user = g.get("current_user")
    if not current_user:
        flash("Please sign in again.", "warning")
        return redirect(url_for("auth.login"))

    admin_password = request.form.get("admin_password", "")
    # Require password confirmation for destructive actions to reduce mistakes.
    if not admin_password or not _admin_password_matches(current_user, admin_password):
        flash("Admin password confirmation failed.", "danger")
        return redirect(url_for("auth.admin_roles"))

    with get_connection() as connection:
        role = connection.execute(
            text("SELECT is_system FROM roles WHERE id = :role_id"),
            {"role_id": role_id},
        ).mappings().first()
        if not role:
            flash("Role not found.", "danger")
            return redirect(url_for("auth.admin_roles"))

        if role["is_system"]:
            flash("System roles cannot be deleted.", "warning")
            return redirect(url_for("auth.admin_roles"))

        assigned_users = connection.execute(
            text("SELECT COUNT(*) AS count FROM web_users WHERE role_id = :role_id"),
            {"role_id": role_id},
        ).mappings().first()
        if assigned_users and assigned_users["count"] > 0:
            flash("Reassign users before deleting this role.", "warning")
            return redirect(url_for("auth.admin_roles"))

        connection.execute(
            text("DELETE FROM roles WHERE id = :role_id"),
            {"role_id": role_id},
        )

    flash("Role deleted.", "success")
    return redirect(url_for("auth.admin_roles"))
