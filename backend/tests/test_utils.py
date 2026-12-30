import pytest
from support import make_image_bytes

from app.utils import (
    ALLOWED_FORMATS,
    MAX_IMAGE_BYTES,
    ApiError,
    parse_bool,
    parse_float,
    require_fields,
    save_image,
    slugify,
    time_ago,
    validate_email,
    validate_password,
)


class FakeFile:
    def __init__(self, data, filename="evidence.png"):
        self._data = data
        self.filename = filename

    def read(self):
        return self._data


def test_slugify():
    assert slugify("Wheelchair Ramp!") == "wheelchair-ramp"
    assert slugify("  Metro -- Station  ") == "metro-station"
    assert slugify("!!!") == ""


def test_parse_float():
    assert parse_float("12.5", "lat") == 12.5
    assert parse_float(12, "lat") == 12.0
    assert parse_float(None, "lat", required=False) is None
    assert parse_float("", "lat", required=False) is None

    with pytest.raises(ApiError) as missing:
        parse_float(None, "lat")
    assert "required" in missing.value.message

    with pytest.raises(ApiError) as invalid:
        parse_float("abc", "lat")
    assert invalid.value.message == "lat must be a number."

    with pytest.raises(ApiError) as low:
        parse_float(-91, "lat", -90, 90)
    assert "at least" in low.value.message

    with pytest.raises(ApiError) as high:
        parse_float(91, "lat", -90, 90)
    assert "at most" in high.value.message


def test_parse_bool():
    assert parse_bool(None) is False
    assert parse_bool(None, default=True) is True
    for truthy in ("1", "true", "TRUE", "yes", "on"):
        assert parse_bool(truthy) is True
    for falsy in ("0", "false", "no", "off", ""):
        assert parse_bool(falsy) is False


def test_require_fields_reports_all_missing():
    with pytest.raises(ApiError) as error:
        require_fields({"name": "  ", "email": "a@b.co"}, ["name", "email", "password"])
    assert error.value.status_code == 400
    assert set(error.value.details) == {"name", "password"}


def test_validate_email():
    assert validate_email("  User@Example.COM ") == "user@example.com"
    for bad in ("not-an-email", "missing@domain", "@domain.com", "a b@c.co", ""):
        with pytest.raises(ApiError):
            validate_email(bad)


def test_validate_password():
    assert validate_password("Strong123") == "Strong123"
    with pytest.raises(ApiError) as short:
        validate_password("short1")
    assert "8 characters" in short.value.message
    with pytest.raises(ApiError) as no_digit:
        validate_password("onlyletters")
    assert "letter and one number" in no_digit.value.message


def test_time_ago_is_in_the_past():
    earlier = time_ago(3)
    assert earlier.tzinfo is not None
    assert earlier < time_ago(0)


@pytest.mark.parametrize("image_format", ["PNG", "JPEG", "WEBP"])
def test_save_image_supported_formats(tmp_path, image_format):
    raw = make_image_bytes(image_format).getvalue()
    suffix = ALLOWED_FORMATS[image_format]
    saved = save_image(FakeFile(raw, f"photo.{suffix.lstrip('.')}"), str(tmp_path))
    assert saved["filename"].endswith(suffix)
    assert saved["size"] == len(raw)
    assert saved["width"] == 640
    assert saved["height"] == 480
    assert (tmp_path / saved["filename"]).exists()


def test_save_image_none_and_empty(tmp_path):
    assert save_image(None, str(tmp_path)) is None
    assert save_image(FakeFile(b"", ""), str(tmp_path)) is None

    with pytest.raises(ApiError) as empty:
        save_image(FakeFile(b"", "empty.png"), str(tmp_path))
    assert empty.value.message == "Uploaded image is empty."


def test_save_image_rejects_large_and_invalid(tmp_path):
    too_large = b"0" * (MAX_IMAGE_BYTES + 1)
    with pytest.raises(ApiError) as large:
        save_image(FakeFile(too_large, "big.png"), str(tmp_path))
    assert "smaller than 5 MB" in large.value.message

    with pytest.raises(ApiError) as invalid:
        save_image(FakeFile(b"not-an-image", "bad.png"), str(tmp_path))
    assert invalid.value.message == "Uploaded file is not a valid image."


def test_save_image_rejects_unsupported_format(tmp_path):
    raw = make_image_bytes("GIF").getvalue()
    with pytest.raises(ApiError) as unsupported:
        save_image(FakeFile(raw, "animation.gif"), str(tmp_path))
    assert "Only JPEG, PNG and WebP" in unsupported.value.message
