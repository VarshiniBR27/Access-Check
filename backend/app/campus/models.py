from sqlalchemy import UniqueConstraint

from ..extensions import db
from ..models import iso, utcnow

INSTITUTION_TYPES = {
    "college",
    "university",
    "school",
    "hospital",
    "government",
    "public_institution",
}


class Institution(db.Model):
    __tablename__ = "institutions"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(180), nullable=False, index=True)
    code = db.Column(db.String(40), nullable=False, unique=True, index=True)
    institution_type = db.Column(db.String(40), nullable=False, default="college")
    address = db.Column(db.String(255), nullable=False)
    city = db.Column(db.String(120), nullable=False, index=True)
    latitude = db.Column(db.Float, nullable=False)
    longitude = db.Column(db.Float, nullable=False)
    map_file = db.Column(db.String(255))
    contact_name = db.Column(db.String(120))
    contact_email = db.Column(db.String(255))
    contact_phone = db.Column(db.String(40))
    administrative_details = db.Column(db.Text)
    status = db.Column(db.String(20), nullable=False, default="active", index=True)
    created_by = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"))
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    creator = db.relationship("User", foreign_keys=[created_by])
    campuses = db.relationship(
        "Campus", back_populates="institution", cascade="all, delete-orphan"
    )

    def to_dict(self, detail=False):
        data = {
            "id": self.id,
            "name": self.name,
            "code": self.code,
            "institution_type": self.institution_type,
            "address": self.address,
            "city": self.city,
            "latitude": self.latitude,
            "longitude": self.longitude,
            "status": self.status,
            "created_at": iso(self.created_at),
        }
        if detail:
            data.update(
                {
                    "map_file": self.map_file,
                    "map_url": f"/uploads/{self.map_file}" if self.map_file else None,
                    "contact_name": self.contact_name,
                    "contact_email": self.contact_email,
                    "contact_phone": self.contact_phone,
                    "administrative_details": self.administrative_details,
                    "updated_at": iso(self.updated_at),
                    "campus_count": len(self.campuses),
                }
            )
        return data


