import json
import math

from flask import Blueprint, current_app, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required
from sqlalchemy import func, or_

from .ai import analyze_image
from .extensions import db
from .ml import compare_places, recommendations_for
from .models import (
    AccessibilityBreakdown,
    AccessibilityScore,
    Category,
    EmergencyFacility,
    Feature,
    FeatureObservation,
    Feedback,
    LiftDetail,
    Place,
    Report,
    Review,
    SosRequest,
    UploadedImage,
    User,
    utcnow,
)
from .scoring import feature_matrix, recompute_place_score
from .utils import (
    ApiError,
    admin_required,
    current_user,
    json_body,
    paginate,
    parse_bool,
    parse_float,
    require_fields,
    save_image,
    slugify,
)

bp = Blueprint("places", __name__, url_prefix="/api")


def optional_viewer():
    identity = get_jwt_identity()
    if identity is None:
        return None
    return db.session.get(User, int(identity))


def get_place_or_404(place_id, viewer=None):
    place = db.session.get(Place, place_id)
    if place is None:
        raise ApiError("Public place not found.", 404)
    if place.status != "approved":
        allowed = viewer is not None and (viewer.is_admin or place.created_by == viewer.id)
        if not allowed:
            raise ApiError("Public place not found.", 404)
    return place


def haversine_km(lat1, lng1, lat2, lng2):
    radius = 6371.0
    dlat = math.radians(lat2 - lat1)
    dlng = math.radians(lng2 - lng1)
    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlng / 2) ** 2
    )
    return round(2 * radius * math.asin(math.sqrt(a)), 2)


def resolve_category(value):
    if not value:
        return None
    value = str(value).strip()
    query = Category.query.filter(Category.slug == value.lower())
    if value.isdigit():
        query = Category.query.filter(Category.id == int(value))
    return query.first()


def _feature_place_ids(codes):
    return (
        db.session.query(FeatureObservation.place_id)
        .join(Feature, FeatureObservation.feature_id == Feature.id)
        .filter(
            Feature.code.in_(codes),
            FeatureObservation.verified.is_(True),
            FeatureObservation.status == "present",
        )
    )


@bp.get("/categories")
def list_categories():
    counts = dict(
        db.session.query(Place.category_id, func.count(Place.id))
        .filter(Place.status == "approved")
        .group_by(Place.category_id)
        .all()
    )
    categories = Category.query.order_by(Category.name).all()
    return jsonify(
        {
            "categories": [
                {**category.to_dict(), "place_count": counts.get(category.id, 0)}
                for category in categories
            ]
        }
    )


@bp.post("/categories")
@admin_required
def create_category():
    data = json_body()
    require_fields(data, ["name"])
    name = str(data["name"]).strip()
    if not 2 <= len(name) <= 80:
        raise ApiError("Category name must be between 2 and 80 characters.", 400)
    slug = slugify(data.get("slug") or name)
    if not slug:
        raise ApiError("Category name must contain letters or numbers.", 400)
    if Category.query.filter(or_(func.lower(Category.name) == name.lower(), Category.slug == slug)).first():
        raise ApiError("This category already exists.", 409)
    category = Category(
        name=name, slug=slug, description=str(data.get("description") or "").strip()[:255] or None
    )
    db.session.add(category)
    db.session.commit()
    return jsonify({"category": category.to_dict()}), 201


@bp.patch("/categories/<int:category_id>")
@admin_required
def update_category(category_id):
    category = db.session.get(Category, category_id)
    if category is None:
        raise ApiError("Category not found.", 404)
    data = json_body()
    if "name" in data:
        name = str(data.get("name") or "").strip()
        if not 2 <= len(name) <= 80:
            raise ApiError("Category name must be between 2 and 80 characters.", 400)
        existing = Category.query.filter(func.lower(Category.name) == name.lower()).first()
        if existing and existing.id != category.id:
            raise ApiError("A category with this name already exists.", 409)
        category.name = name
        category.slug = slugify(name)
    if "description" in data:
        category.description = str(data.get("description") or "").strip()[:255] or None
    db.session.commit()
    return jsonify({"category": category.to_dict()})


