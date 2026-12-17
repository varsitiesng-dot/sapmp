from flask import Blueprint, render_template, request, redirect, url_for, flash, abort
from flask_login import login_required, current_user

from app.models import db, User, Topic, Document, SimilarityReport, AuditLog
from app.services import recommendation

admin_bp = Blueprint("admin", __name__)


def _require_admin():
    if current_user.role != "admin":
        abort(403)


@admin_bp.route("/dashboard")
@login_required
def dashboard():
    _require_admin()
    stats = {
        "total_students": User.query.filter_by(role="student").count(),
        "total_supervisors": User.query.filter_by(role="supervisor").count(),
        "total_topics": Topic.query.count(),
        "pending_topics": Topic.query.filter_by(status="pending").count(),
        "approved_topics": Topic.query.filter_by(status="approved").count(),
        "rejected_topics": Topic.query.filter_by(status="rejected").count(),
        "total_documents": Document.query.count(),
        "high_similarity_flags": SimilarityReport.query.filter(
            SimilarityReport.overall_score >= 0.75).count(),
    }

    all_topics = Topic.query.all()
    topics_payload = [{"id": t.id, "title": t.title} for t in all_topics]
    underresearched = recommendation.identify_underresearched_areas(topics_payload)

    recent_logs = AuditLog.query.order_by(AuditLog.created_at.desc()).limit(15).all()

    return render_template("admin/dashboard.html", stats=stats,
                            underresearched=underresearched, recent_logs=recent_logs)


@admin_bp.route("/users")
@login_required
def users():
    _require_admin()
    role_filter = request.args.get("role", "")
    query = User.query
    if role_filter:
        query = query.filter_by(role=role_filter)
    all_users = query.order_by(User.created_at.desc()).all()
    return render_template("admin/users.html", users=all_users, role_filter=role_filter)


@admin_bp.route("/users/<int:user_id>/toggle-active", methods=["POST"])
@login_required
def toggle_active(user_id):
    _require_admin()
    user = User.query.get_or_404(user_id)
    if user.id == current_user.id:
        flash("You cannot deactivate your own account.", "danger")
        return redirect(url_for("admin.users"))
    user.is_active_account = not user.is_active_account
    db.session.commit()
    db.session.add(AuditLog(user_id=current_user.id,
                             action="user_toggled_active",
                             details=f"target_user={user.id}, active={user.is_active_account}"))
    db.session.commit()
    flash(f"{user.full_name} is now {'active' if user.is_active_account else 'deactivated'}.",
          "success")
    return redirect(url_for("admin.users"))


@admin_bp.route("/users/<int:user_id>/role", methods=["POST"])
@login_required
def change_role(user_id):
    _require_admin()
    user = User.query.get_or_404(user_id)
    new_role = request.form.get("role")
    if new_role not in ("student", "supervisor", "admin"):
        flash("Invalid role.", "danger")
        return redirect(url_for("admin.users"))
    user.role = new_role
    db.session.commit()
    flash(f"{user.full_name}'s role updated to {new_role}.", "success")
    return redirect(url_for("admin.users"))


@admin_bp.route("/topics")
@login_required
def topics():
    _require_admin()
    status_filter = request.args.get("status", "")
    query = Topic.query
    if status_filter:
        query = query.filter_by(status=status_filter)
    all_topics = query.order_by(Topic.created_at.desc()).all()
    return render_template("admin/topics.html", topics=all_topics, status_filter=status_filter)


@admin_bp.route("/similarity-reports")
@login_required
def similarity_reports():
    _require_admin()
    reports = SimilarityReport.query.order_by(
        SimilarityReport.overall_score.desc()).limit(100).all()
    return render_template("admin/similarity_reports.html", reports=reports)


@admin_bp.route("/audit-log")
@login_required
def audit_log():
    _require_admin()
    logs = AuditLog.query.order_by(AuditLog.created_at.desc()).limit(300).all()
    return render_template("admin/audit_log.html", logs=logs)
