import json

from .extensions import db
from .models import AccessibilityBreakdown, AccessibilityScore, Feature

HIGHLY_ACCESSIBLE = "Highly Accessible"
PARTIALLY_ACCESSIBLE = "Partially Accessible"
NOT_ACCESSIBLE = "Not Accessible"
UNVERIFIED = "Unverified"

FULLY_ACCESSIBLE = "Fully Accessible"
CLASSIFICATION_NOT_ACCESSIBLE = "Not Accessible"
CLASSIFICATION_PARTIAL = "Partially Accessible"

MOBILITY_CODES = {
    "ramp",
    "accessible_entrance",
    "elevator",
    "accessible_restroom",
    "accessible_pathway",
    "handrails",
    "wheelchair_facilities",
    "reserved_parking",
}
VISUAL_CODES = {"tactile_flooring", "braille_signage"}


def rating_for(score):
    if score is None:
        return UNVERIFIED
    if score >= 80:
        return HIGHLY_ACCESSIBLE
    if score >= 50:
        return PARTIALLY_ACCESSIBLE
    return NOT_ACCESSIBLE


def classification_for(score):
    if score is None:
        return UNVERIFIED
    if score >= 80:
        return FULLY_ACCESSIBLE
    if score >= 50:
        return CLASSIFICATION_PARTIAL
    return CLASSIFICATION_NOT_ACCESSIBLE


def _ratio(features, observations, codes):
    evaluated_weight = 0
    present_weight = 0
    for feature in features:
        if feature.code not in codes:
            continue
        observation = observations.get(feature.id)
        if observation and observation.verified:
            evaluated_weight += feature.weight
            if observation.status == "present":
                present_weight += feature.weight
    if evaluated_weight == 0:
        return None
    return round(100.0 * present_weight / evaluated_weight, 1)


def _average(values):
    present = [value for value in values if value is not None]
    if not present:
        return None
    return round(sum(present) / len(present), 1)


def _mobility_score(place, features, observations):
    base = _ratio(features, observations, MOBILITY_CODES)
    lift = place.lift
    if lift is None or base is None:
        return base
    if lift.available and lift.status in {"under_maintenance", "out_of_service"}:
        return round(max(0.0, base - 20.0), 1)
    if lift.available and lift.wheelchair_accessible:
        return round(min(100.0, base + 5.0), 1)
    return base


def _visual_score(place):
    lift = place.lift
    if lift is None:
        return None
    return _average(
        [
            100.0 if lift.audio_announcements else 0.0,
            100.0 if lift.braille_buttons else 0.0,
            100.0 if lift.visual_indicators else 0.0,
        ]
    )


def _hearing_score(place):
    emergency = place.emergency
    lift = place.lift
    signals = []
    if emergency is not None:
        signals.append(100.0 if emergency.visual_fire_alarms else 0.0)
        signals.append(100.0 if emergency.emergency_call_buttons else 0.0)
    if lift is not None:
        signals.append(100.0 if lift.visual_indicators else 0.0)
    if not signals:
        return None
    return round(sum(signals) / len(signals), 1)


def _emergency_score(place):
    emergency = place.emergency
    if emergency is None:
        return None
    values = [100.0 if getattr(emergency, flag) else 0.0 for flag in emergency.FLAGS]
    return round(sum(values) / len(values), 1)


def _critical_flags(place):
    flags = []
    emergency = place.emergency
    lift = place.lift

    if emergency is None:
        flags.append(
            "Emergency accessibility has not been surveyed. Do not assume an accessible "
            "evacuation route exists."
        )
    else:
        if not emergency.accessible_exits:
            flags.append("No wheelchair-accessible emergency exit is recorded.")
        if not emergency.evacuation_routes_wheelchair:
            flags.append("No wheelchair-friendly evacuation route is recorded.")
        if not emergency.visual_fire_alarms:
            flags.append("No visual fire alarm is recorded for Deaf or hard-of-hearing visitors.")
        if not emergency.audio_fire_alarms:
            flags.append("No audio fire alarm is recorded for blind or low-vision visitors.")

    if lift is not None:
        if lift.available and lift.status == "out_of_service":
            flags.append("The lift is out of service. Upper floors may be unreachable.")
        elif lift.available and lift.status == "under_maintenance":
            flags.append("The lift is under maintenance. Step-free access may be interrupted.")
        elif not lift.available:
            flags.append("No lift is recorded. Multi-floor buildings may not be step-free.")
        elif not lift.wheelchair_accessible:
            flags.append("The lift is not recorded as wheelchair accessible.")

    return flags


def recompute_place_score(place):
    features = Feature.query.order_by(Feature.sort_order, Feature.id).all()
    observations = {obs.feature_id: obs for obs in place.observations}

    total_weight = sum(feature.weight for feature in features)
    evaluated_weight = 0
    present_weight = 0
    verified_feature_count = 0

    for feature in features:
        observation = observations.get(feature.id)
        if observation and observation.verified:
            evaluated_weight += feature.weight
            verified_feature_count += 1
            if observation.status == "present":
                present_weight += feature.weight

    score = None
    if evaluated_weight > 0:
        score = round(100.0 * present_weight / evaluated_weight, 1)

    row = place.score
    if row is None:
        row = AccessibilityScore(place=place)
        db.session.add(row)
    row.score = score
    row.rating = rating_for(score)
    row.present_weight = present_weight
    row.evaluated_weight = evaluated_weight
    row.total_weight = total_weight
    row.verified_feature_count = verified_feature_count
    row.feature_count = len(features)

    breakdown = place.breakdown
    if breakdown is None:
        breakdown = AccessibilityBreakdown(place=place)
        db.session.add(breakdown)

    visual_ratio = _ratio(features, observations, VISUAL_CODES)
    mobility = _mobility_score(place, features, observations)
    visual = _average([visual_ratio, _visual_score(place)])
    hearing = _hearing_score(place)
    emergency = _emergency_score(place)
    flags = _critical_flags(place)

    breakdown.mobility_score = mobility
    breakdown.visual_score = visual
    breakdown.hearing_score = hearing
    breakdown.emergency_score = emergency
    breakdown.classification = classification_for(score)
    breakdown.critical_flags = json.dumps(flags)
    return row


def feature_matrix(place):
    features = Feature.query.order_by(Feature.sort_order, Feature.id).all()
    observations = {obs.feature_id: obs for obs in place.observations}
    rows = []
    for feature in features:
        observation = observations.get(feature.id)
        rows.append(
            {
                **feature.to_dict(),
                "status": observation.status if observation else "unknown",
                "verified": bool(observation and observation.verified),
                "last_report_id": observation.last_report_id if observation else None,
            }
        )
    return rows


def empty_score_payload():
    return {
        "score": None,
        "rating": UNVERIFIED,
        "present_weight": 0,
        "evaluated_weight": 0,
        "total_weight": 0,
        "verified_feature_count": 0,
        "feature_count": 0,
        "computed_at": None,
    }


def empty_breakdown_payload():
    return {
        "mobility_score": None,
        "visual_score": None,
        "hearing_score": None,
        "emergency_score": None,
        "classification": UNVERIFIED,
        "critical_flags": [],
        "computed_at": None,
    }
