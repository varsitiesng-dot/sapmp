from datetime import datetime
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()


class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(150), nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False, index=True)
    matric_or_staff_no = db.Column(db.String(50), unique=True, nullable=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="student")  # student, supervisor, admin
    department = db.Column(db.String(120), default="Computer Engineering")
    level = db.Column(db.String(20), nullable=True)  # ND II, HND II (students only)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    is_active_account = db.Column(db.Boolean, default=True)

    topics = db.relationship("Topic", backref="student", lazy=True,
                              foreign_keys="Topic.student_id")
    supervised_topics = db.relationship("Topic", backref="supervisor", lazy=True,
                                         foreign_keys="Topic.supervisor_id")
    audit_logs = db.relationship("AuditLog", backref="user", lazy=True)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def __repr__(self):
        return f"<User {self.email} ({self.role})>"


class Topic(db.Model):
    __tablename__ = "topics"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(300), nullable=False)
    abstract = db.Column(db.Text, nullable=True)
    student_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    supervisor_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    status = db.Column(db.String(20), default="pending")  # pending, approved, rejected
    supervisor_comment = db.Column(db.Text, nullable=True)
    similarity_score_at_submission = db.Column(db.Float, nullable=True)
    similar_topic_id = db.Column(db.Integer, db.ForeignKey("topics.id"), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    reviewed_at = db.Column(db.DateTime, nullable=True)

    documents = db.relationship("Document", backref="topic", lazy=True,
                                 cascade="all, delete-orphan")

    def __repr__(self):
        return f"<Topic {self.title[:40]!r}>"


class Document(db.Model):
    __tablename__ = "documents"

    id = db.Column(db.Integer, primary_key=True)
    topic_id = db.Column(db.Integer, db.ForeignKey("topics.id"), nullable=False)
    doc_type = db.Column(db.String(30), default="report")  # proposal, chapter, full_report
    filename = db.Column(db.String(255), nullable=False)
    stored_path = db.Column(db.String(500), nullable=False)
    extracted_text = db.Column(db.Text, nullable=True)
    uploaded_at = db.Column(db.DateTime, default=datetime.utcnow)

    similarity_reports = db.relationship("SimilarityReport", backref="document",
                                          lazy=True, cascade="all, delete-orphan",
                                          foreign_keys="SimilarityReport.document_id")


class SimilarityReport(db.Model):
    __tablename__ = "similarity_reports"

    id = db.Column(db.Integer, primary_key=True)
    document_id = db.Column(db.Integer, db.ForeignKey("documents.id"), nullable=False)
    matched_document_id = db.Column(db.Integer, db.ForeignKey("documents.id"), nullable=True)
    overall_score = db.Column(db.Float, nullable=False)  # 0.0 - 1.0
    tfidf_score = db.Column(db.Float, nullable=True)
    semantic_score = db.Column(db.Float, nullable=True)
    matched_sections = db.Column(db.Text, nullable=True)  # JSON string of flagged excerpts
    generated_at = db.Column(db.DateTime, default=datetime.utcnow)

    matched_document = db.relationship("Document", foreign_keys=[matched_document_id])


class Notification(db.Model):
    __tablename__ = "notifications"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    message = db.Column(db.String(500), nullable=False)
    link = db.Column(db.String(300), nullable=True)
    is_read = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    user = db.relationship("User", backref="notifications")


class AuditLog(db.Model):
    __tablename__ = "audit_logs"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    action = db.Column(db.String(200), nullable=False)
    details = db.Column(db.String(500), nullable=True)
    ip_address = db.Column(db.String(50), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
