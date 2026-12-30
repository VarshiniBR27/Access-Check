import json
from datetime import UTC, datetime

from werkzeug.security import check_password_hash, generate_password_hash

from .extensions import db


def utcnow():
    return datetime.now(UTC)


def iso(value):
    return value.isoformat() if value else None


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), nullable=False)
    email = db.Column(db.String(255), nullable=False, unique=True, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="user")
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    bio = db.Column(db.String(300))
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    admin_profile = db.relationship(
        "Admin", back_populates="user", uselist=False, cascade="all, delete-orphan"
    )
    reviews = db.relationship(
        "Review", back_populates="user", cascade="all, delete-orphan"
    )
    reports = db.relationship(
        "Report", back_populates="user", cascade="all, delete-orphan"
    )
    images = db.relationship("UploadedImage", back_populates="user")
    places = db.relationship("Place", back_populates="creator")
    sos_requests = db.relationship(
        "SosRequest",
        back_populates="user",
        foreign_keys="SosRequest.user_id",
        cascade="all, delete-orphan",
    )
    handled_sos_requests = db.relationship(
        "SosRequest",
        back_populates="handler",
        foreign_keys="SosRequest.handled_by",
    )
    feedback_entries = db.relationship(
        "Feedback",
        back_populates="user",
        foreign_keys="Feedback.user_id",
        cascade="all, delete-orphan",
    )

    def set_password(self, password):
        self.password_hash = generate_password_hash(password, method="scrypt")

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    @property
    def is_admin(self):
        return self.role == "admin"

    def to_dict(self, private=False):
        data = {
            "id": self.id,
            "name": self.name,
            "role": self.role,
            "is_active": self.is_active,
            "bio": self.bio,
            "created_at": iso(self.created_at),
        }
        if private:
            data["email"] = self.email
        return data


class Admin(db.Model):
    __tablename__ = "admins"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id"), nullable=False, unique=True
    )
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    user = db.relationship("User", back_populates="admin_profile")

    def to_dict(self):
        return {"id": self.id, "user": self.user.to_dict(private=True)}


class Category(db.Model):
    __tablename__ = "categories"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), nullable=False, unique=True)
    slug = db.Column(db.String(80), nullable=False, unique=True, index=True)
    description = db.Column(db.String(255))
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    places = db.relationship("Place", back_populates="category")

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "slug": self.slug,
            "description": self.description,
        }


class Feature(db.Model):
    __tablename__ = "accessibility_features"

    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(60), nullable=False, unique=True, index=True)
    label = db.Column(db.String(120), nullable=False)
    description = db.Column(db.String(255))
    weight = db.Column(db.Integer, nullable=False, default=10)
    sort_order = db.Column(db.Integer, nullable=False, default=0)

    observations = db.relationship(
        "FeatureObservation", back_populates="feature", cascade="all, delete-orphan"
    )

    def to_dict(self):
        return {
            "id": self.id,
            "code": self.code,
            "label": self.label,
            "description": self.description,
            "weight": self.weight,
            "sort_order": self.sort_order,
        }


