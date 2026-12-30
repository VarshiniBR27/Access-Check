from app.utils import ApiError


def clean_text(value, field, max_length=255, required=False):
    text = str(value or "").strip()
    if required and not text:
        raise ApiError(f"{field} is required.", 400)
    if len(text) > max_length:
        raise ApiError(f"{field} must be {max_length} characters or fewer.", 400)
    return text or None


def clean_code(value, field="Code"):
    code = "".join(
        character.lower() if character.isalnum() else "-" for character in str(value or "").strip()
    ).strip("-")
    if not 1 <= len(code) <= 60:
        raise ApiError(f"{field} must contain between 1 and 60 letters or numbers.", 400)
    return code


def parse_int(value, field, minimum=None, maximum=None, required=True):
    if value is None or str(value).strip() == "":
        if required:
            raise ApiError(f"{field} is required.", 400)
        return None
    try:
        number = int(value)
    except (TypeError, ValueError):
        raise ApiError(f"{field} must be a whole number.", 400) from None
    if minimum is not None and number < minimum:
        raise ApiError(f"{field} must be at least {minimum}.", 400)
    if maximum is not None and number > maximum:
        raise ApiError(f"{field} must be at most {maximum}.", 400)
    return number


def parse_coordinate(value, field, minimum, maximum):
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ApiError(f"{field} must be a number.", 400) from None
    if not minimum <= number <= maximum:
        raise ApiError(f"{field} must be between {minimum} and {maximum}.", 400)
    return number
