import os
import re
import uuid
from datetime import UTC, datetime, timedelta
from functools import wraps
from io import BytesIO

from flask import request
from flask_jwt_extended import get_current_user as jwt_current_user
from flask_jwt_extended import (
    get_jwt_identity,
    jwt_required,
)
from PIL import Image, ImageOps, UnidentifiedImageError
from werkzeug.utils import secure_filename

from .extensions import db
from .models import User

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
ALLOWED_FORMATS = {"JPEG": ".jpg", "PNG": ".png", "WEBP": ".webp"}
MAX_IMAGE_BYTES = 5 * 1024 * 1024
MAX_DOCUMENT_BYTES = 10 * 1024 * 1024
DOCUMENT_TYPES = {
    ".pdf": "application/pdf",
    ".doc": "application/msword",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".txt": "text/plain",
}
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}


class ApiError(Exception):
    def __init__(self, message, status_code=400, details=None):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.details = details


def error_response(error):
    payload = {"error": error.message}
    if error.details:
        payload["details"] = error.details
    return payload, error.status_code


def json_body():
    return request.get_json(silent=True) or {}


def require_fields(data, fields):
    missing = [field for field in fields if not str(data.get(field, "")).strip()]
    if missing:
        raise ApiError(
            "Missing required fields.",
            400,
            {field: "This field is required." for field in missing},
        )


def validate_email(email):
    email = (email or "").strip().lower()
    if not EMAIL_RE.match(email):
        raise ApiError("Enter a valid email address.", 400)
    return email


def validate_password(password):
    password = password or ""
    if len(password) < 8:
        raise ApiError("Password must be at least 8 characters long.", 400)
    if not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        raise ApiError("Password must include at least one letter and one number.", 400)
    return password


def current_user():
    user = jwt_current_user()
    if user is None:
        identity = get_jwt_identity()
        if identity is not None:
            user = db.session.get(User, int(identity))
    if user is None:
        raise ApiError("Authentication required.", 401)
    if not user.is_active:
        raise ApiError("This account has been deactivated.", 403)
    return user


def admin_required(fn):
    @wraps(fn)
    @jwt_required()
    def wrapper(*args, **kwargs):
        user = current_user()
        if not user.is_admin:
            raise ApiError("Administrator access required.", 403)
        return fn(*args, **kwargs)

    return wrapper


def paginate(query, default_per_page=12, max_per_page=60):
    try:
        page = max(1, int(request.args.get("page", 1)))
    except ValueError:
        page = 1
    try:
        per_page = min(max_per_page, max(1, int(request.args.get("per_page", default_per_page))))
    except ValueError:
        per_page = default_per_page
    result = query.paginate(page=page, per_page=per_page, error_out=False)
    return {
        "items": result.items,
        "page": result.page,
        "per_page": per_page,
        "total": result.total,
        "pages": result.pages,
    }


def parse_float(value, field, minimum=None, maximum=None, required=True):
    if value is None or str(value).strip() == "":
        if required:
            raise ApiError(f"{field} is required.", 400)
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ApiError(f"{field} must be a number.", 400) from None
    if minimum is not None and number < minimum:
        raise ApiError(f"{field} must be at least {minimum}.", 400)
    if maximum is not None and number > maximum:
        raise ApiError(f"{field} must be at most {maximum}.", 400)
    return number


def parse_bool(value, default=False):
    if value is None:
        return default
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


def slugify(value):
    return re.sub(r"[^a-z0-9]+", "-", (value or "").lower()).strip("-")


def save_image(file, upload_folder):
    if file is None or not getattr(file, "filename", ""):
        return None
    raw = file.read()
    if not raw:
        raise ApiError("Uploaded image is empty.", 400)
    if len(raw) > MAX_IMAGE_BYTES:
        raise ApiError("Image must be smaller than 5 MB.", 400)
    try:
        probe = Image.open(BytesIO(raw))
        image_format = (probe.format or "").upper()
        probe.verify()
    except (UnidentifiedImageError, OSError):
        raise ApiError("Uploaded file is not a valid image.", 400) from None
    if image_format not in ALLOWED_FORMATS:
        raise ApiError("Only JPEG, PNG and WebP images are supported.", 400)

    image = Image.open(BytesIO(raw))
    image = ImageOps.exif_transpose(image)
    extension = ALLOWED_FORMATS[image_format]
    filename = f"{uuid.uuid4().hex}{extension}"
    os.makedirs(upload_folder, exist_ok=True)
    path = os.path.join(upload_folder, filename)

    if image_format == "JPEG":
        image.convert("RGB").save(path, "JPEG", quality=88, optimize=True)
    elif image_format == "PNG":
        if image.mode not in {"RGB", "RGBA"}:
            image = image.convert("RGBA")
        image.save(path, "PNG", optimize=True)
    else:
        image.convert("RGB").save(path, "WEBP", quality=88)

    return {
        "filename": filename,
        "path": path,
        "original_name": secure_filename(file.filename)[:255],
        "content_type": f"image/{'jpeg' if image_format == 'JPEG' else image_format.lower()}",
        "size": len(raw),
        "width": image.width,
        "height": image.height,
    }


def save_document(file, upload_folder):
    if file is None or not getattr(file, "filename", ""):
        return None
    raw = file.read()
    if not raw:
        raise ApiError("Uploaded document is empty.", 400)
    if len(raw) > MAX_DOCUMENT_BYTES:
        raise ApiError("Document must be smaller than 10 MB.", 400)

    original_name = secure_filename(file.filename)[:255]
    extension = os.path.splitext(original_name)[1].lower()
    if extension not in DOCUMENT_TYPES:
        raise ApiError("Only PDF, Word and text documents are supported.", 400)
    if extension == ".pdf" and not raw.startswith(b"%PDF-"):
        raise ApiError("Uploaded PDF is not a valid document.", 400)

    filename = f"{uuid.uuid4().hex}{extension}"
    os.makedirs(upload_folder, exist_ok=True)
    path = os.path.join(upload_folder, filename)
    with open(path, "wb") as destination:
        destination.write(raw)

    return {
        "filename": filename,
        "path": path,
        "original_name": original_name,
        "content_type": DOCUMENT_TYPES[extension],
        "size": len(raw),
    }


def save_evidence(file, upload_folder):
    if file is None or not getattr(file, "filename", ""):
        raise ApiError("Select a file to upload.", 400)
    original_name = secure_filename(file.filename)
    extension = os.path.splitext(original_name)[1].lower()
    if extension in DOCUMENT_TYPES:
        return save_document(file, upload_folder)
    if extension in IMAGE_EXTENSIONS:
        return save_image(file, upload_folder)
    raise ApiError("Only images, PDF, Word and text documents are supported.", 400)


def time_ago(days):
    return datetime.now(UTC) - timedelta(days=days)