class Place(db.Model):
    __tablename__ = "public_places"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(160), nullable=False, index=True)
    category_id = db.Column(
        db.Integer, db.ForeignKey("categories.id"), nullable=False, index=True
    )
    address = db.Column(db.String(255), nullable=False)
    city = db.Column(db.String(120), nullable=False, index=True)
    description = db.Column(db.Text)
    latitude = db.Column(db.Float, nullable=False)
    longitude = db.Column(db.Float, nullable=False)
    status = db.Column(db.String(20), nullable=False, default="pending", index=True)
    source = db.Column(db.String(20), nullable=False, default="user")
    rejection_reason = db.Column(db.String(255))
    created_by = db.Column(db.Integer, db.ForeignKey("users.id"))
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )
    approved_at = db.Column(db.DateTime(timezone=True))

    category = db.relationship("Category", back_populates="places")
    creator = db.relationship("User", back_populates="places")
    observations = db.relationship(
        "FeatureObservation", back_populates="place", cascade="all, delete-orphan"
    )
    reports = db.relationship(
        "Report", back_populates="place", cascade="all, delete-orphan"
    )
    reviews = db.relationship(
        "Review", back_populates="place", cascade="all, delete-orphan"
    )
    images = db.relationship("UploadedImage", back_populates="place")
    score = db.relationship(
        "AccessibilityScore",
        back_populates="place",
        uselist=False,
        cascade="all, delete-orphan",
    )
    breakdown = db.relationship(
        "AccessibilityBreakdown",
        back_populates="place",
        uselist=False,
        cascade="all, delete-orphan",
    )
    lift = db.relationship(
        "LiftDetail",
        back_populates="place",
        uselist=False,
        cascade="all, delete-orphan",
    )
    emergency = db.relationship(
        "EmergencyFacility",
        back_populates="place",
        uselist=False,
        cascade="all, delete-orphan",
    )
    emergency_contacts = db.relationship(
        "EmergencyContact",
        back_populates="place",
        cascade="all, delete-orphan",
        order_by="EmergencyContact.sort_order",
    )
    routes = db.relationship(
        "AccessibleRoute",
        back_populates="place",
        cascade="all, delete-orphan",
        order_by="AccessibleRoute.id",
    )
    facility_statuses = db.relationship(
        "FacilityStatus",
        back_populates="place",
        cascade="all, delete-orphan",
        order_by="FacilityStatus.id",
    )
    status_history = db.relationship(
        "FacilityStatusHistory",
        back_populates="place",
        cascade="all, delete-orphan",
        order_by="FacilityStatusHistory.created_at.desc()",
    )
    sos_requests = db.relationship(
        "SosRequest",
        back_populates="place",
        cascade="all, delete-orphan",
        order_by="SosRequest.created_at.desc()",
    )
    feedback_entries = db.relationship(
        "Feedback",
        back_populates="place",
        cascade="all, delete-orphan",
        order_by="Feedback.created_at.desc()",
    )

    def to_dict(self, detail=False):
        score_row = self.score
        data = {
            "id": self.id,
            "name": self.name,
            "category": self.category.to_dict() if self.category else None,
            "address": self.address,
            "city": self.city,
            "description": self.description,
            "latitude": self.latitude,
            "longitude": self.longitude,
            "status": self.status,
            "source": self.source,
            "rejection_reason": self.rejection_reason,
            "created_at": iso(self.created_at),
            "review_count": len(self.reviews),
            "score": score_row.to_dict() if score_row else None,
        }
        if detail:
            data["creator"] = self.creator.to_dict() if self.creator else None
            data["approved_at"] = iso(self.approved_at)
            data["updated_at"] = iso(self.updated_at)
        return data


class FeatureObservation(db.Model):
    __tablename__ = "place_feature_observations"
    __table_args__ = (
        db.UniqueConstraint("place_id", "feature_id", name="uq_place_feature"),
    )

    id = db.Column(db.Integer, primary_key=True)
    place_id = db.Column(
        db.Integer, db.ForeignKey("public_places.id"), nullable=False, index=True
    )
    feature_id = db.Column(
        db.Integer, db.ForeignKey("accessibility_features.id"), nullable=False
    )
    status = db.Column(db.String(20), nullable=False)
    verified = db.Column(db.Boolean, nullable=False, default=False)
    last_report_id = db.Column(db.Integer, db.ForeignKey("user_reports.id"))
    updated_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    place = db.relationship("Place", back_populates="observations")
    feature = db.relationship("Feature", back_populates="observations")

    def to_dict(self):
        return {
            "feature": self.feature.to_dict() if self.feature else None,
            "status": self.status,
            "verified": self.verified,
            "last_report_id": self.last_report_id,
            "updated_at": iso(self.updated_at),
        }


class AccessibilityScore(db.Model):
    __tablename__ = "accessibility_scores"

    id = db.Column(db.Integer, primary_key=True)
    place_id = db.Column(
        db.Integer,
        db.ForeignKey("public_places.id"),
        nullable=False,
        unique=True,
        index=True,
    )
    score = db.Column(db.Float)
    rating = db.Column(db.String(40), nullable=False, default="Unverified")
    present_weight = db.Column(db.Integer, nullable=False, default=0)
    evaluated_weight = db.Column(db.Integer, nullable=False, default=0)
    total_weight = db.Column(db.Integer, nullable=False, default=0)
    verified_feature_count = db.Column(db.Integer, nullable=False, default=0)
    feature_count = db.Column(db.Integer, nullable=False, default=0)
    computed_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    place = db.relationship("Place", back_populates="score")

    def to_dict(self):
        return {
            "score": round(self.score, 1) if self.score is not None else None,
            "rating": self.rating,
            "present_weight": self.present_weight,
            "evaluated_weight": self.evaluated_weight,
            "total_weight": self.total_weight,
            "verified_feature_count": self.verified_feature_count,
            "feature_count": self.feature_count,
            "computed_at": iso(self.computed_at),
        }


