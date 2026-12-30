import uuid

from flask import Blueprint, current_app, jsonify, request
from flask_jwt_extended import jwt_required
from sqlalchemy import func, or_

from ..common import clean_text, parse_int
from ..extensions import db
from ..facilities.models import (
    AVAILABILITY_STATUSES,
    Facility,
    FacilityAvailabilityHistory,
    Notification,
)
from ..facilities.routes import notify_facility_change
from ..inspections.models import Inspection, InspectionFinding
from ..inspections.routes import parse_datetime
from ..models import Report, User, utcnow
from ..security.guards import permission_required
from ..security.models import effective_roles, has_permission, log_audit
from ..utils import ApiError, current_user, json_body, paginate, parse_bool, save_evidence
from .models import (
    CLOSED_STATUSES,
    MAINTENANCE_PRIORITIES,
    MAINTENANCE_SOURCES,
    MAINTENANCE_STATUSES,
    MaintenanceRequest,
    MaintenanceUpdate,
    default_due_at,
)

bp = Blueprint("maintenance", __name__, url_prefix="/api")


def _request_or_404(request_id):
    row = db.session.get(MaintenanceRequest, request_id)
    if row is None:
        raise ApiError("Maintenance request not found.", 404)
    return row


def _can_work(user):
    return has_permission(user, "maintenance.manage") or has_permission(user, "maintenance.work")


def _request_code():
    prefix = f"MNT-{utcnow().strftime('%Y%m%d')}"
    for _ in range(5):
        code = f"{prefix}-{uuid.uuid4().hex[:6].upper()}"
        if MaintenanceRequest.query.filter_by(code=code).first() is None:
            return code
    raise ApiError("Unable to generate a maintenance code.", 500)


def _add_update(maintenance_request, user, update_type, message=None, old_status=None, new_status=None, evidence_file=None):
    db.session.add(
        MaintenanceUpdate(
            request=maintenance_request,
            author_id=user.id,
            update_type=update_type,
            message=clean_text(message, "Message", 2000),
            old_status=old_status,
            new_status=new_status,
            evidence_file=evidence_file,
        )
    )


def _notify_request(maintenance_request, title, message):
    recipients = {maintenance_request.created_by, maintenance_request.assigned_to}
    roles = {"super_admin", "admin", "campus_manager", "institution_admin", "maintenance_staff"}
    for user in User.query.filter_by(is_active=True).all():
        if effective_roles(user) & roles:
            recipients.add(user.id)
    for user_id in recipients:
        if user_id is None:
            continue
        db.session.add(
            Notification(
                user_id=user_id,
                title=title,
                message=message,
                category="maintenance",
                severity="warning" if maintenance_request.priority in {"high", "critical"} else "info",
                link=f"/maintenance/{maintenance_request.id}",
            )
        )


@bp.get("/maintenance/requests")
@jwt_required()
@permission_required("maintenance.view")
def list_requests():
    query = MaintenanceRequest.query
    search = (request.args.get("q") or "").strip()
    status = (request.args.get("status") or "").strip()
    priority = (request.args.get("priority") or "").strip()
    facility_id = request.args.get("facility_id")
    assigned_to = request.args.get("assigned_to")
    overdue = parse_bool(request.args.get("overdue"), default=False)

    if search:
        pattern = f"%{search}%"
        query = query.filter(
            or_(
                MaintenanceRequest.title.ilike(pattern),
                MaintenanceRequest.code.ilike(pattern),
            )
        )
    if status in MAINTENANCE_STATUSES:
        query = query.filter(MaintenanceRequest.status == status)
    if priority in MAINTENANCE_PRIORITIES:
        query = query.filter(MaintenanceRequest.priority == priority)
    if facility_id:
        query = query.filter(
            MaintenanceRequest.facility_id == parse_int(facility_id, "Facility", 1)
        )
    if assigned_to:
        query = query.filter(
            MaintenanceRequest.assigned_to == parse_int(assigned_to, "Assignee", 1)
        )
    if overdue:
        query = query.filter(
            MaintenanceRequest.status.notin_(CLOSED_STATUSES),
            MaintenanceRequest.due_at < utcnow(),
        )

    result = paginate(query.order_by(MaintenanceRequest.created_at.desc()), default_per_page=20)
    return jsonify(
        {
            "requests": [item.to_dict() for item in result["items"]],
            "meta": {
                "page": result["page"],
                "per_page": result["per_page"],
                "total": result["total"],
                "pages": result["pages"],
            },
        }
    )