@bp.get("/places")
def list_places():
    search = (request.args.get("q") or "").strip()
    category_param = (request.args.get("category") or "").strip()
    rating = (request.args.get("rating") or "").strip()
    sort = (request.args.get("sort") or "score").strip()

    query = (
        Place.query.outerjoin(AccessibilityScore)
        .outerjoin(AccessibilityBreakdown, AccessibilityBreakdown.place_id == Place.id)
        .outerjoin(LiftDetail, LiftDetail.place_id == Place.id)
        .outerjoin(EmergencyFacility, EmergencyFacility.place_id == Place.id)
        .filter(Place.status == "approved")
    )

    if search:
        pattern = f"%{search}%"
        query = query.filter(
            or_(
                Place.name.ilike(pattern),
                Place.address.ilike(pattern),
                Place.city.ilike(pattern),
                Place.description.ilike(pattern),
            )
        )
    if category_param:
        category = resolve_category(category_param)
        query = query.filter(Place.category_id == (category.id if category else -1))
    if rating:
        query = query.filter(AccessibilityScore.rating == rating)

    if parse_bool(request.args.get("lift")):
        query = query.filter(LiftDetail.available.is_(True))
    if parse_bool(request.args.get("wheelchair")):
        query = query.filter(
            or_(
                LiftDetail.wheelchair_accessible.is_(True),
                Place.id.in_(_feature_place_ids({"wheelchair_facilities", "ramp"})),
            )
        )
    if parse_bool(request.args.get("restroom")):
        query = query.filter(
            Place.id.in_(_feature_place_ids({"accessible_restroom"}))
        )
    if parse_bool(request.args.get("emergency_exit")):
        query = query.filter(EmergencyFacility.accessible_exits.is_(True))
    if parse_bool(request.args.get("emergency_assistance")):
        query = query.filter(EmergencyFacility.assistance_staff.is_(True))
    if parse_bool(request.args.get("sos")):
        query = query.filter(
            or_(
                EmergencyFacility.emergency_call_buttons.is_(True),
                EmergencyFacility.assistance_staff.is_(True),
            )
        )
    if parse_bool(request.args.get("braille")):
        query = query.filter(
            or_(
                LiftDetail.braille_buttons.is_(True),
                Place.id.in_(_feature_place_ids({"braille_signage"})),
            )
        )
    if parse_bool(request.args.get("audio")):
        query = query.filter(
            or_(
                LiftDetail.audio_announcements.is_(True),
                EmergencyFacility.audio_fire_alarms.is_(True),
            )
        )
    if parse_bool(request.args.get("step_free")):
        query = query.filter(
            or_(
                LiftDetail.available.is_(True),
                Place.id.in_(_feature_place_ids({"ramp", "accessible_pathway"})),
            )
        )
    if parse_bool(request.args.get("fully_accessible")):
        query = query.filter(
            AccessibilityBreakdown.classification == "Fully Accessible"
        )

    accessibility_param = (request.args.get("classification") or "").strip()
    if accessibility_param:
        query = query.filter(
            AccessibilityBreakdown.classification == accessibility_param
        )

    if sort == "name":
        query = query.order_by(Place.name.asc())
    else:
        query = query.order_by(
            AccessibilityScore.score.is_(None),
            AccessibilityScore.score.desc(),
            Place.name.asc(),
        )

    near_lat = request.args.get("lat")
    near_lng = request.args.get("lng")
    if near_lat and near_lng:
        origin_lat = parse_float(near_lat, "lat", -90, 90)
        origin_lng = parse_float(near_lng, "lng", -180, 180)
        radius = parse_float(request.args.get("radius_km"), "radius_km", 0.1, 200, required=False) or 10
        places = query.all()
        nearby = []
        for place in places:
            distance = haversine_km(origin_lat, origin_lng, place.latitude, place.longitude)
            if distance <= radius:
                item = place.to_dict()
                item["distance_km"] = distance
                nearby.append(item)
        nearby.sort(key=lambda item: item["distance_km"])
        try:
            page = max(1, int(request.args.get("page", 1)))
            per_page = min(60, max(1, int(request.args.get("per_page", 12))))
        except ValueError:
            page, per_page = 1, 12
        total = len(nearby)
        start = (page - 1) * per_page
        items = nearby[start : start + per_page]
        return jsonify(
            {
                "places": items,
                "meta": {
                    "page": page,
                    "per_page": per_page,
                    "total": total,
                    "pages": math.ceil(total / per_page) if total else 0,
                    "nearby": True,
                },
            }
        )

    result = paginate(query)
    return jsonify(
        {
            "places": [place.to_dict() for place in result["items"]],
            "meta": {
                "page": result["page"],
                "per_page": result["per_page"],
                "total": result["total"],
                "pages": result["pages"],
            },
        }
    )