class Review(db.Model):
    __tablename__ = "reviews"
    __table_args__ = (
        db.UniqueConstraint("place_id", "user_id", name="uq_review_place_user"),
    )

    id = db.Column(db.Integer, primary_key=True)
    place_id = db.Column(
        db.Integer, db.ForeignKey("public_places.id"), nullable=False, index=True
    )
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    rating = db.Column(db.Integer, nullable=False)
    comment = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    place = db.relationship("Place", back_populates="reviews")
    user = db.relationship("User", back_populates="reviews")

    def to_dict(self):
        return {
            "id": self.id,
            "place_id": self.place_id,
            "rating": self.rating,
            "comment": self.comment,
            "created_at": iso(self.created_at),
            "user": {"id": self.user.id, "name": self.user.name},
        }


class Report(db.Model):
    __tablename__ = "user_reports"

    id = db.Column(db.Integer, primary_key=True)
    place_id = db.Column(
        db.Integer, db.ForeignKey("public_places.id"), nullable=False, index=True
    )
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id"), nullable=False, index=True
    )
    feature_id = db.Column(db.Integer, db.ForeignKey("accessibility_features.id"))
    observed_status = db.Column(db.String(20))
    comment = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(20), nullable=False, default="pending", index=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    reviewed_at = db.Column(db.DateTime(timezone=True))

    place = db.relationship("Place", back_populates="reports")
    user = db.relationship("User", back_populates="reports")
    feature = db.relationship("Feature")
    images = db.relationship("UploadedImage", back_populates="report")
    verification = db.relationship(
        "ReportVerification",
        back_populates="report",
        uselist=False,
        cascade="all, delete-orphan",
    )

    def to_dict(self, include_ai=False):
        data = {
            "id": self.id,
            "place": {"id": self.place.id, "name": self.place.name}
            if self.place
            else None,
            "feature": self.feature.to_dict() if self.feature else None,
            "observed_status": self.observed_status,
            "comment": self.comment,
            "status": self.status,
            "created_at": iso(self.created_at),
            "reviewed_at": iso(self.reviewed_at),
            "user": {"id": self.user.id, "name": self.user.name} if self.user else None,
            "verification": self.verification.to_dict() if self.verification else None,
            "images": [image.to_dict() for image in self.images],
        }
        if include_ai:
            data["ai_analyses"] = [
                image.to_dict()["ai_analysis"]
                for image in self.images
                if image.ai_analysis
            ]
        return data


class UploadedImage(db.Model):
    __tablename__ = "uploaded_images"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    place_id = db.Column(db.Integer, db.ForeignKey("public_places.id"))
    report_id = db.Column(db.Integer, db.ForeignKey("user_reports.id"))
    purpose = db.Column(db.String(20), nullable=False, default="report")
    filename = db.Column(db.String(255), nullable=False)
    original_name = db.Column(db.String(255))
    content_type = db.Column(db.String(80))
    size = db.Column(db.Integer)
    ai_analysis = db.Column(db.Text)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    user = db.relationship("User", back_populates="images")
    place = db.relationship("Place", back_populates="images")
    report = db.relationship("Report", back_populates="images")

    def analysis(self):
        if not self.ai_analysis:
            return None
        try:
            return json.loads(self.ai_analysis)
        except (TypeError, ValueError):
            return None

    def to_dict(self):
        return {
            "id": self.id,
            "url": f"/uploads/{self.filename}",
            "purpose": self.purpose,
            "original_name": self.original_name,
            "created_at": iso(self.created_at),
            "report_id": self.report_id,
            "place_id": self.place_id,
            "ai_analysis": self.analysis(),
        }


class ReportVerification(db.Model):
    __tablename__ = "report_verifications"

    id = db.Column(db.Integer, primary_key=True)
    report_id = db.Column(
        db.Integer,
        db.ForeignKey("user_reports.id"),
        nullable=False,
        unique=True,
        index=True,
    )
    admin_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    decision = db.Column(db.String(20), nullable=False)
    notes = db.Column(db.String(500))
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    report = db.relationship("Report", back_populates="verification")
    admin = db.relationship("User", foreign_keys=[admin_id])

    def to_dict(self):
        return {
            "decision": self.decision,
            "notes": self.notes,
            "created_at": iso(self.created_at),
            "admin": {"id": self.admin.id, "name": self.admin.name}
            if self.admin
            else None,
        }