@bp.get("/maintenance/stats")
@jwt_required()
@permission_required("maintenance.view")
def maintenance_stats():
    status_rows = db.session.query(
        MaintenanceRequest.status, func.count(MaintenanceRequest.id)
    ).group_by(MaintenanceRequest.status).all()
    priority_rows = db.session.query(
        MaintenanceRequest.priority, func.count(MaintenanceRequest.id)
    ).group_by(MaintenanceRequest.priority).all()
    by_status = {status: 0 for status in MAINTENANCE_STATUSES}
    by_priority = {priority: 0 for priority in MAINTENANCE_PRIORITIES}
    for status, count in status_rows:
        by_status[status] = count
    for priority, count in priority_rows:
        by_priority[priority] = count
    overdue = MaintenanceRequest.query.filter(
        MaintenanceRequest.status.notin_(CLOSED_STATUSES),
        MaintenanceRequest.due_at < utcnow(),
    ).count()
    return jsonify(
        {
            "total": sum(by_status.values()),
            "by_status": by_status,
            "by_priority": by_priority,
            "overdue": overdue,
        }
    )


@bp.get("/maintenance/requests/<int:request_id>")
@jwt_required()
@permission_required("maintenance.view")
def get_request(request_id):
    return jsonify({"request": _request_or_404(request_id).to_dict(detail=True)})


@bp.post("/maintenance/requests")
@jwt_required()
@permission_required("maintenance.manage")
def create_request():
    user = current_user()
    data = json_body()
    facility = db.session.get(Facility, parse_int(data.get("facility_id"), "Facility", 1))
    if facility is None or not facility.active:
        raise ApiError("Facility not found.", 404)
    title = clean_text(data.get("title"), "Title", 180, required=True)
    priority = str(data.get("priority") or "medium").strip().lower()
    if priority not in MAINTENANCE_PRIORITIES:
        raise ApiError("Choose a valid priority.", 400)
    source = str(data.get("source") or "manual").strip().lower()
    if source not in MAINTENANCE_SOURCES:
        raise ApiError("Choose a valid source.", 400)
    assigned_to = parse_int(data.get("assigned_to"), "Assignee", 1, required=False)
    if assigned_to is not None and db.session.get(User, assigned_to) is None:
        raise ApiError("Select a valid assignee.", 400)
    finding_id = parse_int(data.get("finding_id"), "Finding", 1, required=False)
    if finding_id is not None and db.session.get(InspectionFinding, finding_id) is None:
        raise ApiError("Select a valid finding.", 400)
    report_id = parse_int(data.get("report_id"), "Report", 1, required=False)
    if report_id is not None and db.session.get(Report, report_id) is None:
        raise ApiError("Select a valid report.", 400)
    due_at = parse_datetime(data.get("due_at"), "Due time") or default_due_at(priority)

    maintenance_request = MaintenanceRequest(
        code=_request_code(),
        title=title,
        description=clean_text(data.get("description"), "Description", 2000),
        facility=facility,
        finding_id=finding_id,
        report_id=report_id,
        created_by=user.id,
        assigned_to=assigned_to,
        priority=priority,
        status="assigned" if assigned_to else "open",
        source=source,
        due_at=due_at,
    )
    db.session.add(maintenance_request)
    db.session.flush()
    _add_update(
        maintenance_request,
        user,
        "created",
        f"Created {maintenance_request.code} with {priority} priority.",
        new_status=maintenance_request.status,
    )
    if assigned_to:
        _add_update(maintenance_request, user, "assigned", "Assigned on creation.", new_status="assigned")
    _notify_request(maintenance_request, "New maintenance request", maintenance_request.title)
    log_audit(
        "maintenance.created",
        "MaintenanceRequest",
        maintenance_request.id,
        f"Created {maintenance_request.code}.",
        user.id,
    )
    db.session.commit()
    return jsonify({"request": maintenance_request.to_dict(detail=True)}), 201


