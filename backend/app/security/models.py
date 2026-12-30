from datetime import UTC, datetime

from ..extensions import db
from ..models import utcnow

PERMISSIONS = {
    "super_admin": "*",
    "institution_admin": {
        "institution.manage",
        "campus.manage",
        "building.manage",
        "facility.manage",
        "facility.verify",
        "inspection.manage",
        "maintenance.manage",
        "maintenance.view",
        "emergency.manage",
        "reports.view",
    },
    "campus_manager": {
        "campus.manage",
        "building.manage",
        "facility.manage",
        "inspection.view",
        "maintenance.manage",
        "maintenance.view",
        "emergency.manage",
        "reports.view",
    },
    "accessibility_inspector": {
        "inspection.manage",
        "facility.verify",
        "inspection.view",
        "maintenance.view",
        "reports.view",
    },
    "maintenance_staff": {
        "facility.manage",
        "maintenance.manage",
        "maintenance.view",
        "maintenance.work",
    },
    "emergency_staff": {
        "emergency.manage",
        "emergency.respond",
        "facility.view",
    },
    "student": {"facility.view", "report.create", "sos.create"},
    "visitor": {"facility.view", "report.create", "sos.create"},
    "admin": "*",
    "user": {"facility.view", "report.create", "sos.create"},
}

LEGACY_ROLES = {
    "admin": "super_admin",
    "user": "student",
}


class Role(db.Model):
    __tablename__ = "roles"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(40), nullable=False, unique=True, index=True)
    description = db.Column(db.String(255))
    is_system = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "is_system": self.is_system,
        }


class UserRole(db.Model):
    __tablename__ = "user_roles"
    __table_args__ = (db.UniqueConstraint("user_id", "role_id", name="uq_user_role"),)

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    role_id = db.Column(
        db.Integer, db.ForeignKey("roles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    user = db.relationship("User", backref="role_assignments")
    role = db.relationship("Role", backref="user_assignments")

    def to_dict(self):
        return {"id": self.id, "role": self.role.to_dict() if self.role else None}


class AuditLog(db.Model):
    __tablename__ = "audit_logs"

    id = db.Column(db.Integer, primary_key=True)
    actor_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), index=True)
    action = db.Column(db.String(120), nullable=False, index=True)
    entity_type = db.Column(db.String(60), nullable=False, index=True)
    entity_id = db.Column(db.Integer, index=True)
    details = db.Column(db.Text)
    ip_address = db.Column(db.String(45))
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow, index=True)

    actor = db.relationship("User", foreign_keys=[actor_id])

    def to_dict(self):
        return {
            "id": self.id,
            "actor": self.actor.name if self.actor else "System",
            "action": self.action,
            "entity_type": self.entity_type,
            "entity_id": self.entity_id,
            "details": self.details,
            "ip_address": self.ip_address,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


def effective_roles(user):
    roles = set()
    if user is None:
        return roles
    if getattr(user, "role", None):
        roles.add(user.role)
        roles.update(LEGACY_ROLES.get(user.role, set()))
    for assignment in getattr(user, "role_assignments", []):
        if assignment.role is not None:
            roles.add(assignment.role.name)
            roles.update(LEGACY_ROLES.get(assignment.role.name, set()))
    if user.is_admin:
        roles.add("super_admin")
    return roles


def effective_permissions(user):
    roles = effective_roles(user)
    if "super_admin" in roles or "admin" in roles:
        return {"*"}
    permissions = set()
    for role in roles:
        allowed = PERMISSIONS.get(role, set())
        if allowed == "*":
            return {"*"}
        permissions.update(allowed)
    return permissions


def has_permission(user, permission):
    permissions = effective_permissions(user)
    return "*" in permissions or permission in permissions


def has_any_role(user, roles):
    return bool(effective_roles(user).intersection(set(roles)))


def bootstrap_roles():
    for name, permissions in PERMISSIONS.items():
        if name in {"admin", "user"}:
            continue
        if Role.query.filter_by(name=name).first() is not None:
            continue
        db.session.add(
            Role(
                name=name,
                description=", ".join(sorted(permissions))[:255],
                is_system=True,
            )
        )
    db.session.commit()


def log_audit(action, entity_type, entity_id=None, details=None, actor_id=None):
    from flask import has_request_context, request

    ip = None
    if has_request_context():
        forwarded = request.headers.get("X-Forwarded-For", "")
        ip = forwarded.split(",")[0].strip() if forwarded else request.remote_addr
    entry = AuditLog(
        actor_id=actor_id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        details=details,
        ip_address=ip[:45] if ip else None,
        created_at=datetime.now(UTC),
    )
    db.session.add(entry)
    return entry
