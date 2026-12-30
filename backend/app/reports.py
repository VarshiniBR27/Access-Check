from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required

from .extensions import db
from .models import (
    FeatureObservation,
    Report,
    ReportVerification,
    utcnow,
)
from .scoring import recompute_place_score
from .utils import ApiError, admin_required, current_user, json_body, paginate

bp = Blueprint("reports", __name__, url_prefix="/api/reports")

VALID_STATUSES = {"pending", "approved", "rejected"}


@bp.get("/mine")
@jwt_required()
def my_reports():
    user = current_user()
    query = Report.query.filter_by(user_id=user.id)
    status = (request.args.get("status") or "").strip().lower()
    if status in VALID_STATUSES:
        query = query.filter(Report.status == status)
    query = query.order_by(Report.created_at.desc())
    result = paginate(query, default_per_page=20)
    return jsonify(
        {
            "reports": [report.to_dict(include_ai=True) for report in result["items"]],
            "meta": {
                "page": result["page"],
                "per_page": result["per_page"],
                "total": result["total"],
                "pages": result["pages"],
            },
        }
    )


@bp.get("")
@admin_required
def list_reports():
    query = Report.query
    status = (request.args.get("status") or "").strip().lower()
    if status in VALID_STATUSES:
        query = query.filter(Report.status == status)
    query = query.order_by(Report.created_at.desc())
    result = paginate(query, default_per_page=20)
    return jsonify(
        {
            "reports": [report.to_dict(include_ai=True) for report in result["items"]],
            "meta": {
                "page": result["page"],
                "per_page": result["per_page"],
                "total": result["total"],
                "pages": result["pages"],
            },
        }
    )


@bp.post("/<int:report_id>/verify")
@admin_required
def verify_report(report_id):
    admin = current_user()
    report = db.session.get(Report, report_id)
    if report is None:
        raise ApiError("Report not found.", 404)
    if report.status != "pending":
        raise ApiError("This report has already been reviewed.", 409)

    data = json_body()
    decision = str(data.get("decision") or "").strip().lower()
    notes = str(data.get("notes") or "").strip()
    if decision not in {"approved", "rejected"}:
        raise ApiError("Decision must be approved or rejected.", 400)
    if decision == "rejected" and not notes:
        raise ApiError("Add a reason so the contributor understands the rejection.", 400)

    report.status = decision
    report.reviewed_at = utcnow()
    db.session.add(
        ReportVerification(
            report=report,
            admin_id=admin.id,
            decision=decision,
            notes=notes or None,
        )
    )

    if (
        decision == "approved"
        and report.feature_id
        and report.observed_status in {"present", "absent"}
    ):
        observation = FeatureObservation.query.filter_by(
            place_id=report.place_id, feature_id=report.feature_id
        ).first()
        if observation is None:
            observation = FeatureObservation(
                place_id=report.place_id, feature_id=report.feature_id
            )
            db.session.add(observation)
        observation.status = report.observed_status
        observation.verified = True
        observation.last_report_id = report.id
        recompute_place_score(report.place)

    db.session.commit()
    score = report.place.score.to_dict() if report.place and report.place.score else None
    return jsonify({"report": report.to_dict(include_ai=True), "score": score})
