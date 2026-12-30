from ..extensions import db
from ..models import iso, utcnow

AVAILABILITY_STATUSES = {
    "available",
    "not_available",
    "under_maintenance",
    "out_of_service",
    "not_verified",
    "temporarily_closed",
}

DEFAULT_AVAILABILITY = "not_verified"

FACILITY_CATEGORIES = {
    "entrance",
    "ramp",
    "lift",
    "corridor",
    "restroom",
    "classroom",
    "laboratory",
    "library",
    "hostel",
    "canteen",
    "auditorium",
    "seminar_hall",
    "sports_complex",
    "administrative_office",
    "parking",
    "medical_centre",
    "bus_stop",
    "emergency_exit",
    "fire_alarm",
    "visual_alarm",
    "audio_alarm",
    "emergency_lighting",
    "first_aid",
    "evacuation_equipment",
    "assembly_point",
    "sos_service",
    "other",
}

STATUS_META = {
    "available": {"label": "Available", "tone": "success", "icon": "check-circle"},
    "not_available": {"label": "Not Available", "tone": "danger", "icon": "x-circle"},
    "under_maintenance": {"label": "Under Maintenance", "tone": "warning", "icon": "tool"},
    "out_of_service": {"label": "Out of Service", "tone": "danger", "icon": "power"},
    "not_verified": {"label": "Not Verified", "tone": "secondary", "icon": "question"},
    "temporarily_closed": {"label": "Temporarily Closed", "tone": "info", "icon": "lock"},
}


class Facility(db.Model):
    __tablename__ = "facilities"

    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(60), nullable=False, unique=True, index=True)
    name = db.Column(db.String(180), nullable=False, index=True)
    category = db.Column(db.String(40), nullable=False, index=True)
    description = db.Column(db.Text)

    institution_id = db.Column(
        db.Integer, db.ForeignKey("institutions.id", ondelete="CASCADE"), index=True
    )
    campus_id = db.Column(
        db.Integer, db.ForeignKey("campuses.id", ondelete="CASCADE"), index=True
    )
    building_id = db.Column(
        db.Integer, db.ForeignKey("buildings.id", ondelete="CASCADE"), index=True
    )
    floor_id = db.Column(
        db.Integer, db.ForeignKey("floors.id", ondelete="SET NULL"), index=True
    )
    room_id = db.Column(
        db.Integer, db.ForeignKey("rooms.id", ondelete="SET NULL"), index=True
    )
    place_id = db.Column(
        db.Integer, db.ForeignKey("public_places.id", ondelete="CASCADE"), index=True
    )

    availability = db.Column(
        db.String(30), nullable=False, default=DEFAULT_AVAILABILITY, index=True
    )
    condition = db.Column(db.String(40))
    verified = db.Column(db.Boolean, nullable=False, default=False)
    last_verified_at = db.Column(db.DateTime(timezone=True))
    verified_by = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"))
    last_updated_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow, index=True
    )
    updated_by = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"))
    notes = db.Column(db.Text)
    active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    institution = db.relationship("Institution", foreign_keys=[institution_id])
    campus = db.relationship("Campus", foreign_keys=[campus_id])
    building = db.relationship("Building", foreign_keys=[building_id])
    floor = db.relationship("Floor", foreign_keys=[floor_id])
    room = db.relationship("Room", foreign_keys=[room_id])
    place = db.relationship("Place", foreign_keys=[place_id])
    verifier = db.relationship("User", foreign_keys=[verified_by])
    updater = db.relationship("User", foreign_keys=[updated_by])
    history = db.relationship(
        "FacilityAvailabilityHistory",
        back_populates="facility",
        cascade="all, delete-orphan",
        order_by="FacilityAvailabilityHistory.created_at.desc()",
    )
    evidence = db.relationship(
        "FacilityEvidence",
        back_populates="facility",
        cascade="all, delete-orphan",
        order_by="FacilityEvidence.created_at.desc()",
    )

    def location_label(self):
        parts = []
        if self.institution is not None:
            parts.append(self.institution.name)
        if self.campus is not None:
            parts.append(self.campus.name)
        if self.building is not None:
            parts.append(self.building.name)
        if self.floor is not None:
            parts.append(self.floor.label or f"Floor {self.floor.number}")
        if self.room is not None:
            parts.append(self.room.number)
        if self.place is not None:
            parts.append(self.place.name)
        return " / ".join(parts) if parts else "Location not recorded"

    def status_meta(self):
        return STATUS_META.get(self.availability, STATUS_META["not_verified"])

    def to_dict(self, detail=False):
        data = {
            "id": self.id,
            "code": self.code,
            "name": self.name,
            "category": self.category,
            "availability": self.availability,
            "availability_label": self.status_meta()["label"],
            "tone": self.status_meta()["tone"],
            "icon": self.status_meta()["icon"],
            "verified": self.verified,
            "condition": self.condition,
            "location": self.location_label(),
            "building_id": self.building_id,
            "campus_id": self.campus_id,
            "institution_id": self.institution_id,
            "place_id": self.place_id,
            "last_updated_at": iso(self.last_updated_at),
        }
        if detail:
            data.update(
                {
                    "description": self.description,
                    "institution_id": self.institution_id,
                    "campus_id": self.campus_id,
                    "building_id": self.building_id,
                    "floor_id": self.floor_id,
                    "room_id": self.room_id,
                    "place_id": self.place_id,
                    "floor": self.floor.to_dict() if self.floor else None,
                    "room": self.room.to_dict() if self.room else None,
                    "last_verified_at": iso(self.last_verified_at),
                    "verified_by": self.verifier.name if self.verifier else None,
                    "updated_by": self.updater.name if self.updater else None,
                    "notes": self.notes,
                    "active": self.active,
                    "created_at": iso(self.created_at),
                    "history": [item.to_dict() for item in self.history[:20]],
                    "evidence": [item.to_dict() for item in self.evidence[:20]],
                }
            )
        return data


