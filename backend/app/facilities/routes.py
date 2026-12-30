from flask import Blueprint, current_app, jsonify, request
from flask_jwt_extended import jwt_required
from sqlalchemy import func, or_

from ..common import clean_code, clean_text, parse_int
from ..extensions import db
from ..security.guards import permission_required
from ..security.models import log_audit
from ..utils import (
    DOCUMENT_TYPES,
    ApiError,
    current_user,
    json_body,
    paginate,
    parse_bool,
    save_evidence,
)
from .models import (
    AVAILABILITY_STATUSES,
    FACILITY_CATEGORIES,
    Facility,
    FacilityAvailabilityHistory,
    FacilityEvidence,
    Notification,
)

bp = Blueprint("facilities", __name__, url_prefix="/api")
facilities_bp = bp


def facility_timestamp():
    from ..models import utcnow

    return utcnow()


def permission_check(user, permission):
    from ..security.models import has_permission

    return has_permission(user, permission)


def _facility_or_404(facility_id):
    facility = db.session.get(Facility, facility_id)
    if facility is None or not facility.active:
        raise ApiError("Facility not found.", 404)
    return facility


def _reference(model, value, field):
    facility_id = parse_int(value, field, minimum=1)
    row = db.session.get(model, facility_id)
    if row is None:
        raise ApiError(f"Select a valid {field.lower().replace('_', ' ')}.", 400)
    return row


def _location_from_payload(data):
    from ..campus.models import Building, Campus, Floor, Institution, Room
    from ..models import Place

    location = {}
    if data.get("institution_id") not in (None, ""):
        location["institution"] = _reference(Institution, data["institution_id"], "Institution")
    if data.get("campus_id") not in (None, ""):
        location["campus"] = _reference(Campus, data["campus_id"], "Campus")
    if data.get("building_id") not in (None, ""):
        location["building"] = _reference(Building, data["building_id"], "Building")
    if data.get("floor_id") not in (None, ""):
        location["floor"] = _reference(Floor, data["floor_id"], "Floor")
    if data.get("room_id") not in (None, ""):
        location["room"] = _reference(Room, data["room_id"], "Room")
    if data.get("place_id") not in (None, ""):
        location["place"] = _reference(Place, data["place_id"], "Public place")

    if "campus" in location and "institution" not in location:
        location["institution"] = location["campus"].institution
    if "building" in location:
        location["campus"] = location["building"].campus
        location["institution"] = location["building"].campus.institution
    if "floor" in location:
        location["building"] = location["floor"].building
        location["campus"] = location["building"].campus
        location["institution"] = location["campus"].institution
    if "room" in location:
        location["floor"] = location["room"].floor
        location["building"] = location["floor"].building
        location["campus"] = location["building"].campus
        location["institution"] = location["campus"].institution
    return location


def _apply_location(facility, location):
    for key in ("institution", "campus", "building", "floor", "room", "place"):
        setattr(facility, f"{key}_id", location[key].id if key in location else None)


def notify_facility_change(facility, previous_status, reason):
    roles = {"super_admin", "admin", "campus_manager", "institution_admin", "maintenance_staff"}
    from ..models import User
    from ..security.models import effective_roles

    users = [user for user in User.query.filter_by(is_active=True).all() if effective_roles(user) & roles]
    title = f"Facility status changed: {facility.name}"
    message = (
        f"{facility.code} changed from {previous_status} to {facility.availability}."
        + (f" Reason: {reason}" if reason else "")
    )
    for user in users:
        db.session.add(
            Notification(
                user_id=user.id,
                title=title,
                message=message,
                category="facility",
                severity="warning" if facility.availability not in {"available", "not_verified"} else "info",
                link=f"/facilities/{facility.id}",
            )
        )


