from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required

from .extensions import db
from .models import (
    AccessibleRoute,
    EmergencyContact,
    EmergencyFacility,
    FacilityStatus,
    FacilityStatusHistory,
    LiftDetail,
    Place,
    SosRequest,
    utcnow,
)
from .places import get_place_or_404, optional_viewer
from .scoring import recompute_place_score
from .utils import (
    ApiError,
    admin_required,
    current_user,
    json_body,
    parse_bool,
)

bp = Blueprint("accessibility", __name__, url_prefix="/api")

FACILITY_TYPES = {
    "lift",
    "ramp",
    "restroom",
    "entrance",
    "emergency_exit",
    "pathway",
    "parking",
    "other",
}
FACILITY_STATUSES = {
    "available",
    "unavailable",
    "under_maintenance",
    "blocked",
    "out_of_service",
    "unknown",
}


def _default_lift():
    return {
        "available": False,
        "lift_count": 0,
        "wheelchair_accessible": False,
        "dimensions": None,
        "capacity_kg": None,
        "braille_buttons": False,
        "audio_announcements": False,
        "emergency_alarm": False,
        "visual_indicators": False,
        "status": "unknown",
        "location": None,
        "alternative_route": None,
        "notes": None,
        "warning": "No lift is recorded for this place. Check the alternative accessible route.",
        "updated_at": None,
        "recorded": False,
    }


def _default_emergency():
    return {
        "accessible_exits": False,
        "evacuation_routes_wheelchair": False,
        "emergency_ramps": False,
        "stair_evacuation_support": False,
        "visual_fire_alarms": False,
        "audio_fire_alarms": False,
        "emergency_call_buttons": False,
        "first_aid": False,
        "nearby_medical": False,
        "assembly_point": None,
        "assistance_staff": False,
        "evac_assistance_elderly": False,
        "notes": None,
        "updated_at": None,
        "critical_warnings": [
            "Emergency accessibility has not been surveyed. Do not assume an "
            "accessible evacuation route exists."
        ],
        "recorded": False,
    }


def _clean_text(value, field, max_length=255):
    text = str(value or "").strip()
    if len(text) > max_length:
        raise ApiError(f"{field} must be {max_length} characters or fewer.", 400)
    return text or None


def _ensure_lift(place):
    if place.lift is None:
        lift = LiftDetail(place=place)
        db.session.add(lift)
        db.session.flush()
        return lift
    return place.lift


def _ensure_emergency(place):
    if place.emergency is None:
        emergency = EmergencyFacility(place=place)
        db.session.add(emergency)
        db.session.flush()
        return emergency
    return place.emergency


def _log_status(place, facility_type, status, notes, user):
    if facility_type not in FACILITY_TYPES:
        raise ApiError("Choose a valid facility type.", 400)
    if status not in FACILITY_STATUSES:
        raise ApiError("Choose a valid facility status.", 400)

    row = FacilityStatus.query.filter_by(
        place_id=place.id, facility_type=facility_type
    ).first()
    if row is None:
        row = FacilityStatus(place=place, facility_type=facility_type)
        db.session.add(row)
    row.status = status
    row.notes = notes
    row.updated_by = user.id if user else None
    db.session.flush()

    history = FacilityStatusHistory(
        place=place,
        facility_type=facility_type,
        status=status,
        notes=notes,
        changed_by=user.id if user else None,
    )
    db.session.add(history)

    if facility_type == "lift" and place.lift is not None:
        place.lift.status = status
    return row


def _accessibility_payload(place, viewer=None):
    lift = place.lift
    emergency = place.emergency
    lift_data = lift.to_dict() if lift else _default_lift()
    if lift:
        lift_data["recorded"] = True
    emergency_data = emergency.to_dict() if emergency else _default_emergency()
    if emergency:
        emergency_data["recorded"] = True

    my_sos = []
    if viewer is not None:
        my_sos = [
            item.to_dict()
            for item in SosRequest.query.filter_by(
                place_id=place.id, user_id=viewer.id
            )
            .order_by(SosRequest.created_at.desc())
            .limit(5)
            .all()
        ]

    return {
        "place": {"id": place.id, "name": place.name, "status": place.status},
        "score": place.score.to_dict() if place.score else None,
        "breakdown": place.breakdown.to_dict()
        if place.breakdown
        else None,
        "lift": lift_data,
        "emergency": emergency_data,
        "emergency_contacts": [contact.to_dict() for contact in place.emergency_contacts],
        "routes": [route.to_dict() for route in place.routes],
        "facility_statuses": [
            status.to_dict() for status in place.facility_statuses
        ],
        "status_history": [
            item.to_dict() for item in place.status_history[:20]
        ],
        "my_sos_requests": my_sos,
        "safety_notice": (
            "SOS requests are recorded in this platform for staff follow-up. "
            "They are not a replacement for local emergency services. Call your "
            "local emergency number if there is immediate danger."
        ),
    }


