from flask import Blueprint, current_app, jsonify, request
from flask_jwt_extended import jwt_required

from .extensions import db
from .models import FEEDBACK_CATEGORIES, Feedback, Place, UploadedImage, utcnow
from .utils import (
    ApiError,
    admin_required,
    current_user,
    json_body,
    paginate,
    save_image,
)

bp = Blueprint("feedback", __name__, url_prefix="/api")

FEEDBACK_STATUSES = {"pending", "verified", "rejected"}


def _form_data():
    if request.form:
        return request.form, True
    return json_body(), False


@bp.post("/places/<int:place_id>/feedback")
@jwt_required()
def create_feedback(place_id):
    user = current_user()
    place = db.session.get(Place, place_id)
    if place is None or place.status != "approved":
        raise ApiError("Public place not found.", 404)

    data, is_form = _form_data()
    category = str(data.get("category") or "other").strip().lower()
    if category not in FEEDBACK_CATEGORIES:
        raise ApiError("Choose a valid feedback category.", 400)
    comment = str(data.get("comment") or "").strip()
    if not 5 <= len(comment) <= 1000:
        raise ApiError("Feedback must be between 5 and 1000 characters.", 400)

    photo = request.files.get("photo") if is_form else None
    saved = None
    if photo is not None and getattr(photo, "filename", ""):
        saved = save_image(photo, current_app.config["UPLOAD_FOLDER"])

    feedback = Feedback(
        place=place,
        user=user,
        category=category,
        comment=comment,
        status="pending",
    )
    db.session.add(feedback)
    db.session.flush()

    if saved:
        image = UploadedImage(
            user_id=user.id,
            place_id=place.id,
            purpose="feedback",
            filename=saved["filename"],
            original_name=saved["original_name"],
            content_type=saved["content_type"],
            size=saved["size"],
        )
        db.session.add(image)
        db.session.flush()
        feedback.photo_id = image.id

    db.session.commit()
    return jsonify({"feedback": feedback.to_dict()}), 201


@bp.get("/feedback/mine")
@jwt_required()
def my_feedback():
    user = current_user()
    query = Feedback.query.filter_by(user_id=user.id).order_by(Feedback.created_at.desc())
    result = paginate(query, default_per_page=20)
    return jsonify(
        {
            "feedback": [item.to_dict() for item in result["items"]],
            "meta": {
                "page": result["page"],
                "per_page": result["per_page"],
                "total": result["total"],
                "pages": result["pages"],
            },
        }
    )


@bp.get("/admin/feedback")
@admin_required
def admin_feedback():
    status = (request.args.get("status") or "").strip().lower()
    query = Feedback.query
    if status in FEEDBACK_STATUSES:
        query = query.filter(Feedback.status == status)
    query = query.order_by(Feedback.created_at.desc())
    result = paginate(query, default_per_page=20)
    return jsonify(
        {
            "feedback": [item.to_dict() for item in result["items"]],
            "meta": {
                "page": result["page"],
                "per_page": result["per_page"],
                "total": result["total"],
                "pages": result["pages"],
            },
        }
    )


@bp.patch("/feedback/<int:feedback_id>")
@admin_required
def review_feedback(feedback_id):
    admin = current_user()
    feedback = db.session.get(Feedback, feedback_id)
    if feedback is None:
        raise ApiError("Feedback not found.", 404)
    data = json_body()
    status = str(data.get("status") or "").strip().lower()
    if status not in FEEDBACK_STATUSES:
        raise ApiError("Choose pending, verified or rejected.", 400)
    note = str(data.get("verification_notes") or "").strip()
    if len(note) > 1000:
        raise ApiError("Verification notes must be 1000 characters or fewer.", 400)

    feedback.status = status
    feedback.verification_notes = note or None
    feedback.reviewer_id = admin.id
    feedback.reviewed_at = utcnow() if status != "pending" else None
    db.session.commit()
    return jsonify({"feedback": feedback.to_dict()})
