from flask import Blueprint, current_app, jsonify, request
from flask_jwt_extended import jwt_required
from sqlalchemy import or_

from ..common import clean_code, clean_text, parse_coordinate, parse_int
from ..extensions import db
from ..security.guards import permission_required
from ..security.models import log_audit
from ..utils import ApiError, current_user, json_body, paginate, save_image
from .models import (
    BUILDING_TYPES,
    INSTITUTION_TYPES,
    Building,
    Campus,
    Floor,
    Institution,
    Room,
)

bp = Blueprint("campus", __name__, url_prefix="/api")
campus_bp = bp


def _get(model, row_id, label):
    row = db.session.get(model, row_id)
    if row is None:
        raise ApiError(f"{label} not found.", 404)
    return row


def _image_upload(field, label, optional=True):
    file = request.files.get(field)
    if file is None or not getattr(file, "filename", ""):
        if optional:
            return None
        raise ApiError(f"Select a {label.lower()} file.", 400)
    return save_image(file, current_app.config["UPLOAD_FOLDER"])


# Institutions --------------------------------------------------------------

@bp.get("/institutions")
def list_institutions():
    query = Institution.query
    search = (request.args.get("q") or "").strip()
    if search:
        pattern = f"%{search}%"
        query = query.filter(
            or_(Institution.name.ilike(pattern), Institution.code.ilike(pattern))
        )
    result = paginate(query)
    return jsonify(
        {
            "institutions": [item.to_dict() for item in result["items"]],
            "meta": {
                "page": result["page"],
                "per_page": result["per_page"],
                "total": result["total"],
                "pages": result["pages"],
            },
        }
    )


@bp.get("/institutions/<int:institution_id>")
def get_institution(institution_id):
    return jsonify(
        {"institution": _get(Institution, institution_id, "Institution").to_dict(detail=True)}
    )


@bp.post("/institutions")
@jwt_required()
@permission_required("institution.manage")
def create_institution():
    user = current_user()
    data = json_body()
    name = clean_text(data.get("name"), "Name", 180, required=True)
    code = clean_code(data.get("code") or name)
    if Institution.query.filter_by(code=code).first():
        raise ApiError("An institution with this code already exists.", 409)
    institution_type = str(data.get("institution_type") or "college").strip()
    if institution_type not in INSTITUTION_TYPES:
        raise ApiError("Choose a valid institution type.", 400)
    institution = Institution(
        name=name,
        code=code,
        institution_type=institution_type,
        address=clean_text(data.get("address"), "Address", 255, required=True),
        city=clean_text(data.get("city"), "City", 120, required=True),
        latitude=parse_coordinate(data.get("latitude"), "Latitude", -90, 90),
        longitude=parse_coordinate(data.get("longitude"), "Longitude", -180, 180),
        contact_name=clean_text(data.get("contact_name"), "Contact name", 120),
        contact_email=clean_text(data.get("contact_email"), "Contact email", 255),
        contact_phone=clean_text(data.get("contact_phone"), "Contact phone", 40),
        administrative_details=clean_text(data.get("administrative_details"), "Administrative details", 2000),
        created_by=user.id,
    )
    db.session.add(institution)
    db.session.flush()
    log_audit("institution.created", "Institution", institution.id, f"Created {code}.", user.id)
    db.session.commit()
    return jsonify({"institution": institution.to_dict(detail=True)}), 201


@bp.patch("/institutions/<int:institution_id>")
@jwt_required()
@permission_required("institution.manage")
def update_institution(institution_id):
    user = current_user()
    institution = _get(Institution, institution_id, "Institution")
    data = json_body()
    if "name" in data:
        institution.name = clean_text(data.get("name"), "Name", 180, required=True)
    if "institution_type" in data:
        institution_type = str(data.get("institution_type") or "").strip()
        if institution_type not in INSTITUTION_TYPES:
            raise ApiError("Choose a valid institution type.", 400)
        institution.institution_type = institution_type
    for field, label, length in (
        ("address", "Address", 255),
        ("city", "City", 120),
        ("contact_name", "Contact name", 120),
        ("contact_email", "Contact email", 255),
        ("contact_phone", "Contact phone", 40),
        ("administrative_details", "Administrative details", 2000),
        ("status", "Status", 20),
    ):
        if field in data:
            setattr(institution, field, clean_text(data.get(field), label, length))
    if "latitude" in data:
        institution.latitude = parse_coordinate(data.get("latitude"), "Latitude", -90, 90)
    if "longitude" in data:
        institution.longitude = parse_coordinate(data.get("longitude"), "Longitude", -180, 180)
    log_audit("institution.updated", "Institution", institution.id, "Institution details updated.", user.id)
    db.session.commit()
    return jsonify({"institution": institution.to_dict(detail=True)})


