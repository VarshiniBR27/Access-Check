import json

from .models import Feature, Place
from .scoring import classification_for

CRITICAL_CODES = {
    "ramp",
    "accessible_entrance",
    "elevator",
    "accessible_restroom",
    "accessible_pathway",
    "reserved_parking",
}

RECOMMENDATIONS = {
    "ramp": "Install or repair an accessible ramp at the main entrance.",
    "accessible_entrance": "Provide a step-free accessible entrance and signpost it clearly.",
    "elevator": "Maintain a working wheelchair-accessible lift for every public floor.",
    "accessible_restroom": "Provide an accessible toilet with grab rails and turning space.",
    "tactile_flooring": "Add tactile paving on approach paths and stairs.",
    "braille_signage": "Add braille and high-contrast signage at key decision points.",
    "reserved_parking": "Reserve accessible parking close to the accessible entrance.",
    "accessible_pathway": "Remove steps and obstacles from the main visitor pathway.",
    "handrails": "Install continuous handrails on ramps and stairs.",
    "wheelchair_facilities": "Provide wheelchair-friendly facilities and clear turning space.",
}


def _features():
    return Feature.query.order_by(Feature.sort_order, Feature.id).all()


def _vector(place, features):
    observations = {obs.feature_id: obs for obs in place.observations}
    vector = []
    for feature in features:
        observation = observations.get(feature.id)
        if observation is None or not observation.verified:
            vector.append(None)
        else:
            vector.append(1 if observation.status == "present" else 0)
    return vector


def _label(place):
    if place.breakdown is not None and place.breakdown.classification:
        return place.breakdown.classification
    if place.score is not None:
        return classification_for(place.score.score)
    return "Unverified"


def build_dataset():
    features = _features()
    rows = []
    labels = []
    for place in Place.query.filter_by(status="approved").all():
        vector = _vector(place, features)
        if all(value is None for value in vector):
            continue
        label = _label(place)
        if label == "Unverified":
            continue
        rows.append([-1 if value is None else value for value in vector])
        labels.append(label)
    return features, rows, labels


def training_summary():
    try:
        from sklearn.ensemble import RandomForestClassifier
        from sklearn.metrics import (
            accuracy_score,
            confusion_matrix,
            f1_score,
            precision_score,
            recall_score,
        )
        from sklearn.model_selection import train_test_split
        from sklearn.tree import DecisionTreeClassifier
    except ImportError:
        return {
            "available": False,
            "reason": "scikit-learn is not installed. Install backend/requirements-ml.txt.",
            "sample_count": 0,
        }

    features, rows, labels = build_dataset()
    sample_count = len(rows)
    label_counts = {label: labels.count(label) for label in sorted(set(labels))}
    if sample_count < 12 or len(label_counts) < 2:
        return {
            "available": False,
            "reason": (
                "Not enough verified, labelled places to train and evaluate a model. "
                "This response intentionally avoids reporting fabricated accuracy."
            ),
            "sample_count": sample_count,
            "label_counts": label_counts,
            "feature_count": len(features),
        }

    class_counts = list(label_counts.values())
    stratify = labels if min(class_counts) >= 2 else None
    test_size = 0.3 if sample_count >= 20 else 0.34
    x_train, x_test, y_train, y_test = train_test_split(
        rows, labels, test_size=test_size, random_state=42, stratify=stratify
    )

    models = {
        "random_forest": RandomForestClassifier(
            n_estimators=200, random_state=42, class_weight="balanced"
        ),
        "decision_tree": DecisionTreeClassifier(
            max_depth=5, random_state=42, class_weight="balanced"
        ),
    }
    result = {}
    for name, model in models.items():
        model.fit(x_train, y_train)
        predictions = model.predict(x_test)
        result[name] = {
            "accuracy": round(float(accuracy_score(y_test, predictions)), 3),
            "precision_macro": round(
                float(precision_score(y_test, predictions, average="macro", zero_division=0)),
                3,
            ),
            "recall_macro": round(
                float(recall_score(y_test, predictions, average="macro", zero_division=0)),
                3,
            ),
            "f1_macro": round(
                float(f1_score(y_test, predictions, average="macro", zero_division=0)),
                3,
            ),
            "confusion_matrix": confusion_matrix(
                y_test, predictions, labels=sorted(set(labels))
            ).tolist(),
        }

    return {
        "available": True,
        "sample_count": sample_count,
        "train_count": len(x_train),
        "test_count": len(x_test),
        "label_counts": label_counts,
        "features": [feature.code for feature in features],
        "labels": sorted(set(labels)),
        "models": result,
        "caveat": (
            "Metrics are measured only on the current verified database and are not "
            "real-world accuracy claims. The small sample also makes results unstable."
        ),
    }


