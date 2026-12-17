import os
from flask import Flask
from config import DATABASE_PATH, SECRET_KEY
from database import close_db, init_db, get_db
from services.auth import get_current_user
from services.i18n import get_lang, t, skill_label

from routes.public import public_bp
from routes.auth_routes import auth_bp
from routes.worker import worker_bp
from routes.employer import employer_bp
from routes.admin import admin_bp


def create_app(test_config=None):
    """Application factory for WorkConnect."""
    app = Flask(__name__)
    app.config.from_mapping(
        SECRET_KEY=SECRET_KEY,
        DATABASE_PATH=DATABASE_PATH,
    )
    if test_config:
        app.config.update(test_config)

    # Initialize DB & seed realistic demo data if empty
    init_db(app.config["DATABASE_PATH"], seed=app.config.get("SEED_DB", True))

    app.teardown_appcontext(close_db)

    # Register Blueprints
    app.register_blueprint(public_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(worker_bp)
    app.register_blueprint(employer_bp)
    app.register_blueprint(admin_bp)

    @app.context_processor
    def inject_globals():
        user, role = get_current_user()
        unread_count = 0
        if user and role in ("worker", "employer"):
            db = get_db()
            unread_count = db.execute(
                "SELECT COUNT(*) FROM notifications WHERE user_role = ? AND user_id = ? AND is_read = 0",
                (role, user["id"]),
            ).fetchone()[0]
        return {
            "current_user": user,
            "current_role": role,
            "current_lang": get_lang(),
            "unread_notifications": unread_count,
            "t": t,
            "skill_label": skill_label,
        }

    return app


app = create_app()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="127.0.0.1", port=port, debug=True)