@facilities_bp.get("/facilities")
def list_facilities():
    query = Facility.query.filter(Facility.active.is_(True))
    search = (request.args.get("q") or "").strip()
    institution_id = request.args.get("institution_id")
    campus_id = request.args.get("campus_id")
    building_id = request.args.get("building_id")
    floor_id = request.args.get("floor_id")
    place_id = request.args.get("place_id")
    category = (request.args.get("category") or "").strip()
    availability = (request.args.get("availability") or "").strip()

    if search:
        pattern = f"%{search}%"
        query = query.filter(
            or_(Facility.name.ilike(pattern), Facility.code.ilike(pattern))
        )
    for field, value in (
        ("institution_id", institution_id),
        ("campus_id", campus_id),
        ("building_id", building_id),
        ("floor_id", floor_id),
        ("place_id", place_id),
    ):
        if value:
            query = query.filter(getattr(Facility, field) == parse_int(value, field, minimum=1))
    if category in FACILITY_CATEGORIES:
        query = query.filter(Facility.category == category)
    if availability in AVAILABILITY_STATUSES:
        query = query.filter(Facility.availability == availability)

    sort = (request.args.get("sort") or "name").strip()
    if sort == "updated":
        query = query.order_by(Facility.last_updated_at.desc())
    else:
        query = query.order_by(Facility.name.asc())

    result = paginate(query)
    return jsonify(
        {
            "facilities": [item.to_dict() for item in result["items"]],
            "meta": {
                "page": result["page"],
                "per_page": result["per_page"],
                "total": result["total"],
                "pages": result["pages"],
            },
        }
    )


@facilities_bp.get("/facilities/<int:facility_id>")
def get_facility(facility_id):
    return jsonify({"facility": _facility_or_404(facility_id).to_dict(detail=True)})


@facilities_bp.post("/facilities")
@jwt_required()
@permission_required("facility.manage")
def create_facility():
    user = current_user()
    data = json_body()
    name = clean_text(data.get("name"), "Name", 180, required=True)
    category = str(data.get("category") or "").strip()
    if category not in FACILITY_CATEGORIES:
        raise ApiError("Choose a valid facility category.", 400)
    code = clean_code(data.get("code") or name)
    if Facility.query.filter_by(code=code).first():
        raise ApiError("A facility with this code already exists.", 409)
    availability = str(data.get("availability") or "not_verified").strip()
    if availability not in AVAILABILITY_STATUSES:
        raise ApiError("Choose a valid availability status.", 400)

    facility = Facility(
        code=code,
        name=name,
        category=category,
        description=clean_text(data.get("description"), "Description", 2000),
        availability="not_verified",
        condition=clean_text(data.get("condition"), "Condition", 40),
        notes=clean_text(data.get("notes"), "Notes", 2000),
        created_at=facility_timestamp(),
        updated_by=user.id,
    )
    _apply_location(facility, _location_from_payload(data))
    db.session.add(facility)
    db.session.flush()
    db.session.add(
        FacilityAvailabilityHistory(
            facility=facility,
            new_status="not_verified",
            reason="Facility registered; verification is pending.",
            changed_by=user.id,
        )
    )
    log_audit(
        "facility.created",
        "Facility",
        facility.id,
        f"Created {facility.code} ({category}).",
        user.id,
    )
    db.session.commit()
    return jsonify({"facility": facility.to_dict(detail=True)}), 201