@bp.get("/places/<int:place_id>/accessibility")
@jwt_required(optional=True)
def get_accessibility(place_id):
    viewer = optional_viewer()
    place = get_place_or_404(place_id, viewer)
    return jsonify(_accessibility_payload(place, viewer))


@bp.patch("/places/<int:place_id>/lift")
@admin_required
def update_lift(place_id):
    user = current_user()
    place = db.session.get(Place, place_id)
    if place is None:
        raise ApiError("Public place not found.", 404)
    data = json_body()
    lift = _ensure_lift(place)

    boolean_fields = (
        "available",
        "wheelchair_accessible",
        "braille_buttons",
        "audio_announcements",
        "emergency_alarm",
        "visual_indicators",
    )
    for field in boolean_fields:
        if field in data:
            setattr(lift, field, parse_bool(data.get(field)))

    if "lift_count" in data:
        try:
            count = int(data["lift_count"])
        except (TypeError, ValueError):
            raise ApiError("Lift count must be a whole number.", 400) from None
        if not 0 <= count <= 100:
            raise ApiError("Lift count must be between 0 and 100.", 400)
        lift.lift_count = count

    if "capacity_kg" in data:
        if data.get("capacity_kg") in (None, ""):
            lift.capacity_kg = None
        else:
            try:
                capacity = int(data["capacity_kg"])
            except (TypeError, ValueError):
                raise ApiError("Lift capacity must be a whole number.", 400) from None
            if not 0 <= capacity <= 20000:
                raise ApiError("Lift capacity must be between 0 and 20000 kg.", 400)
            lift.capacity_kg = capacity

    if "status" in data:
        status = str(data.get("status") or "").strip().lower()
        if status not in {"working", "under_maintenance", "out_of_service", "unknown"}:
            raise ApiError("Choose a valid lift status.", 400)
        lift.status = status
        _log_status(place, "lift", status if status != "working" else "available", None, user)

    if "dimensions" in data:
        lift.dimensions = _clean_text(data.get("dimensions"), "Dimensions", 80)
    if "location" in data:
        lift.location = _clean_text(data.get("location"), "Lift location")
    if "alternative_route" in data:
        lift.alternative_route = _clean_text(
            data.get("alternative_route"), "Alternative route", 2000
        )
    if "notes" in data:
        lift.notes = _clean_text(data.get("notes"), "Lift notes", 2000)
    if lift.available and lift.lift_count == 0:
        lift.lift_count = 1

    lift.updated_by = user.id
    lift.updated_at = utcnow()
    recompute_place_score(place)
    db.session.commit()
    return jsonify(
        {
            "lift": {**lift.to_dict(), "recorded": True},
            "accessibility": _accessibility_payload(place, user),
        }
    )


@bp.patch("/places/<int:place_id>/emergency")
@admin_required
def update_emergency(place_id):
    user = current_user()
    place = db.session.get(Place, place_id)
    if place is None:
        raise ApiError("Public place not found.", 404)
    data = json_body()
    emergency = _ensure_emergency(place)

    for flag in EmergencyFacility.FLAGS:
        if flag in data:
            setattr(emergency, flag, parse_bool(data.get(flag)))
    if "assembly_point" in data:
        emergency.assembly_point = _clean_text(
            data.get("assembly_point"), "Assembly point"
        )
    if "notes" in data:
        emergency.notes = _clean_text(data.get("notes"), "Emergency notes", 2000)

    emergency.updated_by = user.id
    emergency.updated_at = utcnow()
    recompute_place_score(place)
    db.session.commit()
    return jsonify(
        {
            "emergency": {**emergency.to_dict(), "recorded": True},
            "accessibility": _accessibility_payload(place, user),
        }
    )


