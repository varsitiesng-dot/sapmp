from datetime import datetime

from flask import Blueprint, render_template, request, redirect, url_for, flash, abort
from flask_login import login_required, current_user

from app.models import db, Topic, AuditLog
from app.services.notify import notify

supervisor_bp = Blueprint("supervisor", __name__)


def _require_supervisor():
    if current_user.role != "supervisor":
        abort(403)


@supervisor_bp.route("/dashboard")
@login_required
def dashboard():
    _require_supervisor()
    pending = Topic.query.filter_by(supervisor_id=current_user.id, status="pending") \
        .order_by(Topic.created_at.desc()).all()
    approved = Topic.query.filter_by(supervisor_id=current_user.id, status="approved") \
        .order_by(Topic.reviewed_at.desc()).all()
    rejected = Topic.query.filter_by(supervisor_id=current_user.id, status="rejected") \
        .order_by(Topic.reviewed_at.desc()).all()
    return render_template("supervisor/dashboard.html", pending=pending,
                            approved=approved, rejected=rejected)


@supervisor_bp.route("/topics/<int:topic_id>")
@login_required
def review_topic(topic_id):
    _require_supervisor()
    topic = Topic.query.get_or_404(topic_id)
    if topic.supervisor_id != current_user.id:
        abort(403)
    return render_template("supervisor/review_topic.html", topic=topic)


@supervisor_bp.route("/topics/<int:topic_id>/decide", methods=["POST"])
@login_required
def decide_topic(topic_id):
    _require_supervisor()
    topic = Topic.query.get_or_404(topic_id)
    if topic.supervisor_id != current_user.id:
        abort(403)

    decision = request.form.get("decision")
    comment = request.form.get("comment", "").strip()

    if decision not in ("approved", "rejected"):
        flash("Invalid decision.", "danger")
        return redirect(url_for("supervisor.review_topic", topic_id=topic.id))

    topic.status = decision
    topic.supervisor_comment = comment
    topic.reviewed_at = datetime.utcnow()
    db.session.commit()

    db.session.add(AuditLog(user_id=current_user.id, action=f"topic_{decision}",
                             details=f"topic_id={topic.id}"))
    db.session.commit()

    verb = "approved" if decision == "approved" else "rejected"
    notify(topic.student_id,
           f"Your topic \"{topic.title[:50]}\" was {verb} by your supervisor.",
           link=url_for("student.view_topic", topic_id=topic.id))

    flash(f"Topic {verb}.", "success")
    return redirect(url_for("supervisor.dashboard"))


@supervisor_bp.route("/students")
@login_required
def my_students():
    _require_supervisor()
    topics = Topic.query.filter_by(supervisor_id=current_user.id).all()
    return render_template("supervisor/students.html", topics=topics)
