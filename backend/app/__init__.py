from pathlib import Path

import click
from flask import Flask, jsonify, send_from_directory
from werkzeug.exceptions import HTTPException

from .config import Config
from .extensions import cors, db, jwt
from .models import User
from .utils import ApiError

API_PREFIXES = ("/api/",)


def _wants_json(path):
    return any(path.startswith(prefix) for prefix in API_PREFIXES)


def create_app(config_overrides=None):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(Config)
    if config_overrides:
        app.config.update(config_overrides)

    Path(app.instance_path).mkdir(parents=True, exist_ok=True)
    Path(app.config["UPLOAD_FOLDER"]).mkdir(parents=True, exist_ok=True)

    db.init_app(app)
    jwt.init_app(app)
    cors.init_app(
        app,
        resources={r"/api/*": {"origins": app.config["ALLOWED_ORIGINS"]}},
        methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization"],
    )

    from . import accessibility, admin, auth, feedback, places, reports, sos
    from .campus import models as campus_models  # noqa: F401
    from .campus import routes as campus_routes
    from .emergency import models as emergency_models  # noqa: F401
    from .emergency import routes as emergency_routes
    from .facilities import models as facility_models  # noqa: F401
    from .facilities import routes as facility_routes
    from .inspections import models as inspection_models
    from .inspections import routes as inspection_routes
    from .maintenance import models as maintenance_models  # noqa: F401
    from .maintenance import routes as maintenance_routes
    from .security import models as security_models
    from .security import routes as security_routes

    app.register_blueprint(auth.bp)
    app.register_blueprint(places.bp)
    app.register_blueprint(accessibility.bp)
    app.register_blueprint(sos.bp)
    app.register_blueprint(feedback.bp)
    app.register_blueprint(reports.bp)
    app.register_blueprint(admin.bp)
    app.register_blueprint(emergency_routes.bp)
    app.register_blueprint(security_routes.bp)
    app.register_blueprint(campus_routes.bp)
    app.register_blueprint(facility_routes.bp)
    app.register_blueprint(inspection_routes.bp)
    app.register_blueprint(maintenance_routes.bp)

    @app.get("/api/health")
    def health():
        return jsonify({"status": "ok", "service": "AccessCheck API"})

    @app.get("/uploads/<path:filename>")
    def uploaded_file(filename):
        return send_from_directory(app.config["UPLOAD_FOLDER"], filename)

    @app.errorhandler(ApiError)
    def handle_api_error(error):
        payload = {"error": error.message}
        if error.details:
            payload["details"] = error.details
        return jsonify(payload), error.status_code

    @app.errorhandler(HTTPException)
    def handle_http_error(error):
        messages = {
            400: "Bad request.",
            401: "Authentication required.",
            403: "You do not have permission to do that.",
            404: "Resource not found.",
            405: "Method not allowed.",
            413: "Upload is too large. The maximum is 10 MB.",
        }
        message = messages.get(error.code, error.description or "Request failed.")
        return jsonify({"error": message}), error.code

    @app.errorhandler(Exception)
    def handle_unexpected_error(error):
        db.session.rollback()
        app.logger.exception("Unhandled error", exc_info=error)
        return jsonify({"error": "Internal server error."}), 500

    @jwt.user_lookup_loader
    def load_user(_header, payload):
        identity = payload.get("sub")
        try:
            user_id = int(identity)
        except (TypeError, ValueError):
            return None
        return db.session.get(User, user_id)

    @jwt.user_lookup_error_loader
    def user_lookup_error(_header, _payload):
        return jsonify({"error": "User account not found."}), 401

    @jwt.unauthorized_loader
    def missing_token(reason):
        return jsonify({"error": "Authentication required.", "details": reason}), 401

    @jwt.invalid_token_loader
    def invalid_token(reason):
        return jsonify({"error": "Invalid access token.", "details": reason}), 401

    @jwt.expired_token_loader
    def expired_token(_header, _payload):
        return jsonify({"error": "Your session expired. Please log in again."}), 401

    @app.cli.command("init-db")
    def init_db_command():
        db.create_all()
        click.echo("Database tables created.")

    @app.cli.command("seed")
    def seed_command():
        from .seed import seed_database

        summary = seed_database()
        click.echo(summary)

    @app.cli.command("reset-db")
    def reset_db_command():
        db.drop_all()
        db.create_all()
        click.echo("Database reset. Run 'flask --app run seed' to load sample data.")

    @app.cli.command("backfill-accessibility")
    def backfill_accessibility_command():
        from .seed import backfill_accessibility_data

        click.echo(backfill_accessibility_data())

    with app.app_context():
        db.create_all()
        security_models.bootstrap_roles()
        inspection_models.bootstrap_inspection_templates()

    return app