@bp.get("/places/<int:place_id>")
@jwt_required(optional=True)
def get_place(place_id):
    viewer = optional_viewer()
    place = get_place_or_404(place_id, viewer)
    data = place.to_dict(detail=True)
    data["features"] = feature_matrix(place)
    data["verified_reports"] = Report.query.filter_by(
        place_id=place.id, status="approved"
    ).count()
    data["pending_reports"] = (
        Report.query.filter_by(place_id=place.id, status="pending").count()
        if viewer is not None and viewer.is_admin
        else None
    )
    data["breakdown"] = place.breakdown.to_dict() if place.breakdown else None
    data["lift"] = place.lift.to_dict() if place.lift else None
    data["emergency"] = place.emergency.to_dict() if place.emergency else None
    data["facility_statuses"] = [
        status.to_dict() for status in place.facility_statuses
    ]
    data["accessible_routes"] = [route.to_dict() for route in place.routes]
    data["emergency_contacts"] = [
        contact.to_dict() for contact in place.emergency_contacts
    ]
    data["verified_feedback"] = Feedback.query.filter_by(
        place_id=place.id, status="verified"
    ).count()
    if viewer is not None:
        data["my_sos_requests"] = [
            item.to_dict()
            for item in SosRequest.query.filter_by(
                place_id=place.id, user_id=viewer.id
            )
            .order_by(SosRequest.created_at.desc())
            .limit(5)
            .all()
        ]
    data["recommendations"] = recommendations_for(place)["recommendations"][:6]
    return jsonify({"place": data})


@bp.post("/places")
@jwt_required()
def create_place():
    user = current_user()
    data = json_body()
    require_fields(data, ["name", "address", "city", "category_id", "latitude", "longitude"])

    name = str(data["name"]).strip()
    address = str(data["address"]).strip()
    city = str(data["city"]).strip()
    description = str(data.get("description") or "").strip()

    if not 3 <= len(name) <= 160:
        raise ApiError("Place name must be between 3 and 160 characters.", 400)
    if not 5 <= len(address) <= 255:
        raise ApiError("Address must be between 5 and 255 characters.", 400)
    if not 2 <= len(city) <= 120:
        raise ApiError("City must be between 2 and 120 characters.", 400)
    if len(description) > 2000:
        raise ApiError("Description must be 2000 characters or fewer.", 400)

    category = resolve_category(data["category_id"])
    if category is None:
        raise ApiError("Select a valid category.", 400)

    latitude = parse_float(data["latitude"], "latitude", -90, 90)
    longitude = parse_float(data["longitude"], "longitude", -180, 180)

    approved = user.is_admin
    place = Place(
        name=name,
        category=category,
        address=address,
        city=city,
        description=description or None,
        latitude=latitude,
        longitude=longitude,
        status="approved" if approved else "pending",
        source="admin" if approved else "user",
        created_by=user.id,
        approved_at=utcnow() if approved else None,
    )
    db.session.add(place)
    db.session.flush()
    recompute_place_score(place)
    db.session.commit()

    result = place.to_dict(detail=True)
    result["features"] = feature_matrix(place)
    return jsonify({"place": result}), 201


