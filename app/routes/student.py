import os
import uuid

from flask import (Blueprint, render_template, request, redirect, url_for,
                    flash, current_app, abort, send_from_directory)
from flask_login import login_required, current_user
from werkzeug.utils import secure_filename

from app.models import db, Topic, Document, User, SimilarityReport, AuditLog
from app.services import text_extraction, plagiarism, recommendation
from app.services.notify import notify

student_bp = Blueprint("student", __name__)


def _require_student():
    if current_user.role != "student":
        abort(403)


def _allowed_file(filename):
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    return ext in current_app.config["ALLOWED_EXTENSIONS"]


@student_bp.route("/dashboard")
@login_required
def dashboard():
    _require_student()
    topics = Topic.query.filter_by(student_id=current_user.id) \
        .order_by(Topic.created_at.desc()).all()
    return render_template("student/dashboard.html", topics=topics)


@student_bp.route("/topics/new", methods=["GET", "POST"])
@login_required
def submit_topic():
    _require_student()

    if request.method == "POST":
        title = request.form.get("title", "").strip()
        abstract = request.form.get("abstract", "").strip()
        supervisor_id = request.form.get("supervisor_id") or None

        if not title:
            flash("A project title is required.", "danger")
            return redirect(url_for("student.submit_topic"))

        existing = Topic.query.filter(Topic.status != "rejected").all()
        existing_payload = [{"id": t.id, "title": t.title} for t in existing]

        similar = recommendation.find_similar_topics(title, existing_payload, top_k=5)
        top_match = similar[0] if similar else None
        similarity_score = top_match["score"] if top_match else 0.0

        topic = Topic(
            title=title,
            abstract=abstract,
            student_id=current_user.id,
            supervisor_id=int(supervisor_id) if supervisor_id else None,
            similarity_score_at_submission=similarity_score,
            similar_topic_id=top_match["id"] if top_match and top_match["score"] >= 0.45 else None,
        )
        db.session.add(topic)
        db.session.commit()

        if topic.supervisor_id:
            notify(topic.supervisor_id,
                   f"New topic submitted for review: \"{title[:60]}\"",
                   link=url_for("supervisor.review_topic", topic_id=topic.id))

        db.session.add(AuditLog(user_id=current_user.id, action="topic_submitted",
                                 details=f"topic_id={topic.id}"))
        db.session.commit()

        if similarity_score >= 0.75:
            flash("Topic submitted, but it is very similar to an existing topic. "
                  "Your supervisor will review it closely.", "warning")
        else:
            flash("Topic submitted successfully and is pending supervisor review.", "success")

        return redirect(url_for("student.view_topic", topic_id=topic.id))

    supervisors = User.query.filter_by(role="supervisor", is_active_account=True).all()
    return render_template("student/submit_topic.html", supervisors=supervisors)


@student_bp.route("/topics/check-similarity", methods=["POST"])
@login_required
def check_similarity_ajax():
    """Live topic-uniqueness check used by the submission form before final save."""
    _require_student()
    title = request.json.get("title", "").strip() if request.is_json else ""
    if not title:
        return {"matches": []}

    existing = Topic.query.filter(Topic.status != "rejected").all()
    existing_payload = [{"id": t.id, "title": t.title} for t in existing]
    matches = recommendation.find_similar_topics(title, existing_payload, top_k=5)

    suggestions = []
    if matches and matches[0]["score"] >= 0.6:
        suggestions = recommendation.suggest_alternative_titles(title, matches[0]["title"])

    return {"matches": matches, "suggestions": suggestions}


@student_bp.route("/topics/<int:topic_id>")
@login_required
def view_topic(topic_id):
    _require_student()
    topic = Topic.query.get_or_404(topic_id)
    if topic.student_id != current_user.id:
        abort(403)
    return render_template("student/topic_detail.html", topic=topic)