LIFT_STATUSES = {"working", "under_maintenance", "out_of_service", "unknown"}
LIFT_WARNING = {
    "under_maintenance": "This lift is under maintenance. Step-free access may be unavailable.",
    "out_of_service": "This lift is out of service. Ask staff about an alternative accessible route.",
}


class LiftDetail(db.Model):
    __tablename__ = "lift_details"

    id = db.Column(db.Integer, primary_key=True)
    place_id = db.Column(
        db.Integer,
        db.ForeignKey("public_places.id"),
        nullable=False,
        unique=True,
        index=True,
    )
    available = db.Column(db.Boolean, nullable=False, default=False)
    lift_count = db.Column(db.Integer, nullable=False, default=0)
    wheelchair_accessible = db.Column(db.Boolean, nullable=False, default=False)
    dimensions = db.Column(db.String(80))
    capacity_kg = db.Column(db.Integer)
    braille_buttons = db.Column(db.Boolean, nullable=False, default=False)
    audio_announcements = db.Column(db.Boolean, nullable=False, default=False)
    emergency_alarm = db.Column(db.Boolean, nullable=False, default=False)
    visual_indicators = db.Column(db.Boolean, nullable=False, default=False)
    status = db.Column(db.String(30), nullable=False, default="unknown")
    location = db.Column(db.String(255))
    alternative_route = db.Column(db.Text)
    notes = db.Column(db.Text)
    updated_by = db.Column(db.Integer, db.ForeignKey("users.id"))
    updated_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    place = db.relationship("Place", back_populates="lift")

    def warning(self):
        if not self.available:
            return "No lift is recorded for this place. Check the alternative accessible route."
        return LIFT_WARNING.get(self.status)

    def to_dict(self):
        return {
            "available": self.available,
            "lift_count": self.lift_count,
            "wheelchair_accessible": self.wheelchair_accessible,
            "dimensions": self.dimensions,
            "capacity_kg": self.capacity_kg,
            "braille_buttons": self.braille_buttons,
            "audio_announcements": self.audio_announcements,
            "emergency_alarm": self.emergency_alarm,
            "visual_indicators": self.visual_indicators,
            "status": self.status,
            "location": self.location,
            "alternative_route": self.alternative_route,
            "notes": self.notes,
            "warning": self.warning(),
            "updated_at": iso(self.updated_at),
        }


class EmergencyFacility(db.Model):
    __tablename__ = "emergency_facilities"

    id = db.Column(db.Integer, primary_key=True)
    place_id = db.Column(
        db.Integer,
        db.ForeignKey("public_places.id"),
        nullable=False,
        unique=True,
        index=True,
    )
    accessible_exits = db.Column(db.Boolean, nullable=False, default=False)
    evacuation_routes_wheelchair = db.Column(db.Boolean, nullable=False, default=False)
    emergency_ramps = db.Column(db.Boolean, nullable=False, default=False)
    stair_evacuation_support = db.Column(db.Boolean, nullable=False, default=False)
    visual_fire_alarms = db.Column(db.Boolean, nullable=False, default=False)
    audio_fire_alarms = db.Column(db.Boolean, nullable=False, default=False)
    emergency_call_buttons = db.Column(db.Boolean, nullable=False, default=False)
    first_aid = db.Column(db.Boolean, nullable=False, default=False)
    nearby_medical = db.Column(db.Boolean, nullable=False, default=False)
    assembly_point = db.Column(db.String(255))
    assistance_staff = db.Column(db.Boolean, nullable=False, default=False)
    evac_assistance_elderly = db.Column(db.Boolean, nullable=False, default=False)
    notes = db.Column(db.Text)
    updated_by = db.Column(db.Integer, db.ForeignKey("users.id"))
    updated_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    place = db.relationship("Place", back_populates="emergency")

    FLAGS = (
        "accessible_exits",
        "evacuation_routes_wheelchair",
        "emergency_ramps",
        "stair_evacuation_support",
        "visual_fire_alarms",
        "audio_fire_alarms",
        "emergency_call_buttons",
        "first_aid",
        "nearby_medical",
        "assistance_staff",
        "evac_assistance_elderly",
    )

    def to_dict(self):
        data = {flag: getattr(self, flag) for flag in self.FLAGS}
        data.update(
            {
                "assembly_point": self.assembly_point,
                "notes": self.notes,
                "updated_at": iso(self.updated_at),
                "critical_warnings": self.critical_warnings(),
            }
        )
        return data

    def critical_warnings(self):
        warnings = []
        if not self.accessible_exits:
            warnings.append("No wheelchair-accessible emergency exit recorded.")
        if not self.evacuation_routes_wheelchair:
            warnings.append("No wheelchair-friendly evacuation route recorded.")
        if not self.visual_fire_alarms:
            warnings.append("No visual fire alarm for Deaf or hard-of-hearing visitors recorded.")
        if not self.audio_fire_alarms:
            warnings.append("No audio fire alarm for blind or low-vision visitors recorded.")
        return warnings


