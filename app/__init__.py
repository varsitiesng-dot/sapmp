import os
from flask import Flask
from flask_login import LoginManager

from app.config import Config
from app.models import db, User

login_manager = LoginManager()
login_manager.login_view = "auth.login"
login_manager.login_message = "Please log in to access this page."
login_manager.login_message_category = "warning"


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    os.makedirs(os.path.join(app.instance_path), exist_ok=True)
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

    db.init_app(app)
    login_manager.init_app(app)

    from app.routes.auth import auth_bp
    from app.routes.student import student_bp
    from app.routes.supervisor import supervisor_bp
    from app.routes.admin import admin_bp
    from app.routes.main import main_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp, url_prefix="/auth")
    app.register_blueprint(student_bp, url_prefix="/student")
    app.register_blueprint(supervisor_bp, url_prefix="/supervisor")
    app.register_blueprint(admin_bp, url_prefix="/admin")

    with app.app_context():
        db.create_all()
        _seed_admin()

    @app.context_processor
    def inject_globals():
        from flask_login import current_user
        from app.models import Notification
        unread = 0
        if current_user.is_authenticated:
            unread = Notification.query.filter_by(
                user_id=current_user.id, is_read=False
            ).count()
        return dict(unread_notifications=unread)

    return app


def _seed_admin():
    """Ensure at least one admin account exists so the system is usable
    on first run."""
    admin = User.query.filter_by(role="admin").first()
    if not admin:
        admin = User(
            full_name="System Administrator",
            email="admin@wufpbk.edu.ng",
            matric_or_staff_no="ADMIN-001",
            role="admin",
            department="Computer Engineering",
        )
        admin.set_password("Admin@12345")
        db.session.add(admin)
        db.session.commit()


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))
