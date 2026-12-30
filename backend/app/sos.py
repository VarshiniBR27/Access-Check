from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required

from .extensions import db
from .models import (
    SOS_STATUSES,
    SOS_TYPES,
    Place,
    SosRequest,
    User,
    utcnow,
)
from .security.guards import rate_limited, sos_limiter, write_limiter
from .utils import ApiError, admin_required, current_user, json_body, paginate

bp = Blueprint("sos", __name__, url_prefix="/api")

OPEN_STATUSES = {"pending", "accepted", "assistance_provided"}
SAFETY_NOTICE = (
    "This SOS request is recorded for platform staff and administrators. "
    "It does not automatically contact police, ambulance, fire, or other "
    "emergency services. Call your local emergency number if there is "
    "immediate danger."
)


def _contacts_for(place):
    primary = [contact for contact in place.emergency_contacts if contact.is_primary]
    ordered = primary + [
        contact for contact in place.emergency_contacts if not contact.is_primary
    ]
    return [contact.to_dict() for contact in ordered]


@bp.post("/sos")
@jwt_required()
@rate_limited(sos_limiter, "sos-create")
def create_sos():
    user = current_user()
    data = json_body()
    try:
        place_id = int(data.get("place_id"))
    except (TypeError, ValueError):
        raise ApiError("Select the public place where you need assistance.", 400) from None
    place = db.session.get(Place, place_id)
    if place is None or place.status != "approved":
        raise ApiError("Select an approved public place.", 400)

    emergency_type = str(data.get("emergency_type") or "other").strip().lower()
    if emergency_type not in SOS_TYPES:
        raise ApiError("Choose a valid emergency type.", 400)
    message = str(data.get("message") or "").strip()
    if len(message) > 1000:
        raise ApiError("Message must be 1000 characters or fewer.", 400)
    contact_number = str(data.get("contact_number") or "").strip()
    if len(contact_number) > 40:
        raise ApiError("Contact number must be 40 characters or fewer.", 400)
    location_note = str(data.get("location_note") or "").strip()
    if len(location_note) > 255:
        raise ApiError("Location note must be 255 characters or fewer.", 400)

    duplicate = SosRequest.query.filter(
        SosRequest.user_id == user.id,
        SosRequest.place_id == place.id,
        SosRequest.status.in_(OPEN_STATUSES),
    ).first()
    if duplicate is not None:
        return (
            jsonify(
                {
                    "sos_request": duplicate.to_dict(),
                    "emergency_contacts": _contacts_for(place),
                    "notification": {
                        "staff_notified": True,
                        "external_services_contacted": False,
                        "message": SAFETY_NOTICE,
                    },
                    "duplicate": True,
                }
            ),
            200,
        )

    sos = SosRequest(
        place=place,
        user=user,
        emergency_type=emergency_type,
        message=message or None,
        contact_number=contact_number or None,
        location_note=location_note or None,
        status="pending",
    )
    db.session.add(sos)
    db.session.commit()

    staff_count = User.query.filter_by(role="admin", is_active=True).count()
    return (
        jsonify(
            {
                "sos_request": sos.to_dict(),
                "emergency_contacts": _contacts_for(place),
                "notification": {
                    "staff_notified": staff_count > 0,
                    "staff_alert_recipients": staff_count,
                    "external_services_contacted": False,
                    "message": SAFETY_NOTICE,
                },
            }
        ),
        201,
    )


@bp.get("/sos/mine")
@jwt_required()
def my_sos_requests():
    user = current_user()
    status = (request.args.get("status") or "").strip().lower()
    query = SosRequest.query.filter_by(user_id=user.id)
    if status in SOS_STATUSES:
        query = query.filter(SosRequest.status == status)
    query = query.order_by(SosRequest.created_at.desc())
    result = paginate(query, default_per_page=20)
    return jsonify(
        {
            "sos_requests": [item.to_dict() for item in result["items"]],
            "meta": {
                "page": result["page"],
                "per_page": result["per_page"],
                "total": result["total"],
                "pages": result["pages"],
            },
        }
    )


@bp.patch("/sos/<int:sos_id>")
@jwt_required()
@rate_limited(write_limiter, "sos-update")
def update_sos(sos_id):
    user = current_user()
    sos = db.session.get(SosRequest, sos_id)
    if sos is None:
        raise ApiError("SOS request not found.", 404)
    if sos.user_id != user.id and not user.is_admin:
        raise ApiError("You do not have permission to update this SOS request.", 403)

    data = json_body()
    status = str(data.get("status") or "").strip().lower()
    if status not in SOS_STATUSES:
        raise ApiError("Choose a valid SOS status.", 400)
    note = str(data.get("response_note") or "").strip()
    if len(note) > 1000:
        raise ApiError("Response note must be 1000 characters or fewer.", 400)

    if not user.is_admin:
        if status != "cancelled":
            raise ApiError("You can only cancel your own pending SOS request.", 403)
        if sos.status not in {"pending", "accepted"}:
            raise ApiError("This SOS request can no longer be cancelled.", 400)
    else:
        if sos.status in {"resolved", "cancelled"} and status != sos.status:
            raise ApiError("This SOS request is already closed.", 400)
        if status in {"accepted", "assistance_provided", "resolved"}:
            sos.handled_by = user.id
            sos.handled_at = sos.handled_at or utcnow()

    sos.status = status
    if note:
        sos.response_note = note
    if status == "resolved":
        sos.resolved_at = utcnow()
    if status == "cancelled" and not user.is_admin:
        sos.response_note = sos.response_note or "Cancelled by the person who requested help."
    sos.updated_at = utcnow()
    db.session.commit()
    return jsonify({"sos_request": sos.to_dict()})


@bp.get("/admin/sos")
@admin_required
def admin_list_sos():
    status = (request.args.get("status") or "").strip().lower()
    query = SosRequest.query
    if status in SOS_STATUSES:
        query = query.filter(SosRequest.status == status)
    query = query.order_by(
        SosRequest.status.in_(OPEN_STATUSES).desc(),
        SosRequest.created_at.desc(),
    )
    result = paginate(query, default_per_page=20)
    return jsonify(
        {
            "sos_requests": [item.to_dict() for item in result["items"]],
            "meta": {
                "page": result["page"],
                "per_page": result["per_page"],
                "total": result["total"],
                "pages": result["pages"],
            },
        }
    )


@bp.get("/admin/sos/<int:sos_id>")
@admin_required
def admin_get_sos(sos_id):
    sos = db.session.get(SosRequest, sos_id)
    if sos is None:
        raise ApiError("SOS request not found.", 404)
    return jsonify(
        {
            "sos_request": sos.to_dict(),
            "emergency_contacts": _contacts_for(sos.place),
        }
    )
