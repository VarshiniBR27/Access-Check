from PIL import Image

from app.ai import (
    CHECKLIST_SUGGESTIONS,
    DISCLAIMER,
    _normalise_label,
    _quality_report,
    _yolo_predictions,
    analyze_image,
)


def write_image(tmp_path, image, name="sample.png"):
    path = tmp_path / name
    image.save(path)
    return path


def test_normalise_label():
    assert _normalise_label("Wheelchair Ramp") == "wheelchair_ramp"
    assert _normalise_label(" Accessible-Entrance ") == "accessible_entrance"


def test_quality_report_flags_dark_blurry_image():
    quality = _quality_report(Image.new("RGB", (64, 64), (0, 0, 0)))
    assert quality["width"] == 64
    assert quality["height"] == 64
    assert quality["is_low_light"] is True
    assert quality["is_blurry"] is True
    assert 0.0 <= quality["brightness"] <= 1.0
    assert 0.0 <= quality["edge_density"] <= 1.0


def test_analyze_image_returns_safe_structure(tmp_path):
    path = write_image(tmp_path, Image.new("RGB", (640, 480), (200, 210, 205)))
    analysis = analyze_image(str(path))

    assert analysis["requires_human_verification"] is True
    assert analysis["disclaimer"] == DISCLAIMER
    assert "human" in analysis["disclaimer"].lower()
    assert analysis["method"] in {"quality-only", "opencv-heuristic", "yolo-custom"}
    assert isinstance(analysis["predictions"], list)
    assert analysis["checklist_suggestions"] == CHECKLIST_SUGGESTIONS
    assert analysis["quality"]["width"] == 640
    assert analysis["quality"]["height"] == 480


def test_analyze_image_notes_dark_photos(tmp_path):
    path = write_image(tmp_path, Image.new("RGB", (64, 64), (0, 0, 0)), "dark.png")
    analysis = analyze_image(str(path))
    assert any("dark" in note.lower() for note in analysis["notes"])
    assert any("blurry" in note.lower() for note in analysis["notes"])


def test_yolo_predictions_returns_none_without_model(tmp_path):
    path = write_image(tmp_path, Image.new("RGB", (64, 64), (120, 120, 120)))
    assert _yolo_predictions(str(path), "") is None
    assert _yolo_predictions(str(path), str(tmp_path / "missing.pt")) is None


def test_analyze_image_with_missing_model_falls_back(tmp_path):
    path = write_image(tmp_path, Image.new("RGB", (200, 200), (150, 150, 150)))
    analysis = analyze_image(str(path), model_path=str(tmp_path / "missing.pt"))
    assert analysis["method"] != "yolo-custom"
    assert analysis["model_available"] is False
