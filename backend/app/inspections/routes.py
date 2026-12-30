import uuid
from datetime import UTC, datetime

from flask import Blueprint, current_app, jsonify, request
from flask_jwt_extended import jwt_required
from sqlalchemy import func, or_

from ..common import clean_text, parse_int
from ..extensions import db
from ..facilities.models import AVAILABILITY_STATUSES, Facility, FacilityAvailabilityHistory
from ..facilities.routes import notify_facility_change
from ..models import User, utcnow
from ..security.guards import permission_required
from ..security.models import has_permission, log_audit
from ..utils import ApiError, current_user, json_body, paginate, parse_bool, save_evidence
from .models import (
    FINDING_SEVERITIES,
    FINDING_STATUSES,
    INSPECTION_STATUSES,
    RESPONSE_STATUSES,
    Inspection,
    InspectionFinding,
    InspectionQuestion,
    InspectionResponse,
    InspectionTemplate,
)

bp = Blueprint("inspections", __name__, url_prefix="/api")


def parse_datetime(value, field, required=False):
    text = str(value or "").strip()
    if not text:
        if required:
            raise ApiError(f"{field} is required.", 400)
        return None
    try:
        result = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        raise ApiError(f"Enter a valid {field.lower()}.", 400) from None
    if result.tzinfo is None:
        result = result.replace(tzinfo=UTC)
    return result


def _template_or_404(template_id):
    template = db.session.get(InspectionTemplate, template_id)
    if template is None or not template.is_active:
        raise ApiError("Inspection template not found.", 404)
    return template


def _facility_or_404(facility_id):
    facility = db.session.get(Facility, facility_id)
    if facility is None or not facility.active:
        raise ApiError("Facility not found.", 404)
    return facility


def _inspection_or_404(inspection_id):
    inspection = db.session.get(Inspection, inspection_id)
    if inspection is None:
        raise ApiError("Inspection not found.", 404)
    return inspection


def _finding_or_404(inspection, finding_id):
    finding = db.session.get(InspectionFinding, finding_id)
    if finding is None or finding.inspection_id != inspection.id:
        raise ApiError("Finding not found.", 404)
    return finding


def _inspection_code():
    prefix = f"INS-{utcnow().strftime('%Y%m%d')}"
    for _ in range(5):
        code = f"{prefix}-{uuid.uuid4().hex[:6].upper()}"
        if Inspection.query.filter_by(code=code).first() is None:
            return code
    raise ApiError("Unable to generate an inspection code.", 500)


def _score(responses):
    scored = [item for item in responses if item.status in {"pass", "fail"}]
    if not scored:
        return None
    passed = sum(1 for item in scored if item.status == "pass")
    return round(passed * 100 / len(scored))


@bp.get("/inspection/templates")
@jwt_required()
@permission_required("inspection.view")
def list_templates():
    templates = InspectionTemplate.query.filter_by(is_active=True).order_by(
        InspectionTemplate.name
    ).all()
    return jsonify({"templates": [template.to_dict() for template in templates]})


@bp.get("/inspections")
@jwt_required()
@permission_required("inspection.view")
def list_inspections():
    query = Inspection.query
    search = (request.args.get("q") or "").strip()
    status = (request.args.get("status") or "").strip()
    template_id = request.args.get("template_id")
    facility_id = request.args.get("facility_id")
    assigned_to = request.args.get("assigned_to")
    overdue = parse_bool(request.args.get("overdue"), default=False)

    if search:
        pattern = f"%{search}%"
        query = query.filter(
            or_(Inspection.title.ilike(pattern), Inspection.code.ilike(pattern))
        )
    if status in INSPECTION_STATUSES:
        query = query.filter(Inspection.status == status)
    if template_id:
        query = query.filter(Inspection.template_id == parse_int(template_id, "Template", 1))
    if facility_id:
        query = query.filter(Inspection.facility_id == parse_int(facility_id, "Facility", 1))
    if assigned_to:
        query = query.filter(Inspection.assigned_to == parse_int(assigned_to, "Assignee", 1))
    if overdue:
        query = query.filter(
            Inspection.status.in_({"scheduled", "in_progress"}),
            Inspection.scheduled_for < utcnow(),
        )

    result = paginate(query.order_by(Inspection.created_at.desc()), default_per_page=20)
    return jsonify(
        {
            "inspections": [item.to_dict() for item in result["items"]],
            "meta": {
                "page": result["page"],
                "per_page": result["per_page"],
                "total": result["total"],
                "pages": result["pages"],
            },
        }
    )