class EmergencyContact(db.Model):
    __tablename__ = "emergency_contacts"

    id = db.Column(db.Integer, primary_key=True)
    place_id = db.Column(
        db.Integer, db.ForeignKey("public_places.id"), nullable=False, index=True
    )
    name = db.Column(db.String(120), nullable=False)
    role = db.Column(db.String(120))
    phone = db.Column(db.String(40), nullable=False)
    is_primary = db.Column(db.Boolean, nullable=False, default=False)
    sort_order = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    place = db.relationship("Place", back_populates="emergency_contacts")

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "role": self.role,
            "phone": self.phone,
            "is_primary": self.is_primary,
        }


class AccessibleRoute(db.Model):
    __tablename__ = "accessible_routes"

    id = db.Column(db.Integer, primary_key=True)
    place_id = db.Column(
        db.Integer, db.ForeignKey("public_places.id"), nullable=False, index=True
    )
    name = db.Column(db.String(160), nullable=False)
    from_location = db.Column(db.String(160), nullable=False)
    to_location = db.Column(db.String(160), nullable=False)
    step_free = db.Column(db.Boolean, nullable=False, default=True)
    blocked = db.Column(db.Boolean, nullable=False, default=False)
    notes = db.Column(db.Text)
    updated_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    place = db.relationship("Place", back_populates="routes")

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "from_location": self.from_location,
            "to_location": self.to_location,
            "step_free": self.step_free,
            "blocked": self.blocked,
            "notes": self.notes,
            "updated_at": iso(self.updated_at),
        }


class FacilityStatus(db.Model):
    __tablename__ = "facility_statuses"
    __table_args__ = (
        db.UniqueConstraint("place_id", "facility_type", name="uq_place_facility_status"),
    )

    id = db.Column(db.Integer, primary_key=True)
    place_id = db.Column(
        db.Integer, db.ForeignKey("public_places.id"), nullable=False, index=True
    )
    facility_type = db.Column(db.String(40), nullable=False)
    label = db.Column(db.String(120))
    status = db.Column(db.String(30), nullable=False, default="unknown")
    notes = db.Column(db.Text)
    updated_by = db.Column(db.Integer, db.ForeignKey("users.id"))
    updated_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    place = db.relationship("Place", back_populates="facility_statuses")

    def to_dict(self):
        return {
            "id": self.id,
            "facility_type": self.facility_type,
            "label": self.label,
            "status": self.status,
            "notes": self.notes,
            "updated_at": iso(self.updated_at),
            "temporary": self.status in {"blocked", "under_maintenance", "out_of_service"},
        }


class FacilityStatusHistory(db.Model):
    __tablename__ = "facility_status_history"

    id = db.Column(db.Integer, primary_key=True)
    place_id = db.Column(
        db.Integer, db.ForeignKey("public_places.id"), nullable=False, index=True
    )
    facility_type = db.Column(db.String(40), nullable=False)
    status = db.Column(db.String(30), nullable=False)
    notes = db.Column(db.Text)
    changed_by = db.Column(db.Integer, db.ForeignKey("users.id"))
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    place = db.relationship("Place", back_populates="status_history")
    changer = db.relationship("User", foreign_keys=[changed_by])

    def to_dict(self):
        return {
            "id": self.id,
            "facility_type": self.facility_type,
            "status": self.status,
            "notes": self.notes,
            "created_at": iso(self.created_at),
            "changed_by": self.changer.name if self.changer else None,
        }


SOS_STATUSES = {
    "pending",
    "accepted",
    "assistance_provided",
    "resolved",
    "cancelled",
}
SOS_TYPES = {"medical", "mobility", "fire", "evacuation", "other"}