def recommendations_for(place):
    features = _features()
    observations = {obs.feature_id: obs for obs in place.observations}
    items = []
    for feature in features:
        observation = observations.get(feature.id)
        status = observation.status if observation and observation.verified else "unknown"
        if status == "present":
            continue
        items.append(
            {
                "code": feature.code,
                "label": feature.label,
                "status": status,
                "weight": feature.weight,
                "critical": feature.code in CRITICAL_CODES,
                "recommendation": RECOMMENDATIONS.get(
                    feature.code, f"Verify and improve {feature.label.lower()}."
                ),
            }
        )

    emergency = place.emergency
    if emergency is None:
        items.append(
            {
                "code": "emergency_survey",
                "label": "Emergency accessibility survey",
                "status": "unknown",
                "weight": 0,
                "critical": True,
                "recommendation": (
                    "Survey accessible exits, evacuation routes, alarms and assistance "
                    "staff, then record them in the emergency module."
                ),
            }
        )
    else:
        emergency_checks = {
            "accessible_exits": "Record and sign a wheelchair-accessible emergency exit.",
            "evacuation_routes_wheelchair": "Publish a step-free evacuation route.",
            "emergency_ramps": "Provide an accessible emergency ramp where needed.",
            "visual_fire_alarms": "Install visual fire alarms for Deaf visitors.",
            "audio_fire_alarms": "Install audio fire alarms for blind visitors.",
            "emergency_call_buttons": "Provide reachable emergency call buttons.",
            "assistance_staff": "Assign staff to assist visitors during evacuation.",
            "evac_assistance_elderly": "Plan assistance for older visitors during evacuation.",
        }
        for flag, advice in emergency_checks.items():
            if not getattr(emergency, flag):
                items.append(
                    {
                        "code": f"emergency.{flag}",
                        "label": flag.replace("_", " ").capitalize(),
                        "status": "absent",
                        "weight": 0,
                        "critical": flag
                        in {
                            "accessible_exits",
                            "evacuation_routes_wheelchair",
                            "visual_fire_alarms",
                        },
                        "recommendation": advice,
                    }
                )

    items.sort(key=lambda item: (not item["critical"], -item["weight"]))
    return {
        "place_id": place.id,
        "place_name": place.name,
        "recommendations": items,
        "disclaimer": (
            "Recommendations are generated from recorded facility data. Unverified items "
            "are not confirmed absent; they still need an on-site check."
        ),
    }


def compare_places(place_ids):
    places = (
        Place.query.filter(Place.id.in_(place_ids), Place.status == "approved").all()
        if place_ids
        else []
    )
    rows = []
    for place in places:
        breakdown = place.breakdown.to_dict() if place.breakdown else {}
        rows.append(
            {
                "id": place.id,
                "name": place.name,
                "city": place.city,
                "score": place.score.score if place.score else None,
                "rating": place.score.rating if place.score else "Unverified",
                "classification": breakdown.get("classification"),
                "mobility_score": breakdown.get("mobility_score"),
                "visual_score": breakdown.get("visual_score"),
                "hearing_score": breakdown.get("hearing_score"),
                "emergency_score": breakdown.get("emergency_score"),
                "critical_flags": breakdown.get("critical_flags", []),
            }
        )
    rows.sort(key=lambda item: (item["score"] is None, -(item["score"] or 0)))
    return rows


def dataset_as_json():
    features, rows, labels = build_dataset()
    return json.dumps(
        {
            "features": [feature.code for feature in features],
            "rows": rows,
            "labels": labels,
        }
    )


__all__ = [
    "build_dataset",
    "compare_places",
    "dataset_as_json",
    "recommendations_for",
    "training_summary",
]
