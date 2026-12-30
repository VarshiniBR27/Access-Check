from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required
from sqlalchemy import func, or_

from ..extensions import db
from ..facilities.models import Notification
from ..models import SOS_STATUSES, Place, SosRequest, utcnow
from ..security.guards import permission_required, rate_limited, write_limiter
from ..security.models import has_permission, log_audit
from ..sos import SAFETY_NOTICE, _contacts_for
from ..utils import ApiError, current_user, json_body, paginate
from .models import EmergencyResponseLog

bp = Blueprint("emergency", __name__, url_prefix="/api")

ALLOWED_TRANSITIONS = {
    "pending": {"accepted", "cancelled"},
    "accepted": {"assistance_provided", "resolved", "cancelled"},
    "assistance_provided": {"resolved", "cancelled"},
    "resolved": set(),
    "cancelled": set(),
}

STATUS_MESSAGES = {
    "accepted": "An emergency responder has accepted your SOS request.",
    "assistance_provided": "Assistance has been recorded for your SOS request.",
    "resolved": "Your SOS request has been resolved by the response team.",
    "cancelled": "Your SOS request was cancelled by the response team.",
}


def _can_manage(user):
    return has_permission(user, "emergency.manage") or has_permission(
        user, "emergency.respond"
    )


def _sos_or_404(sos_id):
    sos = db.session.get(SosRequest, sos_id)
    if sos is None:
        raise ApiError("SOS request not found.", 404)
    return sos


def _detail(sos):
    logs = EmergencyResponseLog.query.filter_by(sos_request_id=sos.id).order_by(
        EmergencyResponseLog.created_at.asc(), EmergencyResponseLog.id.asc()
    )
    return {
        "sos_request": sos.to_dict(),
        "emergency_contacts": _contacts_for(sos.place),
        "response_log": [item.to_dict() for item in logs],
        "safety_notice": SAFETY_NOTICE,
    }


def _notify_requester(sos, status, note):
    message = STATUS_MESSAGES[status]
    if note:
        message = f"{message} Responder note: {note[:300]}"
    message = f"{message} {SAFETY_NOTICE}"
    db.session.add(
        Notification(
            user_id=sos.user_id,
            title=f"SOS update: {status.replace('_', ' ')}",
            message=message,
            category="emergency",
            severity="critical" if status != "resolved" else "success",
            link="/dashboard",
        )
    )


def _transition(sos_id, target):
    user = current_user()
    if not _can_manage(user):
        raise ApiError("You do not have permission to respond to SOS requests.", 403)
    sos = _sos_or_404(sos_id)
    if target not in SOS_STATUSES:
        raise ApiError("Choose a valid SOS status.", 400)
    if sos.status in ALLOWED_TRANSITIONS and target not in ALLOWED_TRANSITIONS[sos.status]:
        raise ApiError(
            f"Cannot move this SOS request from {sos.status} to {target}.", 409
        )
    if sos.status == target:
        raise ApiError("This SOS request is already in that status.", 409)

    data = json_body()
    note = str(data.get("note") or data.get("response_note") or "").strip()
    if len(note) > 1000:
        raise ApiError("Response note must be 1000 characters or fewer.", 400)
    if target == "resolved" and not note:
        raise ApiError("Add a resolution note before resolving this SOS request.", 400)

    previous = sos.status
    sos.status = target
    if target in {"accepted", "assistance_provided", "resolved"}:
        sos.handled_by = user.id
        sos.handled_at = sos.handled_at or utcnow()
    if note:
        sos.response_note = note
    if target == "resolved":
        sos.resolved_at = utcnow()
    sos.updated_at = utcnow()

    db.session.add(
        EmergencyResponseLog(
            sos_request=sos,
            responder=user,
            action=target,
            previous_status=previous,
            new_status=target,
            note=note or None,
        )
    )
    _notify_requester(sos, target, note)
    log_audit(
        f"emergency.{target}",
        "SosRequest",
        sos.id,
        f"{previous} -> {target}. Place: {sos.place.name if sos.place else sos.place_id}.",
        user.id,
    )
    db.session.commit()
    return jsonify(_detail(sos))


@bp.get("/emergency/stats")
@jwt_required()
@permission_required("emergency.manage")
def emergency_stats():
    rows = (
        SosRequest.query.with_entities(SosRequest.status, func.count(SosRequest.id))
        .group_by(SosRequest.status)
        .all()
    )
    counts = {status: 0 for status in SOS_STATUSES}
    for status, count in rows:
        counts[status] = count
    open_statuses = {"pending", "accepted", "assistance_provided"}
    return jsonify(
        {
            "counts": counts,
            "open": sum(counts[status] for status in open_statuses),
            "total": sum(counts.values()),
            "safety_notice": SAFETY_NOTICE,
        }
    )


@bp.get("/emergency/sos")
@jwt_required()
@permission_required("emergency.manage")
def emergency_sos_queue():
    status = (request.args.get("status") or "").strip().lower()
    query = SosRequest.query.join(Place)
    if status in SOS_STATUSES:
        query = query.filter(SosRequest.status == status)
    search = (request.args.get("q") or "").strip()
    if search:
        query = query.filter(
            or_(
                Place.name.like(f"%{search}%"),
                SosRequest.message.like(f"%{search}%"),
                SosRequest.location_note.like(f"%{search}%"),
            )
        )
    query = query.order_by(
        SosRequest.status.in_({"pending", "accepted", "assistance_provided"}).desc(),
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
            "safety_notice": SAFETY_NOTICE,
        }
    )


@bp.get("/emergency/sos/<int:sos_id>")
@jwt_required()
@permission_required("emergency.manage")
def emergency_sos_detail(sos_id):
    return jsonify(_detail(_sos_or_404(sos_id)))


@bp.post("/emergency/sos/<int:sos_id>/accept")
@jwt_required()
@rate_limited(write_limiter, "emergency-accept")
def accept_sos(sos_id):
    return _transition(sos_id, "accepted")


@bp.post("/emergency/sos/<int:sos_id>/assistance")
@jwt_required()
@rate_limited(write_limiter, "emergency-assistance")
def record_assistance(sos_id):
    return _transition(sos_id, "assistance_provided")


@bp.post("/emergency/sos/<int:sos_id>/resolve")
@jwt_required()
@rate_limited(write_limiter, "emergency-resolve")
def resolve_sos(sos_id):
    return _transition(sos_id, "resolved")


@bp.post("/emergency/sos/<int:sos_id>/cancel")
@jwt_required()
@rate_limited(write_limiter, "emergency-cancel")
def cancel_sos(sos_id):
    return _transition(sos_id, "cancelled")