@bp.post("/institutions/<int:institution_id>/map")
@jwt_required()
@permission_required("institution.manage")
def upload_institution_map(institution_id):
    user = current_user()
    institution = _get(Institution, institution_id, "Institution")
    saved = _image_upload("map_file", "Campus map", optional=False)
    institution.map_file = saved["filename"]
    log_audit("institution.map_uploaded", "Institution", institution.id, saved["filename"], user.id)
    db.session.commit()
    return jsonify({"institution": institution.to_dict(detail=True)})


# Campuses -----------------------------------------------------------------

@bp.get("/campuses")
def list_campuses():
    query = Campus.query
    institution_id = request.args.get("institution_id")
    if institution_id:
        query = query.filter(Campus.institution_id == parse_int(institution_id, "institution_id", 1))
    result = paginate(query)
    return jsonify(
        {
            "campuses": [item.to_dict() for item in result["items"]],
            "meta": {
                "page": result["page"],
                "per_page": result["per_page"],
                "total": result["total"],
                "pages": result["pages"],
            },
        }
    )


@bp.get("/campuses/<int:campus_id>")
def get_campus(campus_id):
    return jsonify({"campus": _get(Campus, campus_id, "Campus").to_dict(detail=True)})


@bp.post("/campuses")
@jwt_required()
@permission_required("institution.manage")
def create_campus():
    user = current_user()
    data = json_body()
    institution = _get(
        Institution, parse_int(data.get("institution_id"), "Institution", 1), "Institution"
    )
    name = clean_text(data.get("name"), "Name", 160, required=True)
    code = clean_code(data.get("code") or name)
    if Campus.query.filter_by(institution_id=institution.id, code=code).first():
        raise ApiError("A campus with this code already exists in the institution.", 409)
    campus = Campus(
        institution=institution,
        name=name,
        code=code,
        address=clean_text(data.get("address"), "Address", 255),
        latitude=parse_coordinate(data.get("latitude"), "Latitude", -90, 90),
        longitude=parse_coordinate(data.get("longitude"), "Longitude", -180, 180),
    )
    db.session.add(campus)
    db.session.flush()
    log_audit("campus.created", "Campus", campus.id, f"Created {code}.", user.id)
    db.session.commit()
    return jsonify({"campus": campus.to_dict(detail=True)}), 201


@bp.patch("/campuses/<int:campus_id>")
@jwt_required()
@permission_required("campus.manage")
def update_campus(campus_id):
    user = current_user()
    campus = _get(Campus, campus_id, "Campus")
    data = json_body()
    for field, label, length in (
        ("name", "Name", 160),
        ("address", "Address", 255),
        ("status", "Status", 20),
    ):
        if field in data:
            setattr(campus, field, clean_text(data.get(field), label, length, required=field == "name"))
    if "latitude" in data:
        campus.latitude = parse_coordinate(data.get("latitude"), "Latitude", -90, 90)
    if "longitude" in data:
        campus.longitude = parse_coordinate(data.get("longitude"), "Longitude", -180, 180)
    log_audit("campus.updated", "Campus", campus.id, "Campus details updated.", user.id)
    db.session.commit()
    return jsonify({"campus": campus.to_dict(detail=True)})


@bp.post("/campuses/<int:campus_id>/map")
@jwt_required()
@permission_required("campus.manage")
def upload_campus_map(campus_id):
    user = current_user()
    campus = _get(Campus, campus_id, "Campus")
    saved = _image_upload("map_file", "Campus map", optional=False)
    campus.campus_map = saved["filename"]
    log_audit("campus.map_uploaded", "Campus", campus.id, saved["filename"], user.id)
    db.session.commit()
    return jsonify({"campus": campus.to_dict(detail=True)})


# Buildings ----------------------------------------------------------------

