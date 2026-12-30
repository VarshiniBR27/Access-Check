from datetime import UTC, datetime

from ..extensions import db
from ..models import iso, utcnow

INSPECTION_STATUSES = {"scheduled", "in_progress", "completed", "cancelled"}
RESPONSE_STATUSES = {"pass", "fail", "not_applicable", "not_observed"}
FINDING_SEVERITIES = {"low", "medium", "high", "critical"}
FINDING_STATUSES = {"open", "in_progress", "resolved", "deferred"}

DEFAULT_TEMPLATE_NAME = "Accessibility baseline inspection"
DEFAULT_QUESTIONS = [
    ("step_free_entrance", "Is there a step-free route into the main entrance?", "high"),
    ("entrance_width", "Is the entrance wide enough for a wheelchair user?", "high"),
    ("ramp_gradient", "Does any ramp have a safe gradient and handrails?", "high"),
    ("lift_operation", "Is the lift available and operable without assistance?", "critical"),
    ("corridor_clearance", "Are corridors free of obstacles and wide enough to pass?", "medium"),
    ("accessible_restroom", "Is an accessible restroom available and usable?", "high"),
    ("visible_signage", "Are signs high-contrast, large-print and easy to follow?", "medium"),
    ("emergency_exit", "Is the emergency exit route accessible and unobstructed?", "critical"),
    ("emergency_alarm", "Are visual and audible emergency alarms present?", "critical"),
    ("staff_assistance", "Is staff assistance available when requested?", "medium"),
]


class InspectionTemplate(db.Model):
    __tablename__ = "inspection_templates"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(180), nullable=False, unique=True, index=True)
    description = db.Column(db.Text)
    category = db.Column(db.String(40), index=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    questions = db.relationship(
        "InspectionQuestion",
        back_populates="template",
        cascade="all, delete-orphan",
        order_by="InspectionQuestion.sort_order",
    )

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "category": self.category,
            "is_active": self.is_active,
            "questions": [question.to_dict() for question in self.questions],
        }


class InspectionQuestion(db.Model):
    __tablename__ = "inspection_questions"
    __table_args__ = (db.UniqueConstraint("template_id", "code", name="uq_inspection_question_code"),)

    id = db.Column(db.Integer, primary_key=True)
    template_id = db.Column(
        db.Integer,
        db.ForeignKey("inspection_templates.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    code = db.Column(db.String(60), nullable=False)
    prompt = db.Column(db.String(500), nullable=False)
    help_text = db.Column(db.Text)
    severity = db.Column(db.String(20), nullable=False, default="medium")
    sort_order = db.Column(db.Integer, nullable=False, default=0)
    is_active = db.Column(db.Boolean, nullable=False, default=True)

    template = db.relationship("InspectionTemplate", back_populates="questions")

    def to_dict(self):
        return {
            "id": self.id,
            "template_id": self.template_id,
            "code": self.code,
            "prompt": self.prompt,
            "help_text": self.help_text,
            "severity": self.severity,
            "sort_order": self.sort_order,
            "is_active": self.is_active,
        }


class Inspection(db.Model):
    __tablename__ = "inspections"

    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(60), nullable=False, unique=True, index=True)
    title = db.Column(db.String(180), nullable=False)
    status = db.Column(db.String(20), nullable=False, default="scheduled", index=True)
    template_id = db.Column(
        db.Integer,
        db.ForeignKey("inspection_templates.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    facility_id = db.Column(
        db.Integer, db.ForeignKey("facilities.id", ondelete="CASCADE"), nullable=False, index=True
    )
    place_id = db.Column(
        db.Integer, db.ForeignKey("public_places.id", ondelete="SET NULL"), index=True
    )
    assigned_to = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), index=True)
    created_by = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), index=True)
    scheduled_for = db.Column(db.DateTime(timezone=True), index=True)
    started_at = db.Column(db.DateTime(timezone=True))
    completed_at = db.Column(db.DateTime(timezone=True))
    score = db.Column(db.Integer)
    summary = db.Column(db.Text)
    recommendation = db.Column(db.Text)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    template = db.relationship("InspectionTemplate")
    facility = db.relationship("Facility")
    place = db.relationship("Place")
    assignee = db.relationship("User", foreign_keys=[assigned_to])
    creator = db.relationship("User", foreign_keys=[created_by])
    responses = db.relationship(
        "InspectionResponse",
        back_populates="inspection",
        cascade="all, delete-orphan",
        order_by="InspectionResponse.id",
    )
    findings = db.relationship(
        "InspectionFinding",
        back_populates="inspection",
        cascade="all, delete-orphan",
        order_by="InspectionFinding.id",
    )

    def is_overdue(self):
        if self.status not in {"scheduled", "in_progress"} or self.scheduled_for is None:
            return False
        now = datetime.now(UTC)
        scheduled = self.scheduled_for
        if scheduled.tzinfo is None:
            scheduled = scheduled.replace(tzinfo=UTC)
        return scheduled < now

    def to_dict(self, detail=False):
        data = {
            "id": self.id,
            "code": self.code,
            "title": self.title,
            "status": self.status,
            "template_id": self.template_id,
            "template_name": self.template.name if self.template else None,
            "facility_id": self.facility_id,
            "facility_name": self.facility.name if self.facility else None,
            "facility_location": self.facility.location_label() if self.facility else None,
            "assigned_to": self.assigned_to,
            "assigned_to_name": self.assignee.name if self.assignee else None,
            "scheduled_for": iso(self.scheduled_for),
            "started_at": iso(self.started_at),
            "completed_at": iso(self.completed_at),
            "score": self.score,
            "response_count": len(self.responses),
            "finding_count": len(self.findings),
            "open_finding_count": sum(1 for item in self.findings if item.status == "open"),
            "overdue": self.is_overdue(),
            "created_at": iso(self.created_at),
        }
        if detail:
            data.update(
                {
                    "summary": self.summary,
                    "recommendation": self.recommendation,
                    "responses": [item.to_dict() for item in self.responses],
                    "findings": [item.to_dict() for item in self.findings],
                }
            )
        return data