@student_bp.route("/topics/<int:topic_id>/upload", methods=["POST"])
@login_required
def upload_document(topic_id):
    _require_student()
    topic = Topic.query.get_or_404(topic_id)
    if topic.student_id != current_user.id:
        abort(403)

    file = request.files.get("document")
    doc_type = request.form.get("doc_type", "report")

    if not file or file.filename == "":
        flash("No file selected.", "danger")
        return redirect(url_for("student.view_topic", topic_id=topic.id))

    if not _allowed_file(file.filename):
        flash("Only PDF and DOCX files are allowed.", "danger")
        return redirect(url_for("student.view_topic", topic_id=topic.id))

    safe_name = secure_filename(file.filename)
    unique_name = f"{uuid.uuid4().hex}_{safe_name}"
    dest_dir = os.path.join(current_app.config["UPLOAD_FOLDER"], str(current_user.id))
    os.makedirs(dest_dir, exist_ok=True)
    dest_path = os.path.join(dest_dir, unique_name)
    file.save(dest_path)

    try:
        raw_text = text_extraction.extract_text(dest_path)
    except Exception as exc:
        flash(f"Could not read the document: {exc}", "danger")
        os.remove(dest_path)
        return redirect(url_for("student.view_topic", topic_id=topic.id))

    document = Document(
        topic_id=topic.id,
        doc_type=doc_type,
        filename=safe_name,
        stored_path=dest_path,
        extracted_text=raw_text,
    )
    db.session.add(document)
    db.session.commit()

    # Run plagiarism check against the corpus of all other uploaded documents
    corpus = []
    other_docs = Document.query.filter(Document.id != document.id).all()
    for d in other_docs:
        corpus.append({"document_id": d.id, "text": d.extracted_text or ""})

    result = plagiarism.compare_against_corpus(raw_text, corpus)
    if result:
        import json
        report = SimilarityReport(
            document_id=document.id,
            matched_document_id=result.document_id,
            overall_score=result.overall_score,
            tfidf_score=result.tfidf_score,
            semantic_score=result.semantic_score,
            matched_sections=json.dumps([
                {"query": m.query_excerpt, "matched": m.matched_excerpt, "score": m.score}
                for m in result.matched_sections
            ]),
        )
        db.session.add(report)
        db.session.commit()

        band = plagiarism.classify_score(result.overall_score)
        if band == "high":
            flash(f"⚠ High similarity detected ({result.overall_score:.0%}) with an "
                  f"existing document. Your supervisor has been notified.", "danger")
            if topic.supervisor_id:
                notify(topic.supervisor_id,
                       f"High similarity ({result.overall_score:.0%}) detected in "
                       f"\"{topic.title[:50]}\", review recommended.",
                       link=url_for("supervisor.review_topic", topic_id=topic.id))
        elif band == "medium":
            flash(f"Document uploaded. Moderate similarity detected "
                  f"({result.overall_score:.0%}), flagged for review.", "warning")
        else:
            flash("Document uploaded. Similarity check passed with low overlap.", "success")
    else:
        flash("Document uploaded. No comparable documents in the archive yet.", "success")

    db.session.add(AuditLog(user_id=current_user.id, action="document_uploaded",
                             details=f"document_id={document.id}, topic_id={topic.id}"))
    db.session.commit()

    return redirect(url_for("student.view_topic", topic_id=topic.id))


@student_bp.route("/documents/<int:document_id>/report")
@login_required
def view_report(document_id):
    document = Document.query.get_or_404(document_id)
    topic = document.topic
    if current_user.role == "student" and topic.student_id != current_user.id:
        abort(403)
    if current_user.role == "supervisor" and topic.supervisor_id != current_user.id:
        abort(403)

    import json
    reports = SimilarityReport.query.filter_by(document_id=document_id).all()
    for r in reports:
        r.sections_parsed = json.loads(r.matched_sections) if r.matched_sections else []

    return render_template("shared/similarity_report.html", document=document,
                            topic=topic, reports=reports)


@student_bp.route("/documents/<int:document_id>/download")
@login_required
def download_document(document_id):
    document = Document.query.get_or_404(document_id)
    topic = document.topic
    allowed = (
        (current_user.role == "student" and topic.student_id == current_user.id) or
        (current_user.role == "supervisor" and topic.supervisor_id == current_user.id) or
        (current_user.role == "admin")
    )
    if not allowed:
        abort(403)

    directory = os.path.dirname(document.stored_path)
    filename = os.path.basename(document.stored_path)
    return send_from_directory(directory, filename, as_attachment=True,
                                download_name=document.filename)