@bp.get("/inspections/stats")
@jwt_required()
@permission_required("inspection.view")
def inspection_stats():
    rows = db.session.query(Inspection.status, func.count(Inspection.id)).group_by(
        Inspection.status
    ).all()
    counts = {status: 0 for status in INSPECTION_STATUSES}
    for status, count in rows:
        counts[status] = count
    overdue = Inspection.query.filter(
        Inspection.status.in_({"scheduled", "in_progress"}),
        Inspection.scheduled_for < utcnow(),
    ).count()
    critical_open = (
        db.session.query(func.count(InspectionFinding.id))
        .join(Inspection)
        .filter(
            InspectionFinding.severity == "critical",
            InspectionFinding.status == "open",
        )
        .scalar()
    )
    return jsonify(
        {
            "total": sum(counts.values()),
            "by_status": counts,
            "overdue": overdue,
            "open_critical_findings": critical_open,
        }
    )


@bp.get("/inspections/<int:inspection_id>")
@jwt_required()
@permission_required("inspection.view")
def get_inspection(inspection_id):
    inspection = _inspection_or_404(inspection_id)
    return jsonify({"inspection": inspection.to_dict(detail=True)})


@bp.post("/inspections")
@jwt_required()
@permission_required("inspection.manage")
def create_inspection():
    user = current_user()
    data = json_body()
    template = _template_or_404(parse_int(data.get("template_id"), "Template", 1))
    facility = _facility_or_404(parse_int(data.get("facility_id"), "Facility", 1))
    title = clean_text(
        data.get("title") or f"{template.name} - {facility.name}", "Title", 180, required=True
    )
    scheduled_for = parse_datetime(data.get("scheduled_for"), "Scheduled time", required=True)
    assigned_to = parse_int(data.get("assigned_to"), "Assignee", 1, required=False)
    if assigned_to is not None and db.session.get(User, assigned_to) is None:
        raise ApiError("Select a valid assignee.", 400)

    inspection = Inspection(
        code=_inspection_code(),
        title=title,
        status="scheduled",
        template=template,
        facility=facility,
        place_id=facility.place_id,
        assigned_to=assigned_to,
        created_by=user.id,
        scheduled_for=scheduled_for,
    )
    db.session.add(inspection)
    log_audit(
        "inspection.scheduled",
        "Inspection",
        inspection.id,
        f"Scheduled {inspection.code} for {facility.name}.",
        user.id,
    )
    db.session.commit()
    return jsonify({"inspection": inspection.to_dict(detail=True)}), 201


@bp.patch("/inspections/<int:inspection_id>")
@jwt_required()
@permission_required("inspection.manage")
def update_inspection(inspection_id):
    user = current_user()
    inspection = _inspection_or_404(inspection_id)
    data = json_body()
    if inspection.status == "completed":
        raise ApiError("Completed inspections cannot be changed.", 409)

    if "title" in data:
        inspection.title = clean_text(data.get("title"), "Title", 180, required=True)
    if "assigned_to" in data:
        assigned_to = parse_int(data.get("assigned_to"), "Assignee", 1, required=False)
        if assigned_to is not None and db.session.get(User, assigned_to) is None:
            raise ApiError("Select a valid assignee.", 400)
        inspection.assigned_to = assigned_to
    if "scheduled_for" in data:
        inspection.scheduled_for = parse_datetime(
            data.get("scheduled_for"), "Scheduled time", required=True
        )
    if "status" in data:
        status = str(data.get("status") or "").strip()
        if status not in {"scheduled", "in_progress", "cancelled"}:
            raise ApiError("Choose a valid inspection status.", 400)
        inspection.status = status
        if status == "in_progress" and inspection.started_at is None:
            inspection.started_at = utcnow()

    log_audit(
        "inspection.updated",
        "Inspection",
        inspection.id,
        f"Updated {inspection.code}.",
        user.id,
    )
    db.session.commit()
    return jsonify({"inspection": inspection.to_dict(detail=True)})