@bp.patch("/maintenance/requests/<int:request_id>/assign")
@jwt_required()
@permission_required("maintenance.manage")
def assign_request(request_id):
    user = current_user()
    maintenance_request = _request_or_404(request_id)
    if maintenance_request.status in CLOSED_STATUSES:
        raise ApiError("This maintenance request is closed.", 409)
    assigned_to = parse_int(json_body().get("assigned_to"), "Assignee", 1, required=False)
    if assigned_to is not None and db.session.get(User, assigned_to) is None:
        raise ApiError("Select a valid assignee.", 400)
    previous = maintenance_request.assigned_to
    maintenance_request.assigned_to = assigned_to
    if assigned_to is not None and maintenance_request.status == "open":
        maintenance_request.status = "assigned"
    _add_update(
        maintenance_request,
        user,
        "assigned",
        f"Assignee changed from {previous or 'unassigned'} to {assigned_to or 'unassigned'}.",
        old_status=maintenance_request.status,
        new_status=maintenance_request.status,
    )
    _notify_request(maintenance_request, "Maintenance assignment changed", maintenance_request.title)
    log_audit(
        "maintenance.assigned",
        "MaintenanceRequest",
        maintenance_request.id,
        f"Assigned to user {assigned_to}.",
        user.id,
    )
    db.session.commit()
    return jsonify({"request": maintenance_request.to_dict(detail=True)})


@bp.patch("/maintenance/requests/<int:request_id>/status")
@jwt_required()
def update_status(request_id):
    user = current_user()
    if not _can_work(user):
        raise ApiError("You do not have permission to update maintenance work.", 403)
    maintenance_request = _request_or_404(request_id)
    if maintenance_request.status in CLOSED_STATUSES:
        raise ApiError("This maintenance request is closed.", 409)
    data = json_body()
    status = str(data.get("status") or "").strip().lower()
    if status not in {"assigned", "in_progress", "on_hold", "resolved", "cancelled"}:
        raise ApiError("Choose a valid maintenance status.", 400)
    if status == "resolved" and not clean_text(data.get("resolution_note"), "Resolution note", 2000):
        raise ApiError("Provide a resolution note before resolving this request.", 400)
    if status == "cancelled" and not clean_text(data.get("reason"), "Reason", 500):
        raise ApiError("Provide a reason for cancelling this request.", 400)

    previous = maintenance_request.status
    maintenance_request.status = status
    if status == "in_progress" and maintenance_request.started_at is None:
        maintenance_request.started_at = utcnow()
    if status == "resolved":
        maintenance_request.resolved_at = utcnow()
        maintenance_request.resolution_note = clean_text(
            data.get("resolution_note"), "Resolution note", 2000
        )
    if status == "cancelled":
        maintenance_request.reject_reason = clean_text(data.get("reason"), "Reason", 500)

    _add_update(
        maintenance_request,
        user,
        "status_changed",
        data.get("message") or data.get("reason"),
        old_status=previous,
        new_status=status,
    )
    _notify_request(maintenance_request, "Maintenance status changed", f"{previous} -> {status}")
    log_audit(
        "maintenance.status_changed",
        "MaintenanceRequest",
        maintenance_request.id,
        f"{previous} -> {status}",
        user.id,
    )
    db.session.commit()
    return jsonify({"request": maintenance_request.to_dict(detail=True)})


