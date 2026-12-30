from datetime import UTC, datetime, timedelta

from ..extensions import db
from ..models import iso, utcnow

MAINTENANCE_STATUSES = {
    "open",
    "assigned",
    "in_progress",
    "on_hold",
    "resolved",
    "verified",
    "rejected",
    "cancelled",
}
MAINTENANCE_PRIORITIES = {"low", "medium", "high", "critical"}
MAINTENANCE_SOURCES = {"manual", "inspection", "report", "facility"}
MAINTENANCE_UPDATE_TYPES = {
    "created",
    "assigned",
    "status_changed",
    "note",
    "evidence_added",
    "verified",
}
SLA_HOURS = {"critical": 24, "high": 72, "medium": 168, "low": 336}
CLOSED_STATUSES = {"verified", "rejected", "cancelled"}


def default_due_at(priority):
    return utcnow() + timedelta(hours=SLA_HOURS.get(priority, SLA_HOURS["medium"]))


class MaintenanceRequest(db.Model):
    __tablename__ = "maintenance_requests"

    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(60), nullable=False, unique=True, index=True)
    title = db.Column(db.String(180), nullable=False)
    description = db.Column(db.Text)
    facility_id = db.Column(
        db.Integer, db.ForeignKey("facilities.id", ondelete="CASCADE"), nullable=False, index=True
    )
    finding_id = db.Column(
        db.Integer, db.ForeignKey("inspection_findings.id", ondelete="SET NULL"), index=True
    )
    report_id = db.Column(
        db.Integer, db.ForeignKey("user_reports.id", ondelete="SET NULL"), index=True
    )
    created_by = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"))
    assigned_to = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), index=True)
    priority = db.Column(db.String(20), nullable=False, default="medium", index=True)
    status = db.Column(db.String(20), nullable=False, default="open", index=True)
    source = db.Column(db.String(20), nullable=False, default="manual", index=True)
    due_at = db.Column(db.DateTime(timezone=True), index=True)
    started_at = db.Column(db.DateTime(timezone=True))
    resolved_at = db.Column(db.DateTime(timezone=True))
    verified_at = db.Column(db.DateTime(timezone=True))
    resolution_note = db.Column(db.Text)
    reject_reason = db.Column(db.Text)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    facility = db.relationship("Facility")
    finding = db.relationship("InspectionFinding")
    report = db.relationship("Report")
    creator = db.relationship("User", foreign_keys=[created_by])
    assignee = db.relationship("User", foreign_keys=[assigned_to])
    updates = db.relationship(
        "MaintenanceUpdate",
        back_populates="request",
        cascade="all, delete-orphan",
        order_by="MaintenanceUpdate.id",
    )

    def is_overdue(self):
        if self.status in CLOSED_STATUSES or self.due_at is None:
            return False
        now = datetime.now(UTC)
        due = self.due_at
        if due.tzinfo is None:
            due = due.replace(tzinfo=UTC)
        return due < now

    def to_dict(self, detail=False):
        data = {
            "id": self.id,
            "code": self.code,
            "title": self.title,
            "priority": self.priority,
            "status": self.status,
            "source": self.source,
            "facility_id": self.facility_id,
            "facility_name": self.facility.name if self.facility else None,
            "finding_id": self.finding_id,
            "finding_title": self.finding.title if self.finding else None,
            "assigned_to": self.assigned_to,
            "assigned_to_name": self.assignee.name if self.assignee else None,
            "due_at": iso(self.due_at),
            "overdue": self.is_overdue(),
            "started_at": iso(self.started_at),
            "resolved_at": iso(self.resolved_at),
            "verified_at": iso(self.verified_at),
            "created_at": iso(self.created_at),
            "updated_at": iso(self.updated_at),
        }
        if detail:
            data.update(
                {
                    "description": self.description,
                    "resolution_note": self.resolution_note,
                    "reject_reason": self.reject_reason,
                    "updates": [item.to_dict() for item in self.updates],
                }
            )
        return data


class MaintenanceUpdate(db.Model):
    __tablename__ = "maintenance_updates"

    id = db.Column(db.Integer, primary_key=True)
    request_id = db.Column(
        db.Integer,
        db.ForeignKey("maintenance_requests.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    author_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"))
    update_type = db.Column(db.String(30), nullable=False, default="note")
    message = db.Column(db.Text)
    old_status = db.Column(db.String(20))
    new_status = db.Column(db.String(20))
    evidence_file = db.Column(db.String(255))
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    request = db.relationship("MaintenanceRequest", back_populates="updates")
    author = db.relationship("User")

    def to_dict(self):
        return {
            "id": self.id,
            "update_type": self.update_type,
            "message": self.message,
            "old_status": self.old_status,
            "new_status": self.new_status,
            "evidence_url": f"/uploads/{self.evidence_file}" if self.evidence_file else None,
            "author": self.author.name if self.author else None,
            "created_at": iso(self.created_at),
        }