@bp.get("/buildings")
def list_buildings():
    query = Building.query
    campus_id = request.args.get("campus_id")
    building_type = (request.args.get("type") or "").strip()
    if campus_id:
        query = query.filter(Building.campus_id == parse_int(campus_id, "campus_id", 1))
    if building_type in BUILDING_TYPES:
        query = query.filter(Building.building_type == building_type)
    result = paginate(query)
    return jsonify(
        {
            "buildings": [item.to_dict() for item in result["items"]],
            "meta": {
                "page": result["page"],
                "per_page": result["per_page"],
                "total": result["total"],
                "pages": result["pages"],
            },
        }
    )


@bp.get("/buildings/<int:building_id>")
def get_building(building_id):
    building = _get(Building, building_id, "Building")
    data = building.to_dict(detail=True)
    data["floors"] = [floor.to_dict() for floor in building.floors]
    return jsonify({"building": data})


@bp.post("/buildings")
@jwt_required()
@permission_required("campus.manage")
def create_building():
    user = current_user()
    data = json_body()
    campus = _get(Campus, parse_int(data.get("campus_id"), "Campus", 1), "Campus")
    name = clean_text(data.get("name"), "Name", 180, required=True)
    code = clean_code(data.get("code") or name)
    if Building.query.filter_by(campus_id=campus.id, code=code).first():
        raise ApiError("A building with this code already exists on this campus.", 409)
    building_type = str(data.get("building_type") or "other").strip()
    if building_type not in BUILDING_TYPES:
        raise ApiError("Choose a valid building type.", 400)
    building = Building(
        campus=campus,
        name=name,
        code=code,
        building_type=building_type,
        address=clean_text(data.get("address"), "Address", 255),
        latitude=parse_coordinate(data.get("latitude"), "Latitude", -90, 90)
        if data.get("latitude")
        else None,
        longitude=parse_coordinate(data.get("longitude"), "Longitude", -180, 180)
        if data.get("longitude")
        else None,
    )
    db.session.add(building)
    db.session.flush()
    log_audit("building.created", "Building", building.id, f"Created {code}.", user.id)
    db.session.commit()
    return jsonify({"building": building.to_dict(detail=True)}), 201


@bp.patch("/buildings/<int:building_id>")
@jwt_required()
@permission_required("campus.manage")
def update_building(building_id):
    user = current_user()
    building = _get(Building, building_id, "Building")
    data = json_body()
    for field, label, length in (
        ("name", "Name", 180),
        ("address", "Address", 255),
        ("status", "Status", 20),
    ):
        if field in data:
            setattr(building, field, clean_text(data.get(field), label, length, required=field == "name"))
    if "building_type" in data:
        building_type = str(data.get("building_type") or "").strip()
        if building_type not in BUILDING_TYPES:
            raise ApiError("Choose a valid building type.", 400)
        building.building_type = building_type
    if "latitude" in data:
        building.latitude = parse_coordinate(data.get("latitude"), "Latitude", -90, 90)
    if "longitude" in data:
        building.longitude = parse_coordinate(data.get("longitude"), "Longitude", -180, 180)
    log_audit("building.updated", "Building", building.id, "Building details updated.", user.id)
    db.session.commit()
    return jsonify({"building": building.to_dict(detail=True)})


@bp.post("/buildings/<int:building_id>/image")
@jwt_required()
@permission_required("campus.manage")
def upload_building_image(building_id):
    user = current_user()
    building = _get(Building, building_id, "Building")
    saved = _image_upload("image_file", "Building image", optional=False)
    building.image_file = saved["filename"]
    log_audit("building.image_uploaded", "Building", building.id, saved["filename"], user.id)
    db.session.commit()
    return jsonify({"building": building.to_dict(detail=True)})


# Floors and rooms ----------------------------------------------------------

@bp.get("/buildings/<int:building_id>/floors")
def list_floors(building_id):
    _get(Building, building_id, "Building")
    floors = Floor.query.filter_by(building_id=building_id).order_by(Floor.id).all()
    return jsonify({"floors": [floor.to_dict(detail=True) for floor in floors]})


@bp.post("/buildings/<int:building_id>/floors")
@jwt_required()
@permission_required("campus.manage")
def create_floor(building_id):
    user = current_user()
    building = _get(Building, building_id, "Building")
    data = json_body()
    number = clean_text(data.get("number"), "Floor number", 20, required=True)
    if Floor.query.filter_by(building_id=building.id, number=number).first():
        raise ApiError("This floor number already exists in the building.", 409)
    floor = Floor(
        building=building,
        number=number,
        label=clean_text(data.get("label"), "Label", 80),
        map_data=clean_text(data.get("map_data"), "Map data", 20000),
        notes=clean_text(data.get("notes"), "Notes", 2000),
    )
    db.session.add(floor)
    db.session.flush()
    log_audit("floor.created", "Floor", floor.id, f"Created floor {number}.", user.id)
    db.session.commit()
    return jsonify({"floor": floor.to_dict(detail=True)}), 201


