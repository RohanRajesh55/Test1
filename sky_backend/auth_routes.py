from datetime import datetime

from flask import Blueprint, current_app, jsonify, request
from flask_login import (
    LoginManager,
    current_user,
    login_required,
    login_user,
    logout_user,
)
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from sqlalchemy.exc import IntegrityError

from sky_backend.models import Admin, db


auth_bp = Blueprint("auth", __name__)
login_manager = LoginManager()


@login_manager.user_loader
def load_user(user_id: str):
    return db.session.get(Admin, int(user_id))


@login_manager.unauthorized_handler
def unauthorized():
    return jsonify({"message": "Authentication required"}), 401


def _json_field(name: str) -> str:
    payload = request.get_json(silent=True) or {}
    return str(payload.get(name, "")).strip()


def _is_valid_email(email: str) -> bool:
    return "@" in email and "." in email and len(email) >= 5


def _make_serializer() -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(current_app.config["SECRET_KEY"])


@auth_bp.post("/signup")
def signup():
    full_name = _json_field("full_name")
    email = _json_field("email").lower()
    password = _json_field("password")
    confirm_password = _json_field("confirm_password")

    if not all([full_name, email, password, confirm_password]):
        return jsonify({"message": "All fields are required"}), 400
    if not _is_valid_email(email):
        return jsonify({"message": "Please enter a valid email address"}), 400
    if len(password) < 8:
        return jsonify({"message": "Password must be at least 8 characters"}), 400
    if password != confirm_password:
        return jsonify({"message": "Passwords do not match"}), 400

    admin = Admin(full_name=full_name, email=email)
    admin.set_password(password)
    db.session.add(admin)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({"message": "Email is already registered"}), 409

    return jsonify({"message": "Account created successfully"}), 201


@auth_bp.post("/login")
def login():
    email = _json_field("email").lower()
    password = _json_field("password")
    remember = bool((request.get_json(silent=True) or {}).get("remember_me", False))

    admin = Admin.query.filter_by(email=email).first()
    if not admin or not admin.check_password(password):
        return jsonify({"message": "Invalid email or password"}), 401

    login_user(admin, remember=remember)
    return (
        jsonify(
            {
                "message": "Login successful",
                "admin": {
                    "id": admin.id,
                    "full_name": admin.full_name,
                    "email": admin.email,
                },
            }
        ),
        200,
    )


@auth_bp.post("/logout")
@login_required
def logout():
    logout_user()
    return jsonify({"message": "Signed out successfully"}), 200


@auth_bp.get("/me")
def me():
    if not current_user.is_authenticated:
        return jsonify({"authenticated": False}), 200

    return (
        jsonify(
            {
                "authenticated": True,
                "admin": {
                    "id": current_user.id,
                    "full_name": current_user.full_name,
                    "email": current_user.email,
                },
            }
        ),
        200,
    )


@auth_bp.post("/forgot-password")
def forgot_password():
    email = _json_field("email").lower()
    if _is_valid_email(email):
        admin = Admin.query.filter_by(email=email).first()
        if admin:
            token = _make_serializer().dumps({"admin_id": admin.id, "ts": datetime.utcnow().isoformat()})
            reset_link = f"http://localhost:5000/reset-password?token={token}"
            print(f"[PASSWORD RESET LINK] {reset_link}")

    return (
        jsonify(
            {
                "message": "If an account with that email exists, a reset link has been generated."
            }
        ),
        200,
    )


@auth_bp.post("/reset-password")
def reset_password():
    payload = request.get_json(silent=True) or {}
    token = str(payload.get("token", "")).strip()
    new_password = str(payload.get("new_password", "")).strip()

    if not token or not new_password:
        return jsonify({"message": "Token and new password are required"}), 400
    if len(new_password) < 8:
        return jsonify({"message": "Password must be at least 8 characters"}), 400

    try:
        data = _make_serializer().loads(token, max_age=3600)
    except SignatureExpired:
        return jsonify({"message": "Reset link has expired"}), 400
    except BadSignature:
        return jsonify({"message": "Invalid reset link"}), 400

    admin_id = data.get("admin_id")
    admin = db.session.get(Admin, admin_id)
    if not admin:
        return jsonify({"message": "Invalid reset link"}), 400

    admin.set_password(new_password)
    db.session.commit()
    return jsonify({"message": "Password reset successful"}), 200