@bp.post("/inspections/<int:inspection_id>/responses")
@jwt_required()
@permission_required("inspection.manage")
def save_responses(inspection_id):
    user = current_user()
    inspection = _inspection_or_404(inspection_id)
    if inspection.status == "completed":
        raise ApiError("Completed inspections cannot be changed.", 409)
    items = json_body().get("responses")
    if not isinstance(items, list) or not items:
        raise ApiError("Provide at least one checklist response.", 400)

    for item in items:
        if not isinstance(item, dict):
            raise ApiError("Each response must be an object.", 400)
        question_id = parse_int(item.get("question_id"), "Question", 1)
        question = db.session.get(InspectionQuestion, question_id)
        if question is None or question.template_id != inspection.template_id:
            raise ApiError("Select a question from this inspection template.", 400)
        status = str(item.get("status") or "").strip().lower()
        if status not in RESPONSE_STATUSES:
            raise ApiError("Choose a valid response status.", 400)
        note = clean_text(item.get("note"), "Note", 2000)
        response = InspectionResponse.query.filter_by(
            inspection_id=inspection.id, question_id=question_id
        ).first()
        if response is None:
            response = InspectionResponse(
                inspection=inspection, question=question, status=status, note=note
            )
            db.session.add(response)
        else:
            response.status = status
            response.note = note

    if inspection.status == "scheduled":
        inspection.status = "in_progress"
        inspection.started_at = inspection.started_at or utcnow()
    log_audit(
        "inspection.responses_saved",
        "Inspection",
        inspection.id,
        f"Saved {len(items)} checklist responses.",
        user.id,
    )
    db.session.commit()
    return jsonify({"inspection": inspection.to_dict(detail=True)})


@bp.post("/inspections/<int:inspection_id>/findings")
@jwt_required()
@permission_required("inspection.manage")
def create_finding(inspection_id):
    user = current_user()
    inspection = _inspection_or_404(inspection_id)
    data = json_body()
    title = clean_text(data.get("title"), "Title", 180, required=True)
    severity = str(data.get("severity") or "medium").strip().lower()
    if severity not in FINDING_SEVERITIES:
        raise ApiError("Choose a valid finding severity.", 400)
    question_id = parse_int(data.get("question_id"), "Question", 1, required=False)
    if question_id is not None:
        question = db.session.get(InspectionQuestion, question_id)
        if question is None or question.template_id != inspection.template_id:
            raise ApiError("Select a question from this inspection template.", 400)

    evidence_file = None
    file = request.files.get("evidence")
    if file is not None and getattr(file, "filename", ""):
        evidence_file = save_evidence(file, current_app.config["UPLOAD_FOLDER"])["filename"]

    finding = InspectionFinding(
        inspection=inspection,
        question_id=question_id,
        title=title,
        description=clean_text(data.get("description"), "Description", 2000),
        severity=severity,
        recommendation=clean_text(data.get("recommendation"), "Recommendation", 2000),
        status="open",
        evidence_file=evidence_file,
        created_by=user.id,
    )
    db.session.add(finding)
    log_audit(
        "inspection.finding_added",
        "Inspection",
        inspection.id,
        f"Added {severity} finding: {title}",
        user.id,
    )
    db.session.commit()
    return jsonify({"finding": finding.to_dict()}), 201