@bp.patch("/places/<int:place_id>")
@admin_required
def update_place(place_id):
    place = db.session.get(Place, place_id)
    if place is None:
        raise ApiError("Public place not found.", 404)
    data = json_body()

    if "name" in data:
        name = str(data.get("name") or "").strip()
        if not 3 <= len(name) <= 160:
            raise ApiError("Place name must be between 3 and 160 characters.", 400)
        place.name = name
    if "address" in data:
        address = str(data.get("address") or "").strip()
        if not 5 <= len(address) <= 255:
            raise ApiError("Address must be between 5 and 255 characters.", 400)
        place.address = address
    if "city" in data:
        city = str(data.get("city") or "").strip()
        if not 2 <= len(city) <= 120:
            raise ApiError("City must be between 2 and 120 characters.", 400)
        place.city = city
    if "description" in data:
        description = str(data.get("description") or "").strip()
        if len(description) > 2000:
            raise ApiError("Description must be 2000 characters or fewer.", 400)
        place.description = description or None
    if "category_id" in data:
        category = resolve_category(data.get("category_id"))
        if category is None:
            raise ApiError("Select a valid category.", 400)
        place.category = category
    if "latitude" in data:
        place.latitude = parse_float(data.get("latitude"), "latitude", -90, 90)
    if "longitude" in data:
        place.longitude = parse_float(data.get("longitude"), "longitude", -180, 180)
    if "status" in data:
        status = str(data.get("status") or "").strip().lower()
        if status not in {"pending", "approved", "rejected"}:
            raise ApiError("Status must be pending, approved or rejected.", 400)
        if status == "rejected":
            reason = str(data.get("rejection_reason") or "").strip()
            if not reason:
                raise ApiError("Add a rejection reason so the contributor understands why.", 400)
            place.rejection_reason = reason[:255]
        if status == "approved":
            place.approved_at = place.approved_at or utcnow()
            place.rejection_reason = None
        if status == "pending":
            place.approved_at = None
        place.status = status

    recompute_place_score(place)
    db.session.commit()
    result = place.to_dict(detail=True)
    result["features"] = feature_matrix(place)
    return jsonify({"place": result})


@bp.get("/places/<int:place_id>/reviews")
def list_reviews(place_id):
    place = get_place_or_404(place_id)
    reviews = (
        Review.query.filter_by(place_id=place.id)
        .order_by(Review.created_at.desc())
        .all()
    )
    average = (
        round(sum(review.rating for review in reviews) / len(reviews), 2)
        if reviews
        else None
    )
    return jsonify(
        {
            "reviews": [review.to_dict() for review in reviews],
            "average_experience_rating": average,
            "count": len(reviews),
        }
    )


@bp.post("/places/<int:place_id>/reviews")
@jwt_required()
def create_review(place_id):
    user = current_user()
    place = get_place_or_404(place_id, user)
    data = json_body()
    require_fields(data, ["rating", "comment"])
    try:
        rating = int(data["rating"])
    except (TypeError, ValueError):
        raise ApiError("Rating must be a number from 1 to 5.", 400) from None
    if not 1 <= rating <= 5:
        raise ApiError("Rating must be between 1 and 5.", 400)
    comment = str(data["comment"]).strip()
    if not 3 <= len(comment) <= 1000:
        raise ApiError("Comment must be between 3 and 1000 characters.", 400)
    if Review.query.filter_by(place_id=place.id, user_id=user.id).first():
        raise ApiError("You have already reviewed this place.", 409)

    review = Review(place=place, user=user, rating=rating, comment=comment)
    db.session.add(review)
    db.session.commit()
    return jsonify({"review": review.to_dict()}), 201