@facilities_bp.patch("/facilities/<int:facility_id>/availability")
@jwt_required()
@permission_required("facility.manage")
def update_availability(facility_id):
    user = current_user()
    facility = _facility_or_404(facility_id)
    data = json_body()
    status = str(data.get("availability") or "").strip()
    if status not in AVAILABILITY_STATUSES:
        raise ApiError("Choose a valid availability status.", 400)
    reason = clean_text(data.get("reason"), "Reason", 500)
    if status != facility.availability and status != "not_verified" and not reason:
        raise ApiError("Provide a reason for this availability change.", 400)

    previous = facility.availability
    facility.availability = status
    facility.updated_by = user.id
    facility.last_updated_at = facility_timestamp()
    if "condition" in data:
        facility.condition = clean_text(data.get("condition"), "Condition", 40)
    if "notes" in data:
        facility.notes = clean_text(data.get("notes"), "Notes", 2000)

    if parse_bool(data.get("verify")) and status == "available":
        if not permission_check(user, "facility.verify"):
            raise ApiError("You are not authorized to verify facility availability.", 403)
        facility.verified = True
        facility.last_verified_at = facility_timestamp()
        facility.verified_by = user.id

    db.session.add(
        FacilityAvailabilityHistory(
            facility=facility,
            previous_status=previous,
            new_status=status,
            reason=reason,
            changed_by=user.id,
        )
    )
    if previous != status:
        notify_facility_change(facility, previous, reason)
    log_audit(
        "facility.availability_changed",
        "Facility",
        facility.id,
        f"{previous} -> {status}. Reason: {reason or 'Not provided'}",
        user.id,
    )
    db.session.commit()
    return jsonify({"facility": facility.to_dict(detail=True)})


@facilities_bp.get("/facilities/<int:facility_id>/history")
def facility_history(facility_id):
    facility = _facility_or_404(facility_id)
    rows = FacilityAvailabilityHistory.query.filter_by(facility_id=facility.id).order_by(
        FacilityAvailabilityHistory.created_at.desc()
    ).all()
    return jsonify({"history": [row.to_dict() for row in rows]})


@facilities_bp.post("/facilities/<int:facility_id>/evidence")
@jwt_required()
@permission_required("facility.manage")
def add_facility_evidence(facility_id):
    facility = _facility_or_404(facility_id)
    user = current_user()
    upload = request.files.get("file") or request.files.get("photo")
    saved = save_evidence(upload, current_app.config["UPLOAD_FOLDER"])
    default_type = "document" if saved["filename"].endswith(
        tuple(DOCUMENT_TYPES)
    ) else "photo"
    evidence = FacilityEvidence(
        facility=facility,
        uploaded_by=user.id,
        title=clean_text(request.form.get("title"), "Title", 160) or "Supporting evidence",
        filename=saved["filename"],
        original_name=saved["original_name"],
        content_type=saved["content_type"],
        size=saved["size"],
        evidence_type=clean_text(
            request.form.get("evidence_type") or default_type, "Evidence type", 40
        ),
    )
    db.session.add(evidence)
    log_audit(
        "facility.evidence_added",
        "Facility",
        facility.id,
        f"Added evidence {saved['filename']}.",
        user.id,
    )
    db.session.commit()
    return jsonify({"evidence": evidence.to_dict()}), 201


@facilities_bp.get("/facilities/stats")
def facility_stats():
    rows = (
        db.session.query(Facility.availability, func.count(Facility.id))
        .filter(Facility.active.is_(True))
        .group_by(Facility.availability)
        .all()
    )
    counts = {status: 0 for status in AVAILABILITY_STATUSES}
    for status, count in rows:
        counts[status] = count
    return jsonify({"total": sum(counts.values()), "by_status": counts})


@facilities_bp.get("/notifications")
@jwt_required()
def my_notifications():
    user = current_user()
    query = Notification.query.filter_by(user_id=user.id)
    if request.args.get("unread") == "1":
        query = query.filter(Notification.is_read.is_(False))
    rows = query.order_by(Notification.created_at.desc()).limit(100).all()
    return jsonify({"notifications": [row.to_dict() for row in rows]})


@facilities_bp.patch("/notifications/<int:notification_id>/read")
@jwt_required()
def mark_notification_read(notification_id):
    user = current_user()
    notification = db.session.get(Notification, notification_id)
    if notification is None or notification.user_id != user.id:
        raise ApiError("Notification not found.", 404)
    notification.is_read = True
    db.session.commit()
    return jsonify({"notification": notification.to_dict()})