class Campus(db.Model):
    __tablename__ = "campuses"
    __table_args__ = (
        UniqueConstraint("institution_id", "code", name="uq_campus_institution_code"),
    )

    id = db.Column(db.Integer, primary_key=True)
    institution_id = db.Column(
        db.Integer,
        db.ForeignKey("institutions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name = db.Column(db.String(160), nullable=False, index=True)
    code = db.Column(db.String(40), nullable=False)
    address = db.Column(db.String(255))
    latitude = db.Column(db.Float, nullable=False)
    longitude = db.Column(db.Float, nullable=False)
    campus_map = db.Column(db.String(255))
    status = db.Column(db.String(20), nullable=False, default="active")
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    institution = db.relationship("Institution", back_populates="campuses")
    buildings = db.relationship(
        "Building", back_populates="campus", cascade="all, delete-orphan"
    )

    def to_dict(self, detail=False):
        data = {
            "id": self.id,
            "institution_id": self.institution_id,
            "institution": self.institution.name if self.institution else None,
            "name": self.name,
            "code": self.code,
            "address": self.address,
            "latitude": self.latitude,
            "longitude": self.longitude,
            "status": self.status,
        }
        if detail:
            data.update(
                {
                    "campus_map": self.campus_map,
                    "map_url": f"/uploads/{self.campus_map}" if self.campus_map else None,
                    "created_at": iso(self.created_at),
                    "updated_at": iso(self.updated_at),
                    "building_count": len(self.buildings),
                }
            )
        return data


BUILDING_TYPES = {
    "academic_block",
    "classroom",
    "computer_lab",
    "science_lab",
    "library",
    "hostel",
    "canteen",
    "auditorium",
    "seminar_hall",
    "sports_complex",
    "administrative_office",
    "parking",
    "medical_centre",
    "restroom",
    "bus_stop",
    "other",
}


class Building(db.Model):
    __tablename__ = "buildings"
    __table_args__ = (
        UniqueConstraint("campus_id", "code", name="uq_building_campus_code"),
    )

    id = db.Column(db.Integer, primary_key=True)
    campus_id = db.Column(
        db.Integer, db.ForeignKey("campuses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name = db.Column(db.String(180), nullable=False, index=True)
    code = db.Column(db.String(40), nullable=False)
    building_type = db.Column(db.String(40), nullable=False, default="other", index=True)
    address = db.Column(db.String(255))
    latitude = db.Column(db.Float)
    longitude = db.Column(db.Float)
    image_file = db.Column(db.String(255))
    status = db.Column(db.String(20), nullable=False, default="active")
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = db.Column(
        db.DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    campus = db.relationship("Campus", back_populates="buildings")
    floors = db.relationship(
        "Floor", back_populates="building", cascade="all, delete-orphan"
    )

    def to_dict(self, detail=False):
        data = {
            "id": self.id,
            "campus_id": self.campus_id,
            "name": self.name,
            "code": self.code,
            "building_type": self.building_type,
            "latitude": self.latitude,
            "longitude": self.longitude,
            "status": self.status,
        }
        if detail:
            data.update(
                {
                    "campus": self.campus.name if self.campus else None,
                    "address": self.address,
                    "image_file": self.image_file,
                    "image_url": f"/uploads/{self.image_file}" if self.image_file else None,
                    "created_at": iso(self.created_at),
                    "updated_at": iso(self.updated_at),
                    "floor_count": len(self.floors),
                }
            )
        return data


class Floor(db.Model):
    __tablename__ = "floors"
    __table_args__ = (UniqueConstraint("building_id", "number", name="uq_floor_building_number"),)

    id = db.Column(db.Integer, primary_key=True)
    building_id = db.Column(
        db.Integer, db.ForeignKey("buildings.id", ondelete="CASCADE"), nullable=False, index=True
    )
    number = db.Column(db.String(20), nullable=False)
    label = db.Column(db.String(80))
    floor_plan = db.Column(db.String(255))
    map_data = db.Column(db.Text)
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    building = db.relationship("Building", back_populates="floors")
    rooms = db.relationship("Room", back_populates="floor", cascade="all, delete-orphan")

    def to_dict(self, detail=False):
        data = {
            "id": self.id,
            "building_id": self.building_id,
            "number": self.number,
            "label": self.label or f"Floor {self.number}",
        }
        if detail:
            data.update(
                {
                    "floor_plan": self.floor_plan,
                    "floor_plan_url": f"/uploads/{self.floor_plan}" if self.floor_plan else None,
                    "map_data": self.map_data,
                    "notes": self.notes,
                    "room_count": len(self.rooms),
                    "created_at": iso(self.created_at),
                }
            )
        return data


class Room(db.Model):
    __tablename__ = "rooms"
    __table_args__ = (UniqueConstraint("floor_id", "number", name="uq_room_floor_number"),)

    id = db.Column(db.Integer, primary_key=True)
    floor_id = db.Column(
        db.Integer, db.ForeignKey("floors.id", ondelete="CASCADE"), nullable=False, index=True
    )
    number = db.Column(db.String(40), nullable=False)
    name = db.Column(db.String(160))
    room_type = db.Column(db.String(40), nullable=False, default="classroom")
    capacity = db.Column(db.Integer)
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    floor = db.relationship("Floor", back_populates="rooms")

    def to_dict(self, detail=False):
        data = {
            "id": self.id,
            "floor_id": self.floor_id,
            "number": self.number,
            "name": self.name,
            "room_type": self.room_type,
        }
        if detail:
            data.update(
                {
                    "capacity": self.capacity,
                    "notes": self.notes,
                    "created_at": iso(self.created_at),
                }
            )
        return data