@bp.delete("/reviews/<int:review_id>")
@jwt_required()
def delete_review(review_id):
    user = current_user()
    review = db.session.get(Review, review_id)
    if review is None:
        raise ApiError("Review not found.", 404)
    if review.user_id != user.id and not user.is_admin:
        raise ApiError("You can only delete your own reviews.", 403)
    db.session.delete(review)
    db.session.commit()
    return "", 204


@bp.post("/places/<int:place_id>/reports")
@jwt_required()
def create_report(place_id):
    user = current_user()
    place = get_place_or_404(place_id, user)
    if place.status != "approved":
        raise ApiError("You can only report facilities on approved places.", 400)

    feature_id = request.form.get("feature_id")
    observed_status = (request.form.get("observed_status") or "").strip().lower()
    comment = (request.form.get("comment") or "").strip()
    photo = request.files.get("photo")
    analyze = parse_bool(request.form.get("analyze_ai"))

    feature = None
    if feature_id:
        try:
            feature = db.session.get(Feature, int(feature_id))
        except (TypeError, ValueError):
            raise ApiError("Select a valid accessibility feature.", 400) from None
        if feature is None:
            raise ApiError("Select a valid accessibility feature.", 400)
        if observed_status not in {"present", "absent"}:
            raise ApiError("Choose whether the facility is present or absent.", 400)
    else:
        observed_status = None

    if not feature and not comment:
        raise ApiError("Select a facility or describe the accessibility issue.", 400)
    if comment and not 5 <= len(comment) <= 1000:
        raise ApiError("Comment must be between 5 and 1000 characters.", 400)
    if analyze and not photo:
        raise ApiError("Upload a photo to run AI analysis.", 400)

    saved = None
    analysis = None
    if photo is not None and getattr(photo, "filename", ""):
        saved = save_image(photo, current_app.config["UPLOAD_FOLDER"])
        if analyze:
            try:
                analysis = analyze_image(
                    saved["path"], current_app.config.get("AI_MODEL_PATH")
                )
            except Exception:
                current_app.logger.exception("AI analysis failed")
                analysis = {
                    "method": "unavailable",
                    "model_available": False,
                    "requires_human_verification": True,
                    "disclaimer": "AI analysis could not be completed. A human must review the photo.",
                    "predictions": [],
                    "notes": ["The image was saved, but analysis failed. Please review manually."],
                }

    report = Report(
        place=place,
        user=user,
        feature=feature,
        observed_status=observed_status,
        comment=comment or f"Photo evidence for {feature.label if feature else 'accessibility issue'}.",
        status="pending",
    )
    db.session.add(report)
    db.session.flush()

    if saved:
        db.session.add(
            UploadedImage(
                user_id=user.id,
                place_id=place.id,
                report_id=report.id,
                purpose="report",
                filename=saved["filename"],
                original_name=saved["original_name"],
                content_type=saved["content_type"],
                size=saved["size"],
                ai_analysis=json.dumps(analysis) if analysis else None,
            )
        )
    db.session.commit()
    return jsonify({"report": report.to_dict(), "ai_analysis": analysis}), 201


@bp.get("/places/<int:place_id>/images")
@jwt_required(optional=True)
def list_place_images(place_id):
    viewer = optional_viewer()
    place = get_place_or_404(place_id, viewer)
    images = (
        UploadedImage.query.filter_by(place_id=place.id)
        .order_by(UploadedImage.created_at.desc())
        .all()
    )
    visible = []
    for image in images:
        if viewer and (viewer.is_admin or image.user_id == viewer.id):
            visible.append(image.to_dict())
        elif image.report is not None and image.report.status == "approved":
            visible.append(image.to_dict())
    return jsonify({"images": visible})