class InspectionResponse(db.Model):
    __tablename__ = "inspection_responses"
    __table_args__ = (
        db.UniqueConstraint("inspection_id", "question_id", name="uq_inspection_response"),
    )

    id = db.Column(db.Integer, primary_key=True)
    inspection_id = db.Column(
        db.Integer, db.ForeignKey("inspections.id", ondelete="CASCADE"), nullable=False, index=True
    )
    question_id = db.Column(
        db.Integer, db.ForeignKey("inspection_questions.id", ondelete="CASCADE"), nullable=False
    )
    status = db.Column(db.String(20), nullable=False)
    note = db.Column(db.Text)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    inspection = db.relationship("Inspection", back_populates="responses")
    question = db.relationship("InspectionQuestion")

    def to_dict(self):
        return {
            "id": self.id,
            "inspection_id": self.inspection_id,
            "question_id": self.question_id,
            "question_code": self.question.code if self.question else None,
            "prompt": self.question.prompt if self.question else None,
            "severity": self.question.severity if self.question else None,
            "status": self.status,
            "note": self.note,
            "updated_at": iso(self.updated_at),
        }


class InspectionFinding(db.Model):
    __tablename__ = "inspection_findings"

    id = db.Column(db.Integer, primary_key=True)
    inspection_id = db.Column(
        db.Integer, db.ForeignKey("inspections.id", ondelete="CASCADE"), nullable=False, index=True
    )
    question_id = db.Column(
        db.Integer, db.ForeignKey("inspection_questions.id", ondelete="SET NULL"), index=True
    )
    title = db.Column(db.String(180), nullable=False)
    description = db.Column(db.Text)
    severity = db.Column(db.String(20), nullable=False, default="medium", index=True)
    recommendation = db.Column(db.Text)
    status = db.Column(db.String(20), nullable=False, default="open", index=True)
    evidence_file = db.Column(db.String(255))
    created_by = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"))
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    inspection = db.relationship("Inspection", back_populates="findings")
    question = db.relationship("InspectionQuestion")
    creator = db.relationship("User")

    def to_dict(self):
        return {
            "id": self.id,
            "inspection_id": self.inspection_id,
            "question_id": self.question_id,
            "question_code": self.question.code if self.question else None,
            "title": self.title,
            "description": self.description,
            "severity": self.severity,
            "recommendation": self.recommendation,
            "status": self.status,
            "evidence_url": f"/uploads/{self.evidence_file}" if self.evidence_file else None,
            "created_by": self.creator.name if self.creator else None,
            "created_at": iso(self.created_at),
            "updated_at": iso(self.updated_at),
        }


def bootstrap_inspection_templates():
    template = InspectionTemplate.query.filter_by(name=DEFAULT_TEMPLATE_NAME).first()
    if template is None:
        template = InspectionTemplate(
            name=DEFAULT_TEMPLATE_NAME,
            description="Baseline checklist for public and campus accessibility inspections.",
            category="accessibility",
            is_active=True,
        )
        db.session.add(template)
        db.session.flush()
    for order, (code, prompt, severity) in enumerate(DEFAULT_QUESTIONS, start=1):
        if InspectionQuestion.query.filter_by(template_id=template.id, code=code).first():
            continue
        db.session.add(
            InspectionQuestion(
                template_id=template.id,
                code=code,
                prompt=prompt,
                severity=severity,
                sort_order=order,
                is_active=True,
            )
        )
    db.session.commit()