@bp.patch("/floors/<int:floor_id>")
@jwt_required()
@permission_required("campus.manage")
def update_floor(floor_id):
    user = current_user()
    floor = _get(Floor, floor_id, "Floor")
    data = json_body()
    for field, label, length in (
        ("number", "Floor number", 20),
        ("label", "Label", 80),
        ("map_data", "Map data", 20000),
        ("notes", "Notes", 2000),
    ):
        if field in data:
            setattr(floor, field, clean_text(data.get(field), label, length, required=field == "number"))
    log_audit("floor.updated", "Floor", floor.id, "Floor details updated.", user.id)
    db.session.commit()
    return jsonify({"floor": floor.to_dict(detail=True)})


@bp.post("/floors/<int:floor_id>/plan")
@jwt_required()
@permission_required("campus.manage")
def upload_floor_plan(floor_id):
    user = current_user()
    floor = _get(Floor, floor_id, "Floor")
    saved = _image_upload("floor_plan", "Floor plan", optional=False)
    floor.floor_plan = saved["filename"]
    log_audit("floor.plan_uploaded", "Floor", floor.id, saved["filename"], user.id)
    db.session.commit()
    return jsonify({"floor": floor.to_dict(detail=True)})


@bp.get("/floors/<int:floor_id>/rooms")
def list_rooms(floor_id):
    _get(Floor, floor_id, "Floor")
    rooms = Room.query.filter_by(floor_id=floor_id).order_by(Room.number).all()
    return jsonify({"rooms": [room.to_dict() for room in rooms]})


@bp.post("/floors/<int:floor_id>/rooms")
@jwt_required()
@permission_required("campus.manage")
def create_room(floor_id):
    user = current_user()
    floor = _get(Floor, floor_id, "Floor")
    data = json_body()
    number = clean_text(data.get("number"), "Room number", 40, required=True)
    if Room.query.filter_by(floor_id=floor.id, number=number).first():
        raise ApiError("This room number already exists on the floor.", 409)
    room = Room(
        floor=floor,
        number=number,
        name=clean_text(data.get("name"), "Room name", 160),
        room_type=str(data.get("room_type") or "classroom").strip()[:40],
        capacity=parse_int(data.get("capacity"), "Capacity", 0, 10000, required=False),
        notes=clean_text(data.get("notes"), "Notes", 2000),
    )
    db.session.add(room)
    db.session.flush()
    log_audit("room.created", "Room", room.id, f"Created room {number}.", user.id)
    db.session.commit()
    return jsonify({"room": room.to_dict(detail=True)}), 201


@bp.patch("/rooms/<int:room_id>")
@jwt_required()
@permission_required("campus.manage")
def update_room(room_id):
    user = current_user()
    room = _get(Room, room_id, "Room")
    data = json_body()
    for field, label, length in (
        ("number", "Room number", 40),
        ("name", "Room name", 160),
        ("room_type", "Room type", 40),
        ("notes", "Notes", 2000),
    ):
        if field in data:
            setattr(room, field, clean_text(data.get(field), label, length, required=field == "number"))
    if "capacity" in data:
        room.capacity = parse_int(data.get("capacity"), "Capacity", 0, 10000, required=False)
    log_audit("room.updated", "Room", room.id, "Room details updated.", user.id)
    db.session.commit()
    return jsonify({"room": room.to_dict(detail=True)})


@bp.get("/campus/search")
def campus_search():
    query = (request.args.get("q") or "").strip()
    if len(query) < 2:
        raise ApiError("Enter at least 2 characters to search.", 400)
    pattern = f"%{query}%"
    buildings = Building.query.filter(
        or_(Building.name.ilike(pattern), Building.code.ilike(pattern))
    ).limit(20).all()
    rooms = Room.query.filter(
        or_(Room.number.ilike(pattern), Room.name.ilike(pattern))
    ).limit(20).all()
    return jsonify(
        {
            "buildings": [item.to_dict() for item in buildings],
            "rooms": [item.to_dict() for item in rooms],
        }
    )