@bp.get("/map/places")
def map_places():
    category_param = (request.args.get("category") or "").strip()
    query = Place.query.filter(Place.status == "approved")
    if category_param:
        category = resolve_category(category_param)
        query = query.filter(Place.category_id == (category.id if category else -1))
    places = query.order_by(Place.name).all()
    return jsonify(
        {
            "places": [
                {
                    "id": place.id,
                    "name": place.name,
                    "category": place.category.name if place.category else None,
                    "latitude": place.latitude,
                    "longitude": place.longitude,
                    "score": place.score.to_dict() if place.score else None,
                }
                for place in places
            ]
        }
    )


@bp.get("/places/compare")
def compare_places_endpoint():
    raw = (request.args.get("ids") or "").strip()
    ids = []
    for chunk in raw.split(","):
        chunk = chunk.strip()
        if chunk.isdigit():
            ids.append(int(chunk))
    if not 2 <= len(ids) <= 5:
        raise ApiError("Provide between 2 and 5 place ids to compare.", 400)
    return jsonify({"places": compare_places(ids)})


@bp.get("/places/<int:place_id>/recommendations")
def place_recommendations(place_id):
    place = get_place_or_404(place_id)
    return jsonify(recommendations_for(place))


@bp.get("/stats")
def public_stats():
    approved = Place.query.filter_by(status="approved").count()
    rating_counts = {"Highly Accessible": 0, "Partially Accessible": 0, "Not Accessible": 0, "Unverified": 0}
    rows = (
        db.session.query(AccessibilityScore.rating, func.count(AccessibilityScore.id))
        .join(Place, AccessibilityScore.place_id == Place.id)
        .filter(Place.status == "approved")
        .group_by(AccessibilityScore.rating)
        .all()
    )
    for rating, count in rows:
        rating_counts[rating] = count

    classification_counts = {
        "Fully Accessible": 0,
        "Partially Accessible": 0,
        "Not Accessible": 0,
        "Unverified": 0,
    }
    for classification, count in (
        db.session.query(
            AccessibilityBreakdown.classification, func.count(AccessibilityBreakdown.id)
        )
        .join(Place, AccessibilityBreakdown.place_id == Place.id)
        .filter(Place.status == "approved")
        .group_by(AccessibilityBreakdown.classification)
        .all()
    ):
        if classification in classification_counts:
            classification_counts[classification] = count

    by_category = (
        db.session.query(Category.name, func.count(Place.id))
        .join(Place, Place.category_id == Category.id)
        .filter(Place.status == "approved")
        .group_by(Category.name)
        .order_by(Category.name)
        .all()
    )

    working_lifts = (
        LiftDetail.query.join(Place, LiftDetail.place_id == Place.id)
        .filter(
            Place.status == "approved",
            LiftDetail.available.is_(True),
            LiftDetail.status == "working",
        )
        .count()
    )
    non_working_lifts = (
        LiftDetail.query.join(Place, LiftDetail.place_id == Place.id)
        .filter(
            Place.status == "approved",
            LiftDetail.available.is_(True),
            LiftDetail.status.in_({"under_maintenance", "out_of_service"}),
        )
        .count()
    )
    emergency_ready = (
        EmergencyFacility.query.join(Place, EmergencyFacility.place_id == Place.id)
        .filter(
            Place.status == "approved",
            EmergencyFacility.accessible_exits.is_(True),
            EmergencyFacility.evacuation_routes_wheelchair.is_(True),
        )
        .count()
    )

    return jsonify(
        {
            "approved_places": approved,
            "users": User.query.count(),
            "verified_reports": Report.query.filter_by(status="approved").count(),
            "pending_reports": Report.query.filter_by(status="pending").count(),
            "reviews": Review.query.count(),
            "categories": Category.query.count(),
            "rating_counts": rating_counts,
            "classification_counts": classification_counts,
            "working_lifts": working_lifts,
            "non_working_lifts": non_working_lifts,
            "emergency_ready_places": emergency_ready,
            "pending_sos": SosRequest.query.filter_by(status="pending").count(),
            "pending_feedback": Feedback.query.filter_by(status="pending").count(),
            "places_by_category": [
                {"category": name, "count": count} for name, count in by_category
            ],
        }
    )
