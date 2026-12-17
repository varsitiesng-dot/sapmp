from flask import Blueprint, render_template, redirect, url_for
from flask_login import login_required, current_user

from app.models import Notification, db

main_bp = Blueprint("main", __name__)


@main_bp.route("/")
def index():
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))
    return render_template("index.html")


@main_bp.route("/dashboard")
@login_required
def dashboard():
    if current_user.role == "student":
        return redirect(url_for("student.dashboard"))
    elif current_user.role == "supervisor":
        return redirect(url_for("supervisor.dashboard"))
    elif current_user.role == "admin":
        return redirect(url_for("admin.dashboard"))
    return redirect(url_for("auth.login"))


@main_bp.route("/notifications")
@login_required
def notifications():
    notes = Notification.query.filter_by(user_id=current_user.id) \
        .order_by(Notification.created_at.desc()).all()
    return render_template("notifications.html", notes=notes)


@main_bp.route("/notifications/<int:note_id>/read")
@login_required
def mark_read(note_id):
    note = Notification.query.get_or_404(note_id)
    if note.user_id == current_user.id:
        note.is_read = True
        db.session.commit()
    return redirect(url_for("main.notifications"))
