from flask import Blueprint, jsonify, request
from sqlalchemy import and_, func, or_

from .extensions import db
from .ml import training_summary
from .models import (
    AccessibilityBreakdown,
    AccessibilityScore,
    Admin,
    Category,
    EmergencyFacility,
    FacilityStatus,
    Feedback,
    LiftDetail,
    Place,
    Report,
    Review,
    SosRequest,
    UploadedImage,
    User,
)
from .utils import ApiError, admin_required, current_user, json_body, paginate

bp = Blueprint("admin", __name__, url_prefix="/api/admin")

RATING_KEYS = [
    "Highly Accessible",
    "Partially Accessible",
    "Not Accessible",
    "Unverified",
]
CLASSIFICATION_KEYS = [
    "Fully Accessible",
    "Partially Accessible",
    "Not Accessible",
    "Unverified",
]


def rating_distribution():
    counts = {key: 0 for key in RATING_KEYS}
    rows = (
        db.session.query(AccessibilityScore.rating, func.count(AccessibilityScore.id))
        .join(Place, AccessibilityScore.place_id == Place.id)
        .filter(Place.status == "approved")
        .group_by(AccessibilityScore.rating)
        .all()
    )
    for rating, count in rows:
        counts[rating] = count
    return counts


def classification_distribution():
    counts = {key: 0 for key in CLASSIFICATION_KEYS}
    rows = (
        db.session.query(
            AccessibilityBreakdown.classification,
            func.count(AccessibilityBreakdown.id),
        )
        .join(Place, AccessibilityBreakdown.place_id == Place.id)
        .filter(Place.status == "approved")
        .group_by(AccessibilityBreakdown.classification)
        .all()
    )
    for classification, count in rows:
        if classification in counts:
            counts[classification] = count
    return counts


def lift_statistics():
    approved = Place.query.filter_by(status="approved")
    approved_ids = [place.id for place in approved.all()]
    if not approved_ids:
        return {
            "with_lift": 0,
            "working_lifts": 0,
            "under_maintenance": 0,
            "out_of_service": 0,
            "wheelchair_accessible_lifts": 0,
        }
    lifts = LiftDetail.query.filter(LiftDetail.place_id.in_(approved_ids)).all()
    return {
        "with_lift": sum(1 for lift in lifts if lift.available),
        "working_lifts": sum(1 for lift in lifts if lift.available and lift.status == "working"),
        "under_maintenance": sum(
            1 for lift in lifts if lift.available and lift.status == "under_maintenance"
        ),
        "out_of_service": sum(
            1 for lift in lifts if lift.available and lift.status == "out_of_service"
        ),
        "wheelchair_accessible_lifts": sum(
            1 for lift in lifts if lift.available and lift.wheelchair_accessible
        ),
    }


def emergency_statistics():
    approved_ids = [place.id for place in Place.query.filter_by(status="approved").all()]
    if not approved_ids:
        return {
            "surveyed": 0,
            "accessible_exits": 0,
            "wheelchair_evacuation_routes": 0,
            "visual_fire_alarms": 0,
            "audio_fire_alarms": 0,
            "assistance_staff": 0,
        }
    rows = EmergencyFacility.query.filter(
        EmergencyFacility.place_id.in_(approved_ids)
    ).all()
    return {
        "surveyed": len(rows),
        "accessible_exits": sum(1 for row in rows if row.accessible_exits),
        "wheelchair_evacuation_routes": sum(
            1 for row in rows if row.evacuation_routes_wheelchair
        ),
        "visual_fire_alarms": sum(1 for row in rows if row.visual_fire_alarms),
        "audio_fire_alarms": sum(1 for row in rows if row.audio_fire_alarms),
        "assistance_staff": sum(1 for row in rows if row.assistance_staff),
    }


@bp.get("/stats")
@admin_required
def stats():
    ratings = rating_distribution()
    sos_by_status = {key: 0 for key in ("pending", "accepted", "assistance_provided", "resolved", "cancelled")}
    for status, count in (
        db.session.query(SosRequest.status, func.count(SosRequest.id))
        .group_by(SosRequest.status)
        .all()
    ):
        sos_by_status[status] = count
    feedback_by_status = {key: 0 for key in ("pending", "verified", "rejected")}
    for status, count in (
        db.session.query(Feedback.status, func.count(Feedback.id))
        .group_by(Feedback.status)
        .all()
    ):
        feedback_by_status[status] = count
    return jsonify(
        {
            "total_users": User.query.count(),
            "active_users": User.query.filter_by(is_active=True).count(),
            "total_places": Place.query.count(),
            "approved_places": Place.query.filter_by(status="approved").count(),
            "pending_places": Place.query.filter_by(status="pending").count(),
            "rejected_places": Place.query.filter_by(status="rejected").count(),
            "total_reports": Report.query.count(),
            "pending_reports": Report.query.filter_by(status="pending").count(),
            "verified_reports": Report.query.filter_by(status="approved").count(),
            "rejected_reports": Report.query.filter_by(status="rejected").count(),
            "total_reviews": Review.query.count(),
            "categories": Category.query.count(),
            "uploaded_images": UploadedImage.query.count(),
            "rating_distribution": ratings,
            "classification_distribution": classification_distribution(),
            "lifts": lift_statistics(),
            "emergency": emergency_statistics(),
            "sos_by_status": sos_by_status,
            "pending_sos": sos_by_status["pending"],
            "resolved_sos": sos_by_status["resolved"],
            "feedback_by_status": feedback_by_status,
            "pending_feedback": feedback_by_status["pending"],
            "temporary_facility_issues": FacilityStatus.query.filter(
                FacilityStatus.status.in_(
                    {"blocked", "unavailable", "under_maintenance", "out_of_service"}
                )
            ).count(),
        }
    )