@bp.post("/places/<int:place_id>/emergency/contacts")
@admin_required
def create_contact(place_id):
    place = db.session.get(Place, place_id)
    if place is None:
        raise ApiError("Public place not found.", 404)
    data = json_body()
    name = _clean_text(data.get("name"), "Contact name", 120)
    phone = _clean_text(data.get("phone"), "Contact phone", 40)
    if not name or not phone:
        raise ApiError("Contact name and phone are required.", 400)
    contact = EmergencyContact(
        place=place,
        name=name,
        phone=phone,
        role=_clean_text(data.get("role"), "Contact role", 120),
        is_primary=parse_bool(data.get("is_primary")),
        sort_order=int(data.get("sort_order") or 0),
    )
    db.session.add(contact)
    db.session.commit()
    return jsonify({"contact": contact.to_dict()}), 201


@bp.delete("/emergency/contacts/<int:contact_id>")
@admin_required
def delete_contact(contact_id):
    contact = db.session.get(EmergencyContact, contact_id)
    if contact is None:
        raise ApiError("Emergency contact not found.", 404)
    db.session.delete(contact)
    db.session.commit()
    return "", 204


@bp.post("/places/<int:place_id>/routes")
@admin_required
def create_route(place_id):
    place = db.session.get(Place, place_id)
    if place is None:
        raise ApiError("Public place not found.", 404)
    data = json_body()
    name = _clean_text(data.get("name"), "Route name", 160)
    from_location = _clean_text(data.get("from_location"), "Starting point", 160)
    to_location = _clean_text(data.get("to_location"), "Destination", 160)
    if not name or not from_location or not to_location:
        raise ApiError("Route name, starting point and destination are required.", 400)
    route = AccessibleRoute(
        place=place,
        name=name,
        from_location=from_location,
        to_location=to_location,
        step_free=parse_bool(data.get("step_free"), default=True),
        blocked=parse_bool(data.get("blocked")),
        notes=_clean_text(data.get("notes"), "Route notes", 2000),
    )
    db.session.add(route)
    db.session.commit()
    return jsonify({"route": route.to_dict()}), 201


@bp.patch("/routes/<int:route_id>")
@admin_required
def update_route(route_id):
    route = db.session.get(AccessibleRoute, route_id)
    if route is None:
        raise ApiError("Accessible route not found.", 404)
    data = json_body()
    if "name" in data:
        name = _clean_text(data.get("name"), "Route name", 160)
        if not name:
            raise ApiError("Route name is required.", 400)
        route.name = name
    if "from_location" in data:
        value = _clean_text(data.get("from_location"), "Starting point", 160)
        if not value:
            raise ApiError("Starting point is required.", 400)
        route.from_location = value
    if "to_location" in data:
        value = _clean_text(data.get("to_location"), "Destination", 160)
        if not value:
            raise ApiError("Destination is required.", 400)
        route.to_location = value
    if "step_free" in data:
        route.step_free = parse_bool(data.get("step_free"))
    if "blocked" in data:
        route.blocked = parse_bool(data.get("blocked"))
    if "notes" in data:
        route.notes = _clean_text(data.get("notes"), "Route notes", 2000)
    route.updated_at = utcnow()
    db.session.commit()
    return jsonify({"route": route.to_dict()})


@bp.delete("/routes/<int:route_id>")
@admin_required
def delete_route(route_id):
    route = db.session.get(AccessibleRoute, route_id)
    if route is None:
        raise ApiError("Accessible route not found.", 404)
    db.session.delete(route)
    db.session.commit()
    return "", 204


@bp.patch("/places/<int:place_id>/facility-status")
@admin_required
def update_facility_status(place_id):
    user = current_user()
    place = db.session.get(Place, place_id)
    if place is None:
        raise ApiError("Public place not found.", 404)
    data = json_body()
    facility_type = str(data.get("facility_type") or "other").strip().lower()
    status = str(data.get("status") or "unknown").strip().lower()
    notes = _clean_text(data.get("notes"), "Status notes", 2000)
    row = _log_status(place, facility_type, status, notes, user)
    row.updated_at = utcnow()
    recompute_place_score(place)
    db.session.commit()
    return jsonify(
        {
            "facility_status": row.to_dict(),
            "accessibility": _accessibility_payload(place, user),
        }
    )


@bp.get("/facility-statuses")
def public_facility_statuses():
    query = FacilityStatus.query.join(Place).filter(Place.status == "approved")
    status = (request.args.get("status") or "").strip().lower()
    if status in FACILITY_STATUSES:
        query = query.filter(FacilityStatus.status == status)
    rows = query.order_by(FacilityStatus.updated_at.desc()).limit(100).all()
    return jsonify({"facility_statuses": [row.to_dict() for row in rows]})
