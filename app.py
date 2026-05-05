from datetime import timedelta

from flask import Flask, jsonify, send_from_directory

from sky_backend.auth_routes import auth_bp, login_manager
from sky_backend.models import db
from sky_backend.opportunity_routes import opportunities_bp


def create_app() -> Flask:
    app = Flask(__name__, static_folder="sky", static_url_path="")
    app.config.update(
        SECRET_KEY="dev-secret-change-me",
        SQLALCHEMY_DATABASE_URI="sqlite:///sky_foundation.db",
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        REMEMBER_COOKIE_DURATION=timedelta(days=30),
    )

    db.init_app(app)
    login_manager.init_app(app)

    app.register_blueprint(auth_bp, url_prefix="/api/auth")
    app.register_blueprint(opportunities_bp, url_prefix="/api/opportunities")

    @app.route("/")
    def index():
        return send_from_directory(app.static_folder, "admin.html")

    @app.route("/health")
    def health() -> tuple:
        return jsonify({"status": "ok"}), 200

    with app.app_context():
        db.create_all()

    return app


app = create_app()


if __name__ == "__main__":
    app.run(debug=True)