class FacilityAvailabilityHistory(db.Model):
    __tablename__ = "facility_availability_history"

    id = db.Column(db.Integer, primary_key=True)
    facility_id = db.Column(
        db.Integer, db.ForeignKey("facilities.id", ondelete="CASCADE"), nullable=False, index=True
    )
    previous_status = db.Column(db.String(30))
    new_status = db.Column(db.String(30), nullable=False)
    reason = db.Column(db.String(500))
    changed_by = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"))
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow, index=True)

    facility = db.relationship("Facility", back_populates="history")
    changer = db.relationship("User", foreign_keys=[changed_by])

    def to_dict(self):
        return {
            "id": self.id,
            "facility_id": self.facility_id,
            "previous_status": self.previous_status,
            "new_status": self.new_status,
            "reason": self.reason,
            "changed_by": self.changer.name if self.changer else "System",
            "created_at": iso(self.created_at),
        }


class FacilityEvidence(db.Model):
    __tablename__ = "facility_evidence"

    id = db.Column(db.Integer, primary_key=True)
    facility_id = db.Column(
        db.Integer, db.ForeignKey("facilities.id", ondelete="CASCADE"), nullable=False, index=True
    )
    uploaded_by = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"))
    title = db.Column(db.String(160))
    filename = db.Column(db.String(255), nullable=False)
    original_name = db.Column(db.String(255))
    content_type = db.Column(db.String(80))
    size = db.Column(db.Integer)
    evidence_type = db.Column(db.String(40), default="photo")
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    facility = db.relationship("Facility", back_populates="evidence")
    uploader = db.relationship("User", foreign_keys=[uploaded_by])

    def to_dict(self):
        return {
            "id": self.id,
            "title": self.title,
            "filename": self.filename,
            "url": f"/uploads/{self.filename}",
            "original_name": self.original_name,
            "content_type": self.content_type,
            "size": self.size,
            "evidence_type": self.evidence_type,
            "uploaded_by": self.uploader.name if self.uploader else None,
            "created_at": iso(self.created_at),
        }


class Notification(db.Model):
    __tablename__ = "notifications"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title = db.Column(db.String(160), nullable=False)
    message = db.Column(db.Text, nullable=False)
    category = db.Column(db.String(40), nullable=False, default="facility")
    severity = db.Column(db.String(20), nullable=False, default="info")
    link = db.Column(db.String(255))
    is_read = db.Column(db.Boolean, nullable=False, default=False, index=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow, index=True)

    user = db.relationship("User", backref="notifications")

    def to_dict(self):
        return {
            "id": self.id,
            "title": self.title,
            "message": self.message,
            "category": self.category,
            "severity": self.severity,
            "link": self.link,
            "is_read": self.is_read,
            "created_at": iso(self.created_at),
        }