@bp.post("/maintenance/requests/<int:request_id>/updates")
@jwt_required()
def add_update(request_id):
    user = current_user()
    if not _can_work(user):
        raise ApiError("You do not have permission to update maintenance work.", 403)
    maintenance_request = _request_or_404(request_id)
    data = json_body()
    message = clean_text(data.get("message"), "Message", 2000, required=True)
    evidence_file = None
    file = request.files.get("evidence")
    if file is not None and getattr(file, "filename", ""):
        evidence_file = save_evidence(file, current_app.config["UPLOAD_FOLDER"])["filename"]
        _add_update(maintenance_request, user, "evidence_added", message, evidence_file=evidence_file)
    else:
        _add_update(maintenance_request, user, "note", message)
    db.session.commit()
    return jsonify({"request": maintenance_request.to_dict(detail=True)}), 201


@bp.post("/maintenance/requests/<int:request_id>/verify")
@jwt_required()
def verify_request(request_id):
    user = current_user()
    if not has_permission(user, "facility.verify"):
        raise ApiError("You are not authorized to verify maintenance work.", 403)
    maintenance_request = _request_or_404(request_id)
    if maintenance_request.status != "resolved":
        raise ApiError("Only a resolved request can be verified.", 409)
    data = json_body()
    facility = maintenance_request.facility
    unresolved_severe = InspectionFinding.query.join(Inspection).filter(
        Inspection.facility_id == facility.id,
        InspectionFinding.severity.in_({"high", "critical"}),
        InspectionFinding.status != "resolved",
    ).count()
    previous = maintenance_request.status
    maintenance_request.status = "verified"
    maintenance_request.verified_at = utcnow()
    _add_update(
        maintenance_request,
        user,
        "verified",
        data.get("message") or "Maintenance work verified.",
        old_status=previous,
        new_status="verified",
    )

    if maintenance_request.finding is not None:
        maintenance_request.finding.status = "resolved"

    if parse_bool(data.get("apply_facility_status")):
        if not has_permission(user, "facility.manage"):
            raise ApiError("You are not authorized to change facility availability.", 403)
        availability = str(data.get("facility_availability") or "not_verified").strip()
        if availability not in AVAILABILITY_STATUSES:
            raise ApiError("Choose a valid availability status.", 400)
        if availability == "available" and unresolved_severe:
            raise ApiError("Unresolved high or critical findings prevent marking this facility available.", 409)
        facility_previous = facility.availability
        reason = f"Verified maintenance request {maintenance_request.code}."
        facility.availability = availability
        facility.updated_by = user.id
        facility.last_updated_at = utcnow()
        db.session.add(
            FacilityAvailabilityHistory(
                facility=facility,
                previous_status=facility_previous,
                new_status=availability,
                reason=reason,
                changed_by=user.id,
            )
        )
        if facility_previous != availability:
            notify_facility_change(facility, facility_previous, reason)
        log_audit(
            "facility.availability_changed",
            "Facility",
            facility.id,
            f"{facility_previous} -> {availability}. Reason: {reason}",
            user.id,
        )

    log_audit(
        "maintenance.verified",
        "MaintenanceRequest",
        maintenance_request.id,
        f"Verified {maintenance_request.code}.",
        user.id,
    )
    db.session.commit()
    return jsonify({"request": maintenance_request.to_dict(detail=True)})


@bp.post("/maintenance/requests/<int:request_id>/reject")
@jwt_required()
@permission_required("maintenance.manage")
def reject_request(request_id):
    user = current_user()
    maintenance_request = _request_or_404(request_id)
    if maintenance_request.status in CLOSED_STATUSES:
        raise ApiError("This maintenance request is closed.", 409)
    reason = clean_text(json_body().get("reason"), "Reason", 500, required=True)
    previous = maintenance_request.status
    maintenance_request.status = "rejected"
    maintenance_request.reject_reason = reason
    _add_update(
        maintenance_request,
        user,
        "status_changed",
        reason,
        old_status=previous,
        new_status="rejected",
    )
    _notify_request(maintenance_request, "Maintenance request rejected", reason)
    log_audit(
        "maintenance.rejected",
        "MaintenanceRequest",
        maintenance_request.id,
        reason,
        user.id,
    )
    db.session.commit()
    return jsonify({"request": maintenance_request.to_dict(detail=True)})
