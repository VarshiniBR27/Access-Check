from flask import Blueprint, jsonify
from flask_jwt_extended import create_access_token, jwt_required
from sqlalchemy import func

from .extensions import db
from .models import User
from .security.guards import auth_limiter, rate_limited
from .utils import (
    ApiError,
    current_user,
    json_body,
    require_fields,
    validate_email,
    validate_password,
)

bp = Blueprint("auth", __name__, url_prefix="/api/auth")


def issue_token(user):
    return create_access_token(
        identity=str(user.id), additional_claims={"role": user.role}
    )


def user_payload(user):
    data = user.to_dict(private=True)
    data["admin"] = user.is_admin
    data["reports_count"] = len(user.reports)
    data["reviews_count"] = len(user.reviews)
    data["suggested_places_count"] = len(user.places)
    return data


@bp.post("/register")
@rate_limited(auth_limiter, "auth-register")
def register():
    data = json_body()
    require_fields(data, ["name", "email", "password"])
    name = str(data["name"]).strip()
    if not 2 <= len(name) <= 80:
        raise ApiError("Name must be between 2 and 80 characters.", 400)
    email = validate_email(data["email"])
    password = validate_password(data["password"])
    if User.query.filter(func.lower(User.email) == email).first():
        raise ApiError("An account with this email already exists.", 409)

    user = User(name=name, email=email, role="user")
    user.set_password(password)
    db.session.add(user)
    db.session.commit()
    return (
        jsonify({"access_token": issue_token(user), "user": user_payload(user)}),
        201,
    )


@bp.post("/login")
@rate_limited(auth_limiter, "auth-login")
def login():
    data = json_body()
    require_fields(data, ["email", "password"])
    email = str(data["email"]).strip().lower()
    user = User.query.filter(func.lower(User.email) == email).first()
    if user is None or not user.check_password(str(data["password"])):
        raise ApiError("Invalid email or password.", 401)
    if not user.is_active:
        raise ApiError("This account has been deactivated. Contact an administrator.", 403)
    return jsonify({"access_token": issue_token(user), "user": user_payload(user)})


@bp.get("/me")
@jwt_required()
def me():
    return jsonify({"user": user_payload(current_user())})


@bp.patch("/me")
@jwt_required()
def update_me():
    user = current_user()
    data = json_body()
    if "name" in data:
        name = str(data.get("name", "")).strip()
        if not 2 <= len(name) <= 80:
            raise ApiError("Name must be between 2 and 80 characters.", 400)
        user.name = name
    if "bio" in data:
        bio = str(data.get("bio") or "").strip()
        if len(bio) > 300:
            raise ApiError("Bio must be 300 characters or fewer.", 400)
        user.bio = bio or None
    if data.get("new_password"):
        if not user.check_password(str(data.get("current_password") or "")):
            raise ApiError("Current password is incorrect.", 400)
        user.set_password(validate_password(data["new_password"]))
    db.session.commit()
    return jsonify({"user": user_payload(user)})


@bp.get("/")
def index():
    return jsonify(
        {
            "message": "AccessCheck authentication API",
            "endpoints": ["/api/auth/register", "/api/auth/login", "/api/auth/me"],
        }
    )