class SosRequest(db.Model):
    __tablename__ = "sos_requests"

    id = db.Column(db.Integer, primary_key=True)
    place_id = db.Column(
        db.Integer, db.ForeignKey("public_places.id"), nullable=False, index=True
    )
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id"), nullable=False, index=True
    )
    emergency_type = db.Column(db.String(40), nullable=False, default="other")
    message = db.Column(db.Text)
    contact_number = db.Column(db.String(40))
    location_note = db.Column(db.String(255))
    status = db.Column(db.String(20), nullable=False, default="pending", index=True)
    handled_by = db.Column(db.Integer, db.ForeignKey("users.id"))
    handled_at = db.Column(db.DateTime(timezone=True))
    resolved_at = db.Column(db.DateTime(timezone=True))
    response_note = db.Column(db.Text)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    place = db.relationship("Place", back_populates="sos_requests")
    user = db.relationship("User", back_populates="sos_requests", foreign_keys=[user_id])
    handler = db.relationship(
        "User", back_populates="handled_sos_requests", foreign_keys=[handled_by]
    )

    def to_dict(self):
        return {
            "id": self.id,
            "place": {"id": self.place.id, "name": self.place.name}
            if self.place
            else None,
            "user": {"id": self.user.id, "name": self.user.name}
            if self.user
            else None,
            "emergency_type": self.emergency_type,
            "message": self.message,
            "contact_number": self.contact_number,
            "location_note": self.location_note,
            "status": self.status,
            "response_note": self.response_note,
            "created_at": iso(self.created_at),
            "updated_at": iso(self.updated_at),
            "resolved_at": iso(self.resolved_at),
            "handled_by": self.handler.name if self.handler else None,
        }


FEEDBACK_CATEGORIES = {
    "broken_lift",
    "blocked_ramp",
    "inaccessible_exit",
    "incorrect_information",
    "suggestion",
    "other",
}


class Feedback(db.Model):
    __tablename__ = "user_feedback"

    id = db.Column(db.Integer, primary_key=True)
    place_id = db.Column(
        db.Integer, db.ForeignKey("public_places.id"), nullable=False, index=True
    )
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id"), nullable=False, index=True
    )
    category = db.Column(db.String(40), nullable=False, default="other")
    comment = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(20), nullable=False, default="pending", index=True)
    photo_id = db.Column(db.Integer, db.ForeignKey("uploaded_images.id"))
    reviewer_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    verification_notes = db.Column(db.Text)
    reviewed_at = db.Column(db.DateTime(timezone=True))
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    place = db.relationship("Place", back_populates="feedback_entries")
    user = db.relationship("User", back_populates="feedback_entries", foreign_keys=[user_id])
    reviewer = db.relationship("User", foreign_keys=[reviewer_id])
    photo = db.relationship("UploadedImage", foreign_keys=[photo_id])

    def to_dict(self):
        return {
            "id": self.id,
            "place": {"id": self.place.id, "name": self.place.name}
            if self.place
            else None,
            "user": {"id": self.user.id, "name": self.user.name}
            if self.user
            else None,
            "category": self.category,
            "comment": self.comment,
            "status": self.status,
            "verification_notes": self.verification_notes,
            "reviewed_at": iso(self.reviewed_at),
            "reviewer": self.reviewer.name if self.reviewer else None,
            "photo": self.photo.to_dict() if self.photo else None,
            "created_at": iso(self.created_at),
        }


class AccessibilityBreakdown(db.Model):
    __tablename__ = "accessibility_breakdowns"

    id = db.Column(db.Integer, primary_key=True)
    place_id = db.Column(
        db.Integer,
        db.ForeignKey("public_places.id"),
        nullable=False,
        unique=True,
        index=True,
    )
    mobility_score = db.Column(db.Float)
    visual_score = db.Column(db.Float)
    hearing_score = db.Column(db.Float)
    emergency_score = db.Column(db.Float)
    classification = db.Column(db.String(40), nullable=False, default="Unverified")
    critical_flags = db.Column(db.Text)
    computed_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    place = db.relationship("Place", back_populates="breakdown")

    def flags(self):
        if not self.critical_flags:
            return []
        try:
            return json.loads(self.critical_flags)
        except (TypeError, ValueError):
            return []

    def to_dict(self):
        return {
            "mobility_score": round(self.mobility_score, 1)
            if self.mobility_score is not None
            else None,
            "visual_score": round(self.visual_score, 1)
            if self.visual_score is not None
            else None,
            "hearing_score": round(self.hearing_score, 1)
            if self.hearing_score is not None
            else None,
            "emergency_score": round(self.emergency_score, 1)
            if self.emergency_score is not None
            else None,
            "classification": self.classification,
            "critical_flags": self.flags(),
            "computed_at": iso(self.computed_at),
        }