@bp.patch("/inspections/<int:inspection_id>/findings/<int:finding_id>")
@jwt_required()
@permission_required("inspection.manage")
def update_finding(inspection_id, finding_id):
    user = current_user()
    inspection = _inspection_or_404(inspection_id)
    finding = _finding_or_404(inspection, finding_id)
    data = json_body()

    status = str(data.get("status") or "").strip().lower()
    if status and status not in FINDING_STATUSES:
        raise ApiError("Choose a valid finding status.", 400)
    severity = str(data.get("severity") or "").strip().lower()
    if severity and severity not in FINDING_SEVERITIES:
        raise ApiError("Choose a valid finding severity.", 400)
    if "title" in data:
        finding.title = clean_text(data.get("title"), "Title", 180, required=True)
    if "description" in data:
        finding.description = clean_text(data.get("description"), "Description", 2000)
    if "recommendation" in data:
        finding.recommendation = clean_text(data.get("recommendation"), "Recommendation", 2000)
    if status:
        finding.status = status
    if severity:
        finding.severity = severity

    log_audit(
        "inspection.finding_updated",
        "Inspection",
        inspection.id,
        f"Updated finding {finding.id}.",
        user.id,
    )
    db.session.commit()
    return jsonify({"finding": finding.to_dict()})


@bp.post("/inspections/<int:inspection_id>/complete")
@jwt_required()
@permission_required("inspection.manage")
def complete_inspection(inspection_id):
    user = current_user()
    inspection = _inspection_or_404(inspection_id)
    if inspection.status == "completed":
        raise ApiError("This inspection is already completed.", 409)
    if not inspection.responses:
        raise ApiError("Record checklist responses before completing the inspection.", 400)

    answered = {item.question_id: item for item in inspection.responses}
    missing = [
        question.prompt
        for question in inspection.template.questions
        if question.is_active
        and (question.id not in answered or answered[question.id].status == "not_observed")
    ]
    if missing:
        raise ApiError(
            "Complete every required question before finishing this inspection.",
            400,
            {"missing_questions": missing[:10]},
        )

    critical_failures = [
        item
        for item in inspection.responses
        if item.status == "fail" and item.question and item.question.severity == "critical"
    ]
    unresolved_critical = [
        item for item in critical_failures
        if not any(
            finding.question_id == item.question_id and finding.status != "resolved"
            for finding in inspection.findings
        )
    ]
    if unresolved_critical:
        raise ApiError("Record a finding for every failed critical item.", 400)

    data = json_body()
    inspection.status = "completed"
    inspection.completed_at = utcnow()
    inspection.summary = clean_text(data.get("summary"), "Summary", 2000)
    inspection.recommendation = clean_text(data.get("recommendation"), "Recommendation", 2000)
    inspection.score = _score(inspection.responses)

    log_audit(
        "inspection.completed",
        "Inspection",
        inspection.id,
        f"Completed {inspection.code} with score {inspection.score}%.",
        user.id,
    )

    if parse_bool(data.get("apply_facility_status")):
        if not has_permission(user, "facility.manage"):
            raise ApiError("You are not authorized to change facility availability.", 403)
        availability = str(data.get("facility_availability") or "").strip()
        if availability not in AVAILABILITY_STATUSES:
            raise ApiError("Choose a valid availability status.", 400)
        if availability == "available" and critical_failures:
            raise ApiError("A facility with failed critical items cannot be marked available.", 409)
        facility = inspection.facility
        previous = facility.availability
        reason = f"Inspection {inspection.code} completed with score {inspection.score}%."
        facility.availability = availability
        facility.updated_by = user.id
        facility.last_updated_at = utcnow()
        if parse_bool(data.get("verify")):
            if not has_permission(user, "facility.verify"):
                raise ApiError("You are not authorized to verify facility availability.", 403)
            if availability != "available":
                raise ApiError("Only an available facility can be verified.", 400)
            facility.verified = True
            facility.last_verified_at = utcnow()
            facility.verified_by = user.id
        db.session.add(
            FacilityAvailabilityHistory(
                facility=facility,
                previous_status=previous,
                new_status=availability,
                reason=reason,
                changed_by=user.id,
            )
        )
        if previous != availability:
            notify_facility_change(facility, previous, reason)
        log_audit(
            "facility.availability_changed",
            "Facility",
            facility.id,
            f"{previous} -> {availability}. Reason: {reason}",
            user.id,
        )

    db.session.commit()
    return jsonify({"inspection": inspection.to_dict(detail=True)})