@bp.get("/users")
@admin_required
def list_users():
    query = User.query
    search = (request.args.get("q") or "").strip()
    if search:
        pattern = f"%{search}%"
        query = query.filter(or_(User.name.ilike(pattern), User.email.ilike(pattern)))
    query = query.order_by(User.created_at.desc())
    result = paginate(query, default_per_page=20)
    items = []
    for user in result["items"]:
        data = user.to_dict(private=True)
        data["reports_count"] = len(user.reports)
        data["reviews_count"] = len(user.reviews)
        data["suggested_places_count"] = len(user.places)
        data["admin"] = user.is_admin
        items.append(data)
    return jsonify(
        {
            "users": items,
            "meta": {
                "page": result["page"],
                "per_page": result["per_page"],
                "total": result["total"],
                "pages": result["pages"],
            },
        }
    )


@bp.patch("/users/<int:user_id>")
@admin_required
def update_user(user_id):
    admin = current_user()
    user = db.session.get(User, user_id)
    if user is None:
        raise ApiError("User not found.", 404)

    data = json_body()
    if "role" in data:
        role = str(data.get("role") or "").strip().lower()
        if role not in {"user", "admin"}:
            raise ApiError("Role must be user or admin.", 400)
        if user.id == admin.id and role != "admin":
            raise ApiError("You cannot demote your own administrator account.", 400)
        user.role = role
        if role == "admin" and user.admin_profile is None:
            db.session.add(Admin(user_id=user.id))
        if role == "user" and user.admin_profile is not None:
            db.session.delete(user.admin_profile)

    if "is_active" in data:
        active = data.get("is_active")
        active = active if isinstance(active, bool) else str(active).lower() in {"1", "true", "yes", "on"}
        if user.id == admin.id and not active:
            raise ApiError("You cannot deactivate your own administrator account.", 400)
        user.is_active = active

    db.session.commit()
    result = user.to_dict(private=True)
    result["admin"] = user.is_admin
    result["reports_count"] = len(user.reports)
    result["reviews_count"] = len(user.reviews)
    result["suggested_places_count"] = len(user.places)
    return jsonify({"user": result})


@bp.get("/places")
@admin_required
def list_all_places():
    query = Place.query
    status = (request.args.get("status") or "").strip().lower()
    if status in {"pending", "approved", "rejected"}:
        query = query.filter(Place.status == status)
    search = (request.args.get("q") or "").strip()
    if search:
        pattern = f"%{search}%"
        query = query.filter(or_(Place.name.ilike(pattern), Place.city.ilike(pattern)))
    query = query.order_by(
        Place.status != "pending",
        Place.created_at.desc(),
    )
    result = paginate(query, default_per_page=20)
    items = []
    for place in result["items"]:
        data = place.to_dict(detail=True)
        data["pending_reports"] = Report.query.filter_by(
            place_id=place.id, status="pending"
        ).count()
        items.append(data)
    return jsonify(
        {
            "places": items,
            "meta": {
                "page": result["page"],
                "per_page": result["per_page"],
                "total": result["total"],
                "pages": result["pages"],
            },
        }
    )


@bp.get("/analytics")
@admin_required
def analytics():
    category_rows = (
        db.session.query(
            Category.name,
            func.count(Place.id),
            func.avg(AccessibilityScore.score),
        )
        .select_from(Category)
        .outerjoin(
            Place,
            and_(Place.category_id == Category.id, Place.status == "approved"),
        )
        .outerjoin(AccessibilityScore, AccessibilityScore.place_id == Place.id)
        .group_by(Category.id)
        .order_by(Category.name)
        .all()
    )
    by_category = [
        {
            "category": name,
            "places": count,
            "average_score": round(float(avg), 1) if avg is not None else None,
        }
        for name, count, avg in category_rows
    ]

    reports_by_status = {key: 0 for key in ("pending", "approved", "rejected")}
    for status, count in (
        db.session.query(Report.status, func.count(Report.id)).group_by(Report.status).all()
    ):
        reports_by_status[status] = count

    reviews_by_rating = {str(star): 0 for star in range(1, 6)}
    for rating, count in (
        db.session.query(Review.rating, func.count(Review.id)).group_by(Review.rating).all()
    ):
        reviews_by_rating[str(rating)] = count

    top_places = (
        Place.query.join(AccessibilityScore)
        .filter(Place.status == "approved", AccessibilityScore.score.isnot(None))
        .order_by(AccessibilityScore.score.desc())
        .limit(5)
        .all()
    )
    recent_reports = (
        Report.query.order_by(Report.created_at.desc()).limit(8).all()
    )

    return jsonify(
        {
            "by_category": by_category,
            "rating_distribution": rating_distribution(),
            "classification_distribution": classification_distribution(),
            "lifts": lift_statistics(),
            "emergency": emergency_statistics(),
            "reports_by_status": reports_by_status,
            "reviews_by_rating": reviews_by_rating,
            "top_places": [place.to_dict() for place in top_places],
            "recent_reports": [report.to_dict() for report in recent_reports],
        }
    )


@bp.get("/ml/summary")
@admin_required
def ml_summary():
    return jsonify(training_summary())


@bp.get("/facility-statuses")
@admin_required
def admin_facility_statuses():
    query = FacilityStatus.query.join(Place, FacilityStatus.place_id == Place.id)
    status = (request.args.get("status") or "").strip().lower()
    if status:
        query = query.filter(FacilityStatus.status == status)
    rows = query.order_by(FacilityStatus.updated_at.desc()).limit(200).all()
    return jsonify(
        {
            "facility_statuses": [
                {
                    **row.to_dict(),
                    "place": {"id": row.place.id, "name": row.place.name},
                }
                for row in rows
            ]
        }
    )
