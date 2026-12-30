import os

from PIL import Image, ImageFilter, ImageOps, ImageStat

DISCLAIMER = (
    "AI output is a preliminary, low-confidence suggestion. It must be verified "
    "by a human before it is published as an accessibility fact."
)

CHECKLIST_SUGGESTIONS = [
    "Photograph the main entrance from the street so the approach is visible.",
    "Capture the ramp or step edge straight-on, including any handrails.",
    "Include a wide shot that shows the doorway width next to a person or object for scale.",
    "Photograph signage for accessible restrooms, lifts and reserved parking.",
    "Avoid heavy shadows and keep the camera steady for a sharper image.",
]

ACCESSIBILITY_CLASSES = {
    "ramp": "ramp",
    "wheelchair_ramp": "ramp",
    "stairs": "stairs",
    "staircase": "stairs",
    "elevator": "elevator",
    "lift": "elevator",
    "accessible_entrance": "accessible_entrance",
    "entrance": "accessible_entrance",
    "handrail": "handrail",
    "tactile_paving": "tactile_paving",
    "braille": "braille_signage",
    "braille_signage": "braille_signage",
    "accessible_restroom": "accessible_restroom",
    "reserved_parking": "reserved_parking",
}

_YOLO_CACHE = {}


def _normalise_label(value):
    return str(value).strip().lower().replace(" ", "_").replace("-", "_")


def _quality_report(image):
    analysis = image.copy()
    analysis.thumbnail((1024, 1024))
    gray = analysis.convert("L")
    base = ImageStat.Stat(gray)
    edges = gray.filter(ImageFilter.FIND_EDGES)
    edge_stat = ImageStat.Stat(edges)

    brightness = round(base.mean[0] / 255.0, 4)
    contrast = round(base.stddev[0] / 255.0, 4)
    edge_density = round(min(1.0, edge_stat.mean[0] / 64.0), 4)
    blur_score = round(edge_stat.stddev[0], 2)

    return {
        "width": image.width,
        "height": image.height,
        "brightness": brightness,
        "contrast": contrast,
        "edge_density": edge_density,
        "blur_score": blur_score,
        "is_low_light": brightness < 0.28,
        "is_blurry": blur_score < 12,
    }


def _opencv_predictions(path, quality):
    try:
        import cv2
        import numpy as np
    except ImportError:
        return None

    image = cv2.imread(path)
    if image is None:
        return None
    height, width = image.shape[:2]
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    gray = cv2.GaussianBlur(gray, (5, 5), 0)
    edges = cv2.Canny(gray, 50, 150)
    lines = cv2.HoughLinesP(
        edges,
        1,
        np.pi / 180,
        threshold=60,
        minLineLength=int(width * 0.2),
        maxLineGap=12,
    )
    if lines is None:
        return []

    horizontal = 0
    vertical = 0
    for line in lines[:, 0]:
        x1, y1, x2, y2 = (int(v) for v in line)
        dx = abs(x2 - x1)
        dy = abs(y2 - y1)
        if dy <= max(4, dx * 0.1):
            horizontal += 1
        elif dx <= max(4, dy * 0.1):
            vertical += 1

    predictions = []
    if horizontal >= 4 and vertical >= 2:
        predictions.append(
            {
                "label": "ramp",
                "confidence": 0.34,
                "bbox": None,
                "source": "opencv-line-heuristic",
            }
        )
    if horizontal >= 6 and vertical < 2:
        predictions.append(
            {
                "label": "stairs",
                "confidence": 0.29,
                "bbox": None,
                "source": "opencv-line-heuristic",
            }
        )
    return predictions


def _yolo_predictions(path, model_path):
    if not model_path or not os.path.exists(model_path):
        return None
    try:
        from ultralytics import YOLO
    except ImportError:
        return None
    if model_path not in _YOLO_CACHE:
        _YOLO_CACHE[model_path] = YOLO(model_path)
    model = _YOLO_CACHE[model_path]
    results = model(path, verbose=False)
    predictions = []
    for result in results:
        names = result.names
        if not result.boxes:
            continue
        for box in result.boxes:
            raw_label = names[int(box.cls)]
            label = ACCESSIBILITY_CLASSES.get(_normalise_label(raw_label))
            if not label:
                continue
            coords = [float(value) for value in box.xyxy[0].tolist()]
            predictions.append(
                {
                    "label": label,
                    "confidence": round(float(box.conf), 3),
                    "bbox": coords,
                    "source": "yolo-custom",
                }
            )
    return predictions


def analyze_image(path, model_path=None):
    image = Image.open(path)
    image = ImageOps.exif_transpose(image)
    quality = _quality_report(image)

    predictions = _yolo_predictions(path, model_path)
    method = "yolo-custom" if predictions is not None else None
    if predictions is None:
        predictions = _opencv_predictions(path, quality)
        method = "opencv-heuristic" if predictions is not None else "quality-only"
    if predictions is None:
        predictions = []

    notes = []
    if method == "quality-only":
        notes.append(
            "No trained detection model is configured. Only image quality was checked; "
            "no accessibility feature was detected."
        )
    if method == "opencv-heuristic":
        notes.append(
            "Detections come from a simple line-based OpenCV heuristic and are "
            "deliberately low confidence."
        )
    if method == "yolo-custom":
        notes.append(
            "Detections come from a custom-trained model. Always confirm on site."
        )
    if quality["is_low_light"]:
        notes.append("The image looks dark. Retake it in daylight for a clearer record.")
    if quality["is_blurry"]:
        notes.append("The image looks blurry. Hold the camera steady and retake it.")

    return {
        "method": method,
        "model_available": method == "yolo-custom",
        "requires_human_verification": True,
        "disclaimer": DISCLAIMER,
        "quality": quality,
        "predictions": predictions,
        "checklist_suggestions": CHECKLIST_SUGGESTIONS,
        "notes": notes,
    }
