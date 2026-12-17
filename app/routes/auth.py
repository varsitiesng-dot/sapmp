from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_user, logout_user, login_required, current_user

from app.models import db, User, AuditLog

auth_bp = Blueprint("auth", __name__)


def _log(user_id, action, details=""):
    db.session.add(AuditLog(
        user_id=user_id, action=action, details=details,
        ip_address=request.remote_addr,
    ))
    db.session.commit()


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))

    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        matric_no = request.form.get("matric_or_staff_no", "").strip()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")
        role = request.form.get("role", "student")
        level = request.form.get("level", "").strip()

        if not all([full_name, email, password]):
            flash("Full name, email, and password are required.", "danger")
            return render_template("auth/register.html")

        if password != confirm:
            flash("Passwords do not match.", "danger")
            return render_template("auth/register.html")

        if len(password) < 8:
            flash("Password must be at least 8 characters long.", "danger")
            return render_template("auth/register.html")

        if User.query.filter_by(email=email).first():
            flash("An account with that email already exists.", "danger")
            return render_template("auth/register.html")

        if role not in ("student", "supervisor"):
            role = "student"  # admin accounts are provisioned separately

        user = User(
            full_name=full_name,
            email=email,
            matric_or_staff_no=matric_no or None,
            role=role,
            level=level if role == "student" else None,
        )
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        _log(user.id, "account_registered", f"role={role}")

        flash("Account created successfully. Please log in.", "success")
        return redirect(url_for("auth.login"))

    return render_template("auth/register.html")


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        user = User.query.filter_by(email=email).first()
        if user is None or not user.check_password(password):
            flash("Invalid email or password.", "danger")
            _log(None, "login_failed", f"email={email}")
            return render_template("auth/login.html")

        if not user.is_active_account:
            flash("This account has been deactivated. Contact the admin.", "danger")
            return render_template("auth/login.html")

        login_user(user)
        _log(user.id, "login_success")
        flash(f"Welcome back, {user.full_name.split()[0]}.", "success")
        return redirect(url_for("main.dashboard"))

    return render_template("auth/login.html")


@auth_bp.route("/logout")
@login_required
def logout():
    _log(current_user.id, "logout")
    logout_user()
    flash("You have been logged out.", "info")
    return redirect(url_for("auth.login"))
