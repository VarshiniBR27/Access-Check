from flask import Blueprint, jsonify
from flask_jwt_extended import jwt_required

from ..extensions import db
from ..models import User
from ..security.guards import permission_required
from ..utils import ApiError, current_user, json_body
from .models import Role, UserRole, effective_roles, has_permission, log_audit

bp = Blueprint("security", __name__, url_prefix="/api")


def _role_or_404(name):
    role = Role.query.filter_by(name=name).first()
    if role is None:
        raise ApiError("Role not found.", 404)
    return role


def _user_or_404(user_id):
    user = db.session.get(User, user_id)
    if user is None:
        raise ApiError("User not found.", 404)
    return user


def _assignment_payload(user):
    assignments = sorted(user.role_assignments, key=lambda item: item.id)
    return {
        "user_id": user.id,
        "assignments": [item.to_dict() for item in assignments],
        "roles": sorted(effective_roles(user)),
    }


@bp.get("/roles")
@jwt_required()
def list_roles():
    roles = Role.query.order_by(Role.name).all()
    return jsonify({"roles": [role.to_dict() for role in roles]})


@bp.get("/users/<int:user_id>/roles")
@jwt_required()
def list_user_roles(user_id):
    viewer = current_user()
    user = _user_or_404(user_id)
    if user.id != viewer.id and not has_permission(viewer, "role.manage"):
        raise ApiError("You do not have permission to view this user's roles.", 403)
    return jsonify(_assignment_payload(user))


@bp.post("/users/<int:user_id>/roles")
@jwt_required()
@permission_required("role.manage")
def assign_role(user_id):
    user = _user_or_404(user_id)
    data = json_body()
    name = str(data.get("role") or "").strip().lower()
    if not name:
        raise ApiError("Select a role to assign.", 400)
    role = _role_or_404(name)
    existing = UserRole.query.filter_by(user_id=user.id, role_id=role.id).first()
    if existing is not None:
        return jsonify({**_assignment_payload(user), "assignment": existing.to_dict(), "duplicate": True}), 200

    actor = current_user()
    assignment = UserRole(user=user, role=role)
    db.session.add(assignment)
    log_audit(
        "role.assigned",
        "user",
        user.id,
        details=f"role={role.name}",
        actor_id=actor.id,
    )
    db.session.commit()
    return jsonify({**_assignment_payload(user), "assignment": assignment.to_dict(), "duplicate": False}), 201


@bp.delete("/users/<int:user_id>/roles/<int:role_id>")
@jwt_required()
@permission_required("role.manage")
def remove_role(user_id, role_id):
    user = _user_or_404(user_id)
    assignment = UserRole.query.filter_by(user_id=user.id, role_id=role_id).first()
    if assignment is None:
        raise ApiError("Role assignment not found.", 404)

    actor = current_user()
    role_name = assignment.role.name if assignment.role else str(role_id)
    db.session.delete(assignment)
    log_audit(
        "role.removed",
        "user",
        user.id,
        details=f"role={role_name}",
        actor_id=actor.id,
    )
    db.session.commit()
    return jsonify({"removed": True, **_assignment_payload(user)})
