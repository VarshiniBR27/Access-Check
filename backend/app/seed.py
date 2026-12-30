from datetime import timedelta

from .extensions import db
from .models import (
    AccessibleRoute,
    Admin,
    Category,
    EmergencyContact,
    EmergencyFacility,
    FacilityStatus,
    FacilityStatusHistory,
    Feature,
    FeatureObservation,
    Feedback,
    LiftDetail,
    Place,
    Report,
    ReportVerification,
    Review,
    SosRequest,
    User,
    utcnow,
)
from .scoring import recompute_place_score

ADMIN_EMAIL = "admin@accesscheck.dev"
ADMIN_PASSWORD = "Admin@12345"
DEMO_PASSWORD = "Demo@12345"

CATEGORY_DATA = [
    ("Hospital", "hospital", "Hospitals, clinics and primary health centres"),
    ("College", "college", "Colleges, universities and campuses"),
    ("Shopping Mall", "shopping-mall", "Shopping malls and retail centres"),
    ("Restaurant", "restaurant", "Restaurants, cafes and food courts"),
    ("Park", "park", "Public parks and gardens"),
    ("Railway Station", "railway-station", "Railway and metro stations"),
    ("Bus Stop", "bus-stop", "Bus stands and transit stops"),
    ("Government Office", "government-office", "Government and civic offices"),
]

FEATURE_DATA = [
    ("ramp", "Wheelchair ramp", "A continuous ramp with a safe slope at the entrance.", 12, 1),
    (
        "accessible_entrance",
        "Wheelchair-accessible entrance",
        "An entrance wide enough for a wheelchair without steps.",
        12,
        2,
    ),
    ("elevator", "Elevator or lift", "A working lift that reaches all public floors.", 12, 3),
    (
        "accessible_restroom",
        "Accessible restroom",
        "A restroom with grab bars, turning space and an accessible door.",
        12,
        4,
    ),
    ("tactile_flooring", "Tactile flooring", "Tactile paths or warning strips for blind visitors.", 8, 5),
    ("braille_signage", "Braille signboards", "Braille or tactile labels on signs and controls.", 8, 6),
    ("reserved_parking", "Reserved parking", "Designated parking close to an accessible entrance.", 8, 7),
    (
        "accessible_pathway",
        "Accessible pathway",
        "Step-free, even pathways connecting the main areas.",
        12,
        8,
    ),
    ("handrails", "Handrails", "Handrails on ramps and staircases.", 8, 9),
    (
        "wheelchair_facilities",
        "Wheelchair-friendly facilities",
        "Accessible seating, counters and service points.",
        8,
        10,
    ),
]

PLACES = [
    {
        "name": "Victoria Hospital",
        "category": "hospital",
        "address": "Fort Road, New Tharagupet",
        "city": "Bengaluru",
        "latitude": 12.9619,
        "longitude": 77.5731,
        "days": 26,
        "description": (
            "Demo record for the AccessCheck sample dataset. A large government hospital "
            "with a dedicated accessible entrance and lift access to major departments."
        ),
        "features": {
            "ramp": "present",
            "accessible_entrance": "present",
            "elevator": "present",
            "accessible_restroom": "absent",
            "tactile_flooring": "absent",
            "braille_signage": "absent",
            "reserved_parking": "present",
            "accessible_pathway": "present",
            "handrails": "present",
            "wheelchair_facilities": "present",
        },
        "reviews": [
            (0, 4, "Staff helped me find the accessible route. The visit took a little longer than expected.", 9),
            (1, 3, "Busy in the morning. Plan extra time if you need assistance at the counters.", 5),
        ],
    },
    {
        "name": "KSR Bengaluru City Junction",
        "category": "railway-station",
        "address": "Kempegowda Road, Majestic",
        "city": "Bengaluru",
        "latitude": 12.9779,
        "longitude": 77.5709,
        "days": 24,
        "description": (
            "Demo record for the AccessCheck sample dataset. The main city railway station "
            "with lift access to platforms and a tactile path along the concourse."
        ),
        "features": {
            "ramp": "present",
            "accessible_entrance": "present",
            "elevator": "present",
            "accessible_restroom": "present",
            "tactile_flooring": "present",
            "braille_signage": "absent",
            "reserved_parking": "present",
            "accessible_pathway": "present",
            "handrails": "present",
            "wheelchair_facilities": "present",
        },
        "reviews": [
            (2, 5, "Lifts were working and the concourse was easy to cross with luggage.", 12),
            (0, 4, "Clear signage near the main entrance made the visit easier to plan.", 4),
        ],
    },
    {
        "name": "Lalbagh Botanical Garden",
        "category": "park",
        "address": "Mavalli, Lalbagh Road",
        "city": "Bengaluru",
        "latitude": 12.9507,
        "longitude": 77.5848,
        "days": 21,
        "description": (
            "Demo record for the AccessCheck sample dataset. A heritage garden where some "
            "gates are step-free while several internal facilities remain inaccessible."
        ),
        "features": {
            "ramp": "present",
            "accessible_entrance": "present",
            "elevator": "absent",
            "accessible_restroom": "absent",
            "tactile_flooring": "absent",
            "braille_signage": "absent",
            "reserved_parking": "present",
            "accessible_pathway": "present",
            "handrails": "present",
            "wheelchair_facilities": "absent",
        },
        "reviews": [
            (1, 4, "The main walking route is pleasant, but some side paths are uneven.", 8),
            (2, 3, "Beautiful garden. More seating near the exit would help elderly visitors.", 3),
        ],
    },
    {
        "name": "Phoenix Marketcity",
        "category": "shopping-mall",
        "address": "Whitefield Road, Mahadevapura",
        "city": "Bengaluru",
        "latitude": 12.9959,
        "longitude": 77.6968,
        "days": 18,
        "description": (
            "Demo record for the AccessCheck sample dataset. A large mall with lifts, "
            "accessible restrooms and reserved parking near the main entrance."
        ),
        "features": {
            "ramp": "present",
            "accessible_entrance": "present",
            "elevator": "present",
            "accessible_restroom": "present",
            "tactile_flooring": "present",
            "braille_signage": "present",
            "reserved_parking": "present",
            "accessible_pathway": "present",
            "handrails": "present",
            "wheelchair_facilities": "present",
        },
        "reviews": [
            (0, 5, "Spacious lifts and wide corridors made the visit comfortable.", 6),
            (1, 4, "Reserved parking was easy to find on a weekday afternoon.", 2),
        ],
    },
    {
        "name": "Cubbon Park",
        "category": "park",
        "address": "Kasturba Road, Sampangi Rama Nagar",
        "city": "Bengaluru",
        "latitude": 12.9763,
        "longitude": 77.5929,
        "days": 15,
        "description": (
            "Demo record for the AccessCheck sample dataset. A central park with step-free "
            "main paths but limited accessible restrooms and signage."
        ),
        "features": {
            "ramp": "present",
            "accessible_entrance": "present",
            "elevator": "absent",
            "accessible_restroom": "absent",
            "tactile_flooring": "absent",
            "braille_signage": "absent",
            "reserved_parking": "present",
            "accessible_pathway": "present",
            "handrails": "present",
            "wheelchair_facilities": "absent",
        },
        "reviews": [
            (2, 4, "Quiet on weekday mornings. The main path is wide enough for a wheelchair.", 7),
            (0, 3, "Bring water and allow extra time; some paths are uneven after rain.", 2),
        ],
    },
    {
        "name": "Vidhana Soudha",
        "category": "government-office",
        "address": "Ambedkar Veedhi, Sampangi Rama Nagar",
        "city": "Bengaluru",
        "latitude": 12.9794,
        "longitude": 77.5907,
        "days": 12,
        "description": (
            "Demo record for the AccessCheck sample dataset. The state legislature building "
            "with a fully step-free public route and accessible visitor facilities."
        ),
        "features": {
            "ramp": "present",
            "accessible_entrance": "present",
            "elevator": "present",
            "accessible_restroom": "present",
            "tactile_flooring": "present",
            "braille_signage": "present",
            "reserved_parking": "present",
            "accessible_pathway": "present",
            "handrails": "present",
            "wheelchair_facilities": "present",
        },
        "reviews": [
            (1, 5, "The visitor route was clear and the staff guided us to the lift.", 5),
        ],
    },
    {
        "name": "Majestic Bus Station",
        "category": "bus-stop",
        "address": "Kempegowda Bus Station, Gandhi Nagar",
        "city": "Bengaluru",
        "latitude": 12.9767,
        "longitude": 77.5728,
        "days": 10,
        "description": (
            "Demo record for the AccessCheck sample dataset. A busy transit hub where most "
            "accessibility facilities are still missing according to verified reports."
        ),
        "features": {
            "ramp": "absent",
            "accessible_entrance": "present",
            "elevator": "absent",
            "accessible_restroom": "absent",
            "tactile_flooring": "absent",
            "braille_signage": "absent",
            "reserved_parking": "absent",
            "accessible_pathway": "present",
            "handrails": "absent",
            "wheelchair_facilities": "absent",
        },
        "reviews": [
            (2, 2, "Very crowded during peak hours and the footpaths need repair.", 6),
            (0, 2, "Allow extra time if you need assistance; the platforms are hard to cross.", 1),
        ],
    },
    {
        "name": "Manipal Hospital, Old Airport Road",
        "category": "hospital",
        "address": "98 HAL Old Airport Road, Kodihalli",
        "city": "Bengaluru",
        "latitude": 12.9582,
        "longitude": 77.6491,
        "days": 8,
        "description": (
            "Demo record for the AccessCheck sample dataset. A private hospital with "
            "accessible entrances, lifts and restrooms on the main visitor route."
        ),
        "features": {
            "ramp": "present",
            "accessible_entrance": "present",
            "elevator": "present",
            "accessible_restroom": "present",
            "tactile_flooring": "present",
            "braille_signage": "absent",
            "reserved_parking": "present",
            "accessible_pathway": "present",
            "handrails": "present",
            "wheelchair_facilities": "present",
        },
        "reviews": [
            (1, 4, "The help desk arranged a wheelchair quickly when we asked.", 3),
        ],
    },
]

PENDING_PLACE = {
    "name": "Indiranagar Metro Station",
    "category": "railway-station",
    "address": "100 Feet Road, Indiranagar",
    "city": "Bengaluru",
    "latitude": 12.9784,
    "longitude": 77.6408,
    "description": (
        "Community suggestion awaiting administrator verification. No accessibility "
        "score is published until facilities are verified on site."
    ),
}

REJECTED_PLACE = {
    "name": "Temporary Health Camp Ground",
    "category": "hospital",
    "address": "Outer Ring Road service lane",
    "city": "Bengaluru",
    "latitude": 12.9366,
    "longitude": 77.6245,
    "description": "Temporary camp recorded during a one-day event.",
    "reason": "The venue was temporary and could not be independently verified.",
}

PENDING_REPORTS = [
    (0, "Victoria Hospital", "accessible_restroom", "present", 2,
     "An accessible restroom near the OPD block appeared open and clean during my visit. Please verify."),
    (1, "Cubbon Park", "ramp", "present", 1,
     "A new ramp has been installed at the Kasturba Road gate. Photo evidence to follow."),
    (2, "Majestic Bus Station", None, None, 3,
     "The accessible path near platform 4 is broken and difficult to cross in a wheelchair."),
    (0, "Phoenix Marketcity", "tactile_flooring", "absent", 4,
     "Tactile strips near the food court seemed worn out. Could the management check this?"),
]

LIFT_DATA = {
    "Victoria Hospital": {
        "available": True, "lift_count": 3, "wheelchair_accessible": True,
        "dimensions": "1.4 m x 1.6 m", "capacity_kg": 1020, "braille_buttons": True,
        "audio_announcements": True, "emergency_alarm": True, "visual_indicators": True,
        "status": "working", "location": "Main lobby beside the OPD help desk",
        "alternative_route": "Use the ground-floor OPD corridor and the ramp near the pharmacy.",
    },
    "KSR Bengaluru City Junction": {
        "available": True, "lift_count": 4, "wheelchair_accessible": True,
        "dimensions": "1.5 m x 1.7 m", "capacity_kg": 1200, "braille_buttons": True,
        "audio_announcements": True, "emergency_alarm": True, "visual_indicators": True,
        "status": "working", "location": "Platform 1 concourse and the main footbridge",
        "alternative_route": "Ask platform staff about the dedicated wheelchair assistance point.",
    },
    "Phoenix Marketcity": {
        "available": True, "lift_count": 6, "wheelchair_accessible": True,
        "dimensions": "1.6 m x 1.8 m", "capacity_kg": 1360, "braille_buttons": True,
        "audio_announcements": True, "emergency_alarm": True, "visual_indicators": True,
        "status": "working", "location": "Central atrium and each parking level",
        "alternative_route": "Use the ground-level entrance near the reserved parking bays.",
    },
    "Vidhana Soudha": {
        "available": True, "lift_count": 2, "wheelchair_accessible": True,
        "dimensions": "1.4 m x 1.5 m", "capacity_kg": 900, "braille_buttons": True,
        "audio_announcements": True, "emergency_alarm": True, "visual_indicators": True,
        "status": "working", "location": "Public visitor entrance, east wing",
        "alternative_route": "Visitor route is step-free at ground level.",
    },
    "Manipal Hospital, Old Airport Road": {
        "available": True, "lift_count": 4, "wheelchair_accessible": True,
        "dimensions": "1.5 m x 1.7 m", "capacity_kg": 1200, "braille_buttons": True,
        "audio_announcements": True, "emergency_alarm": True, "visual_indicators": True,
        "status": "working", "location": "Main block and diagnostics wing",
        "alternative_route": "Use the ground-floor diagnostic corridor and ask the help desk.",
    },
    "Majestic Bus Station": {
        "available": True, "lift_count": 1, "wheelchair_accessible": True,
        "dimensions": "1.2 m x 1.4 m", "capacity_kg": 800, "braille_buttons": False,
        "audio_announcements": False, "emergency_alarm": True, "visual_indicators": False,
        "status": "out_of_service", "location": "Platform 4 footbridge",
        "alternative_route": "No step-free alternative is currently recorded. Ask station staff for help.",
        "notes": "Lift reported out of service. Escalators and stairs are not wheelchair routes.",
    },
    "Lalbagh Botanical Garden": {
        "available": False, "lift_count": 0, "wheelchair_accessible": False,
        "status": "unknown", "location": "No lift recorded",
        "alternative_route": "Use the step-free West Gate path; some internal paths are uneven.",
    },
    "Cubbon Park": {
        "available": False, "lift_count": 0, "wheelchair_accessible": False,
        "status": "unknown", "location": "No lift recorded",
        "alternative_route": "Use the Kasturba Road gate and the main paved loop.",
    },
}

EMERGENCY_DATA = {
    "Victoria Hospital": {
        "accessible_exits": True, "evacuation_routes_wheelchair": True, "emergency_ramps": True,
        "stair_evacuation_support": True, "visual_fire_alarms": True, "audio_fire_alarms": True,
        "emergency_call_buttons": True, "first_aid": True, "nearby_medical": True,
        "assembly_point": "Front lawn near the ambulance bay", "assistance_staff": True,
        "evac_assistance_elderly": True,
    },
    "KSR Bengaluru City Junction": {
        "accessible_exits": True, "evacuation_routes_wheelchair": True, "emergency_ramps": True,
        "stair_evacuation_support": True, "visual_fire_alarms": True, "audio_fire_alarms": True,
        "emergency_call_buttons": True, "first_aid": True, "nearby_medical": False,
        "assembly_point": "Open area outside the main entrance", "assistance_staff": True,
        "evac_assistance_elderly": True,
    },
    "Phoenix Marketcity": {
        "accessible_exits": True, "evacuation_routes_wheelchair": True, "emergency_ramps": True,
        "stair_evacuation_support": True, "visual_fire_alarms": True, "audio_fire_alarms": True,
        "emergency_call_buttons": True, "first_aid": True, "nearby_medical": False,
        "assembly_point": "North parking assembly area", "assistance_staff": True,
        "evac_assistance_elderly": True,
    },
    "Vidhana Soudha": {
        "accessible_exits": True, "evacuation_routes_wheelchair": True, "emergency_ramps": True,
        "stair_evacuation_support": True, "visual_fire_alarms": True, "audio_fire_alarms": True,
        "emergency_call_buttons": True, "first_aid": True, "nearby_medical": False,
        "assembly_point": "Visitor forecourt", "assistance_staff": True,
        "evac_assistance_elderly": True,
    },
    "Manipal Hospital, Old Airport Road": {
        "accessible_exits": True, "evacuation_routes_wheelchair": True, "emergency_ramps": True,
        "stair_evacuation_support": True, "visual_fire_alarms": True, "audio_fire_alarms": True,
        "emergency_call_buttons": True, "first_aid": True, "nearby_medical": True,
        "assembly_point": "Emergency department forecourt", "assistance_staff": True,
        "evac_assistance_elderly": True,
    },
    "Majestic Bus Station": {
        "accessible_exits": True, "evacuation_routes_wheelchair": False, "emergency_ramps": False,
        "stair_evacuation_support": True, "visual_fire_alarms": False, "audio_fire_alarms": True,
        "emergency_call_buttons": False, "first_aid": True, "nearby_medical": False,
        "assembly_point": "Main bus bay apron", "assistance_staff": False,
        "evac_assistance_elderly": False,
        "notes": "Wheelchair evacuation route is not confirmed. Do not use stairs as a wheelchair route.",
    },
    "Lalbagh Botanical Garden": {
        "accessible_exits": True, "evacuation_routes_wheelchair": False, "emergency_ramps": False,
        "stair_evacuation_support": False, "visual_fire_alarms": False, "audio_fire_alarms": False,
        "emergency_call_buttons": False, "first_aid": True, "nearby_medical": False,
        "assembly_point": "West Gate open lawn", "assistance_staff": False,
        "evac_assistance_elderly": False,
    },
    "Cubbon Park": {
        "accessible_exits": True, "evacuation_routes_wheelchair": False, "emergency_ramps": False,
        "stair_evacuation_support": False, "visual_fire_alarms": False, "audio_fire_alarms": False,
        "emergency_call_buttons": False, "first_aid": False, "nearby_medical": False,
        "assembly_point": "Main entrance lawn", "assistance_staff": False,
        "evac_assistance_elderly": False,
    },
}

CONTACT_DATA = {
    "Victoria Hospital": [
        ("Hospital Security Desk", "Security", "+91 80 2670 1150", True),
        ("Patient Assistance Cell", "Help desk", "+91 80 2670 1100", False),
    ],
    "KSR Bengaluru City Junction": [
        ("Station Master", "Railway staff", "+91 80 2235 4444", True),
        ("Wheelchair Assistance Point", "Assistance", "+91 80 2235 4455", False),
    ],
    "Phoenix Marketcity": [
        ("Mall Control Room", "Security", "+91 80 6726 6100", True),
        ("Guest Services", "Help desk", "+91 80 6726 6111", False),
    ],
    "Vidhana Soudha": [
        ("Visitor Security Office", "Security", "+91 80 2225 3333", True),
    ],
    "Manipal Hospital, Old Airport Road": [
        ("Emergency Department", "Medical", "+91 80 2502 4444", True),
        ("Patient Help Desk", "Help desk", "+91 80 2502 3333", False),
    ],
    "Majestic Bus Station": [
        ("BMTC Control Room", "Transport staff", "+91 80 2295 2525", True),
    ],
    "Lalbagh Botanical Garden": [
        ("Garden Security Gate", "Security", "+91 80 2657 0181", True),
    ],
    "Cubbon Park": [
        ("Park Security Gate", "Security", "+91 80 2286 0000", True),
    ],
}

ROUTE_DATA = {
    "Victoria Hospital": [
        ("Main entrance to OPD", "Fort Road main gate", "OPD help desk", True, False, "Ramp and wide automatic doors."),
        ("OPD to first floor", "OPD help desk", "First-floor consultation wing", True, False, "Use the main lobby lift, not the stairs."),
    ],
    "KSR Bengaluru City Junction": [
        ("Concourse to Platform 1", "Main entrance", "Platform 1", True, False, "Lift and tactile path along the concourse."),
        ("Footbridge to all platforms", "Main concourse", "Platform footbridge", True, False, "Use the lifts at both ends; ask staff for assistance."),
    ],
    "Phoenix Marketcity": [
        ("Reserved parking to atrium", "Basement reserved bays", "Central atrium", True, False, "Step-free route via the parking lift."),
        ("Atrium to food court", "Central atrium", "Food court", True, False, "Use the lifts beside the escalators."),
    ],
    "Vidhana Soudha": [
        ("Visitor entrance to help desk", "Public visitor gate", "Visitor help desk", True, False, "Level paved route with handrails."),
    ],
    "Manipal Hospital, Old Airport Road": [
        ("Main entrance to diagnostics", "Main lobby", "Diagnostics wing", True, False, "Wide corridors and lift access."),
    ],
    "Majestic Bus Station": [
        ("Main entrance to Platform 4", "Gandhi Nagar entrance", "Platform 4", False, True, "Lift is out of service and the path is obstructed. Not a verified wheelchair route."),
    ],
    "Lalbagh Botanical Garden": [
        ("West Gate to main lawn", "West Gate", "Main lawn", True, True, "Temporary obstruction reported on the inner path; use the outer loop."),
    ],
    "Cubbon Park": [
        ("Kasturba Road gate to main loop", "Kasturba Road gate", "Main paved loop", True, False, "Step-free paved route; side paths may be uneven."),
    ],
}

FACILITY_DATA = {
    "Victoria Hospital": [
        ("lift", "Main lobby lift", "available", "All three lifts checked this week.", 2),
        ("restroom", "OPD accessible restroom", "available", "Open during OPD hours.", 2),
        ("emergency_exit", "East wing emergency exit", "available", "Wheelchair accessible exit.", 5),
    ],
    "KSR Bengaluru City Junction": [
        ("lift", "Platform lifts", "available", "All platform lifts working.", 1),
        ("ramp", "Main entrance ramp", "available", "Clear and dry.", 3),
    ],
    "Phoenix Marketcity": [
        ("lift", "Atrium lifts", "available", "All lifts working.", 1),
        ("restroom", "Food court accessible restroom", "under_maintenance", "One cubicle closed for repairs.", 1),
    ],
    "Vidhana Soudha": [
        ("lift", "Visitor lift", "available", "Working.", 4),
    ],
    "Manipal Hospital, Old Airport Road": [
        ("lift", "Main block lifts", "available", "Working.", 1),
        ("emergency_exit", "Emergency department exit", "available", "Clear.", 2),
    ],
    "Majestic Bus Station": [
        ("lift", "Platform 4 lift", "out_of_service", "Reported out of service; stairs are not a wheelchair route.", 0),
        ("pathway", "Platform 4 pathway", "blocked", "Debris blocking the ramp approach.", 1),
    ],
    "Lalbagh Botanical Garden": [
        ("pathway", "Inner garden path", "blocked", "Tree fall reported; use the outer loop.", 0),
    ],
    "Cubbon Park": [
        ("restroom", "Public accessible restroom", "unavailable", "Restroom locked during the visit.", 2),
    ],
}

SOS_DATA = [
    (1, "Majestic Bus Station", "mobility", "The only lift is out of service and I cannot reach Platform 4.",
     "+91 90000 11111", "Near Platform 4 stairs", "pending", 1, None, None),
    (2, "Phoenix Marketcity", "medical", "My companion feels faint near the food court.",
     "+91 90000 22222", "Food court, level 2", "resolved", 6,
     "Mall first-aid team attended and the visitor recovered.", True),
]

FEEDBACK_DATA = [
    (1, "Victoria Hospital", "suggestion", "The accessible restroom near OPD needs clearer signage from the main corridor.",
     "pending", 2, None),
    (2, "Majestic Bus Station", "broken_lift", "Platform 4 lift is still out of service. The stairs are not usable for wheelchair users.",
     "verified", 3, "Confirmed with station staff. Lift repair is pending."),
    (0, "Cubbon Park", "blocked_ramp", "A fallen branch is blocking part of the ramp near the Kasturba Road gate.",
     "pending", 1, None),
]

ADDITIONAL_PLACES = [
    {
        "name": "Mysuru Railway Station",
        "category": "railway-station",
        "address": "Station Road, Grant Road",
        "city": "Mysuru",
        "latitude": 12.3099,
        "longitude": 76.66,
        "days": 7,
        "profile": "full",
        "description": "A step-free concourse with wheelchair-accessible platform lifts, tactile paths, braille signs and an accessible exit at the main gate.",
        "review": "The platform lift and tactile path made the transfer straightforward.",
    },
    {
        "name": "Hassan District Hospital",
        "category": "hospital",
        "address": "Bangalore Road, Hassan",
        "city": "Hassan",
        "latitude": 13.14,
        "longitude": 76.1,
        "days": 7,
        "profile": "good",
        "description": "A district hospital with a ramp at the main entrance, working lifts to the wards and an accessible restroom near the outpatient block.",
        "review": "Nursing staff pointed us to the lift and the accessible restroom without being asked.",
    },
    {
        "name": "Jayanagar 4th Block Bus Stand",
        "category": "bus-stop",
        "address": "11th Main Road, Jayanagar",
        "city": "Bengaluru",
        "latitude": 12.9253,
        "longitude": 77.5946,
        "days": 6,
        "profile": "full",
        "description": "A covered bus terminal with level boarding bays, a lift to the upper concourse, tactile paving, braille signs and an accessible restroom.",
        "review": "The lift and tactile paving made the upper concourse easy to reach.",
    },
    {
        "name": "Government Museum, Bengaluru",
        "category": "government-office",
        "address": "Kasturba Road, Sampangi Rama Nagar",
        "city": "Bengaluru",
        "latitude": 12.9719,
        "longitude": 77.592,
        "days": 6,
        "profile": "good",
        "description": "A public museum with a level entrance, wide galleries, a working lift, handrails and a restroom with turning space.",
        "review": "The galleries were easy to move through and staff helped with the lift.",
    },
    {
        "name": "Indira Gandhi Institute of Child Health",
        "category": "hospital",
        "address": "Hosur Road, Birla Institute Campus",
        "city": "Bengaluru",
        "latitude": 12.9577,
        "longitude": 77.6271,
        "days": 6,
        "profile": "good",
        "description": "A children's hospital with an accessible entrance, lifts in both blocks, reserved parking and an accessible restroom on the ground floor.",
        "review": "Reserved parking was close to the entrance and the lift was working.",
    },
    {
        "name": "St. Joseph's College of Commerce",
        "category": "college",
        "address": "Residency Road, Brigade Road",
        "city": "Bengaluru",
        "latitude": 12.97,
        "longitude": 77.611,
        "days": 5,
        "profile": "partial",
        "description": "The ground-floor classrooms and office are step-free, but upper floors and the restroom are not accessible to wheelchair users.",
        "review": "Ground-floor visits are fine; ask about upper-floor classes before travelling.",
    },
    {
        "name": "Garuda Mall",
        "category": "shopping-mall",
        "address": "Magrath Road, Ashok Nagar",
        "city": "Bengaluru",
        "latitude": 12.969,
        "longitude": 77.611,
        "days": 5,
        "profile": "good",
        "description": "A compact mall with reserved basement parking, an accessible entrance, two working lifts and an accessible restroom beside the food court.",
        "review": "The parking lift and wide corridors made a short visit easy.",
    },
    {
        "name": "Sankey Tank Park",
        "category": "park",
        "address": "Sadashivanagar, Sankey Road",
        "city": "Bengaluru",
        "latitude": 12.989,
        "longitude": 77.584,
        "days": 5,
        "profile": "partial",
        "description": "A lakeside park with a ramp and a paved loop at the north gate; the inner paths and public restroom are not step-free.",
        "review": "The north gate loop is usable, but the restroom is not accessible.",
    },
    {
        "name": "Mangaluru Central Railway Station",
        "category": "railway-station",
        "address": "Station Road, Kodialbail",
        "city": "Mangaluru",
        "latitude": 12.91,
        "longitude": 74.845,
        "days": 4,
        "profile": "partial",
        "description": "A coastal station with a ramp and tactile path at the main entrance, but no lift to the footbridge and no accessible restroom.",
        "review": "Platform changes need staff help because there is no lift.",
    },
    {
        "name": "Tumakuru City Bus Stand",
        "category": "bus-stop",
        "address": "Gandhi Nagar, Tumakuru",
        "city": "Tumakuru",
        "latitude": 13.337,
        "longitude": 77.281,
        "days": 4,
        "profile": "limited",
        "description": "A small bus stand with a level path from the road to the ticket counter; boarding platforms and restrooms are not step-free.",
        "review": "The path to the counter is flat, but the platforms need repairs.",
    },
    {
        "name": "Kuvempu University Administrative Block",
        "category": "college",
        "address": "Jnana Sahyadri, Shankaraghatta",
        "city": "Shivamogga",
        "latitude": 14.2,
        "longitude": 75.1,
        "days": 4,
        "profile": "good",
        "description": "A campus admin building with a ramp, an accessible counter, an accessible restroom and reserved parking near the main door.",
        "review": "The counter and restroom were both reachable without steps.",
    },
    {
        "name": "Davangere City Park",
        "category": "park",
        "address": "M.G. Road, Davangere",
        "city": "Davangere",
        "latitude": 14.466,
        "longitude": 75.917,
        "days": 3,
        "profile": "partial",
        "description": "A city park with a paved entrance path and handrails on the main walk, but uneven gravel paths and no accessible restroom.",
        "review": "The main walk is usable; side paths are rough after rain.",
    },
    {
        "name": "Hubballi Railway Station",
        "category": "railway-station",
        "address": "Station Road, Hubballi",
        "city": "Hubballi",
        "latitude": 15.348,
        "longitude": 75.142,
        "days": 3,
        "profile": "full",
        "description": "A divided station with step-free plazas, wheelchair lifts to every platform, tactile paving, braille signage and an accessible exit.",
        "review": "Clear braille signs and working lifts made the platform change easy.",
    },
    {
        "name": "Belagavi Civil Hospital",
        "category": "hospital",
        "address": "Hospital Road, Belagavi",
        "city": "Belagavi",
        "latitude": 15.849,
        "longitude": 74.497,
        "days": 3,
        "profile": "partial",
        "description": "The outpatient entrance has a ramp and reserved parking, but there is no lift to the wards and the restroom lacks grab bars.",
        "review": "Ground-floor clinics are reachable; upper floors need staff assistance.",
    },
    {
        "name": "IIT Madras Main Gate",
        "category": "college",
        "address": "Adyar, Chennai",
        "city": "Chennai",
        "latitude": 13.021,
        "longitude": 80.232,
        "days": 2,
        "profile": "full",
        "description": "A campus entry with a level path, braille wayfinding, an accessible visitor restroom, reserved parking and a step-free shuttle stop.",
        "review": "The visitor route and shuttle stop were clearly marked and step-free.",
    },
    {
        "name": "Chennai Central Railway Station",
        "category": "railway-station",
        "address": "Park Town, Chennai",
        "city": "Chennai",
        "latitude": 13.082,
        "longitude": 80.275,
        "days": 2,
        "profile": "good",
        "description": "A heritage station with lifts to the platforms, tactile paths along the concourse, handrails and an accessible restroom near the main hall.",
        "review": "Lifts were working and the tactile path led straight to the platform.",
    },
    {
        "name": "Apollo Hospital, Greams Road",
        "category": "hospital",
        "address": "Greams Road, Thousand Lights",
        "city": "Chennai",
        "latitude": 13.052,
        "longitude": 80.258,
        "days": 2,
        "profile": "full",
        "description": "A private hospital with a level entrance, wheelchair lifts to every floor, an accessible restroom, tactile signage and a staffed assistance desk.",
        "review": "Every department we visited was reachable and well signposted.",
    },
    {
        "name": "Phoenix Palladium",
        "category": "shopping-mall",
        "address": "Velachery Road, Guindy",
        "city": "Chennai",
        "latitude": 13.027,
        "longitude": 80.225,
        "days": 2,
        "profile": "full",
        "description": "A large mall with reserved parking, braille lift buttons, audio announcements, accessible restrooms and wheelchair-accessible emergency exits.",
        "review": "Reserved bays, lifts and restrooms were all easy to find.",
    },
    {
        "name": "Hyderabad Metro, Ameerpet Station",
        "category": "railway-station",
        "address": "Ameerpet Road, Hyderabad",
        "city": "Hyderabad",
        "latitude": 17.44,
        "longitude": 78.448,
        "days": 1,
        "profile": "good",
        "description": "An elevated metro station with street-level ramps, a wheelchair lift to the concourse, tactile strips and staff available at the gate.",
        "review": "The gate staff operated the lift and the platform edge was clearly marked.",
    },
    {
        "name": "Osmania General Hospital",
        "category": "hospital",
        "address": "Afzalgunj, Hyderabad",
        "city": "Hyderabad",
        "latitude": 17.618,
        "longitude": 78.605,
        "days": 1,
        "profile": "partial",
        "description": "The main outpatient block has a ramp and handrails, but the older wards have no lift and the restroom is not wheelchair accessible.",
        "review": "Outpatient visits are possible, but the older blocks need planning.",
    },
    {
        "name": "Pune Railway Station",
        "category": "railway-station",
        "address": "Mumbai Pune Road, Pune",
        "city": "Pune",
        "latitude": 18.531,
        "longitude": 73.886,
        "days": 1,
        "profile": "good",
        "description": "A busy station with ramps at the east entrance, working lifts to platforms, an accessible restroom and a staffed help point.",
        "review": "The east entrance ramp and platform lifts made the visit manageable.",
    },
    {
        "name": "Aga Khan Palace",
        "category": "park",
        "address": "Koregaon Park, Pune",
        "city": "Pune",
        "latitude": 18.537,
        "longitude": 73.913,
        "days": 1,
        "profile": "partial",
        "description": "A heritage garden with a step-free ticket counter and main lawn path; museum galleries and restrooms are not fully accessible.",
        "review": "The grounds are pleasant, but the indoor galleries have steps.",
    },
    {
        "name": "Noida Sector 18 Metro Station",
        "category": "railway-station",
        "address": "Sector 18, Noida",
        "city": "Noida",
        "latitude": 28.57,
        "longitude": 77.324,
        "days": 1,
        "profile": "full",
        "description": "A metro station with street-to-platform lifts, tactile paving, braille signage, audio announcements and a step-free emergency exit.",
        "review": "Lifts, braille signs and announcements all worked during my visit.",
    },
    {
        "name": "Kochi Metro, Kaloor Station",
        "category": "railway-station",
        "address": "Kaloor, Ernakulam",
        "city": "Kochi",
        "latitude": 9.996,
        "longitude": 76.28,
        "days": 1,
        "profile": "full",
        "description": "An elevated station with ramps, a wheelchair lift, tactile floor strips, audio announcements, an accessible restroom and assisted boarding.",
        "review": "Staff were waiting at the gate with a ramp for boarding.",
    },
]

FEATURE_KEYS = [code for code, _label, _description, _weight, _order in FEATURE_DATA]

PROFILE_FEATURES = {
    "full": {code: "present" for code in FEATURE_KEYS},
    "good": {
        code: "absent" if code in {"tactile_flooring", "braille_signage"} else "present"
        for code in FEATURE_KEYS
    },
    "partial": {
        code: "present"
        if code in {
            "ramp",
            "accessible_entrance",
            "reserved_parking",
            "accessible_pathway",
            "handrails",
        }
        else "absent"
        for code in FEATURE_KEYS
    },
    "limited": {
        code: "present" if code in {"accessible_entrance", "accessible_pathway"} else "absent"
        for code in FEATURE_KEYS
    },
}

PROFILE_LIFT = {
    "full": {
        "available": True,
        "lift_count": 3,
        "wheelchair_accessible": True,
        "dimensions": "1.5 m x 1.7 m",
        "capacity_kg": 1100,
        "braille_buttons": True,
        "audio_announcements": True,
        "emergency_alarm": True,
        "visual_indicators": True,
        "status": "working",
    },
    "good": {
        "available": True,
        "lift_count": 2,
        "wheelchair_accessible": True,
        "dimensions": "1.4 m x 1.6 m",
        "capacity_kg": 1000,
        "braille_buttons": False,
        "audio_announcements": True,
        "emergency_alarm": True,
        "visual_indicators": True,
        "status": "working",
    },
    "partial": {
        "available": False,
        "lift_count": 0,
        "wheelchair_accessible": False,
        "status": "unknown",
    },
    "limited": {
        "available": False,
        "lift_count": 0,
        "wheelchair_accessible": False,
        "status": "unknown",
    },
}

PROFILE_EMERGENCY = {
    "full": {
        "accessible_exits": True,
        "evacuation_routes_wheelchair": True,
        "emergency_ramps": True,
        "stair_evacuation_support": True,
        "visual_fire_alarms": True,
        "audio_fire_alarms": True,
        "emergency_call_buttons": True,
        "first_aid": True,
        "nearby_medical": False,
        "assistance_staff": True,
        "evac_assistance_elderly": True,
    },
    "good": {
        "accessible_exits": True,
        "evacuation_routes_wheelchair": True,
        "emergency_ramps": True,
        "stair_evacuation_support": True,
        "visual_fire_alarms": True,
        "audio_fire_alarms": True,
        "emergency_call_buttons": True,
        "first_aid": True,
        "nearby_medical": False,
        "assistance_staff": True,
        "evac_assistance_elderly": True,
    },
    "partial": {
        "accessible_exits": True,
        "evacuation_routes_wheelchair": False,
        "emergency_ramps": False,
        "stair_evacuation_support": True,
        "visual_fire_alarms": False,
        "audio_fire_alarms": True,
        "emergency_call_buttons": False,
        "first_aid": True,
        "nearby_medical": False,
        "assistance_staff": False,
        "evac_assistance_elderly": False,
    },
    "limited": {
        "accessible_exits": False,
        "evacuation_routes_wheelchair": False,
        "emergency_ramps": False,
        "stair_evacuation_support": False,
        "visual_fire_alarms": False,
        "audio_fire_alarms": True,
        "emergency_call_buttons": False,
        "first_aid": False,
        "nearby_medical": False,
        "assistance_staff": False,
        "evac_assistance_elderly": False,
    },
}

PROFILE_ROUTE_NOTES = {
    "full": "Level, step-free route with clear signage and staff available at the entrance.",
    "good": "Step-free route through the main entrance; some tactile wayfinding is missing.",
    "partial": "Step-free at the entrance, but internal facilities are only partly accessible.",
    "limited": "Only the entrance and main path are step-free. Check other facilities before travelling.",
}

PROFILE_FACILITY_STATUS = {
    "full": "available",
    "good": "available",
    "partial": "under_maintenance",
    "limited": "unavailable",
}

PROFILE_REVIEW_RATING = {"full": 5, "good": 4, "partial": 3, "limited": 2}

CONTACT_ROLES = {
    "hospital": "Hospital help desk",
    "college": "Campus accessibility office",
    "shopping-mall": "Mall control room",
    "restaurant": "Restaurant manager",
    "park": "Park office",
    "railway-station": "Station assistance desk",
    "bus-stop": "Transport help desk",
    "government-office": "Civic help desk",
}

for index, spec in enumerate(ADDITIONAL_PLACES, start=1):
    name = spec["name"]
    profile = spec["profile"]
    lift = dict(PROFILE_LIFT[profile])
    lift["location"] = f"Main public entrance, {spec['city']}"
    lift["alternative_route"] = PROFILE_ROUTE_NOTES[profile]
    if profile in {"partial", "limited"}:
        lift["notes"] = "Confirm current access with the venue before travelling."
    LIFT_DATA[name] = lift

    emergency = dict(PROFILE_EMERGENCY[profile])
    emergency["assembly_point"] = f"Open area outside the main entrance of {name}"
    if spec["category"] == "hospital":
        emergency["nearby_medical"] = True
    EMERGENCY_DATA[name] = emergency

    CONTACT_DATA[name] = [
        (
            f"{name[:60]} Accessibility Desk",
            CONTACT_ROLES[spec["category"]],
            f"+91 90000 {10000 + index * 31:05d}",
            True,
        )
    ]
    ROUTE_DATA[name] = [
        (
            "Main entrance to primary service point",
            "Main entrance",
            "Primary service point",
            profile in {"full", "good"},
            profile in {"partial", "limited"},
            PROFILE_ROUTE_NOTES[profile],
        )
    ]
    FACILITY_DATA[name] = [
        (
            "ramp" if profile in {"partial", "limited"} else "lift",
            "Entrance access point",
            PROFILE_FACILITY_STATUS[profile],
            PROFILE_ROUTE_NOTES[profile],
            max(1, spec["days"] - 1),
        )
    ]
    PLACES.append(
        {
            "name": name,
            "category": spec["category"],
            "address": spec["address"],
            "city": spec["city"],
            "latitude": spec["latitude"],
            "longitude": spec["longitude"],
            "days": spec["days"],
            "description": spec["description"],
            "features": dict(PROFILE_FEATURES[profile]),
            "reviews": [
                (
                    index % 3,
                    PROFILE_REVIEW_RATING[profile],
                    spec["review"],
                    max(1, spec["days"] - 2),
                )
            ],
        }
    )


def days_ago(days):
    return utcnow() - timedelta(days=days)


def seed_accessibility_extras(places, admin, community, only_missing=False):
    for name, place in places.items():
        if name in LIFT_DATA and not (only_missing and place.lift is not None):
            db.session.add(
                LiftDetail(place=place, updated_by=admin.id, **LIFT_DATA[name])
            )
        if name in EMERGENCY_DATA and not (
            only_missing and place.emergency is not None
        ):
            db.session.add(
                EmergencyFacility(
                    place=place, updated_by=admin.id, **EMERGENCY_DATA[name]
                )
            )
        if CONTACT_DATA.get(name) and not (
            only_missing and place.emergency_contacts
        ):
            for index, (contact_name, role, phone, primary) in enumerate(
                CONTACT_DATA.get(name, [])
            ):
                db.session.add(
                    EmergencyContact(
                        place=place,
                        name=contact_name,
                        role=role,
                        phone=phone,
                        is_primary=primary,
                        sort_order=index,
                    )
                )
        if ROUTE_DATA.get(name) and not (only_missing and place.routes):
            for route_name, start, end, step_free, blocked, notes in ROUTE_DATA.get(
                name, []
            ):
                db.session.add(
                    AccessibleRoute(
                        place=place,
                        name=route_name,
                        from_location=start,
                        to_location=end,
                        step_free=step_free,
                        blocked=blocked,
                        notes=notes,
                    )
                )
        if FACILITY_DATA.get(name) and not (
            only_missing and place.facility_statuses
        ):
            for facility_type, label, status, notes, days in FACILITY_DATA.get(name, []):
                row = FacilityStatus(
                    place=place,
                    facility_type=facility_type,
                    label=label,
                    status=status,
                    notes=notes,
                    updated_by=admin.id,
                    updated_at=days_ago(days),
                )
                db.session.add(row)
                db.session.flush()
                db.session.add(
                    FacilityStatusHistory(
                        place=place,
                        facility_type=facility_type,
                        status=status,
                        notes=notes,
                        changed_by=admin.id,
                        created_at=days_ago(days),
                    )
                )

    if only_missing and SosRequest.query.count() > 0:
        pass
    else:
        for (
            user_index,
            place_name,
            emergency_type,
            message,
            contact,
            location,
            status,
            days,
            note,
            handled,
        ) in SOS_DATA:
            user = community[user_index % len(community)]
            db.session.add(
                SosRequest(
                    place=places[place_name],
                    user_id=user.id,
                    emergency_type=emergency_type,
                    message=message,
                    contact_number=contact,
                    location_note=location,
                    status=status,
                    response_note=note,
                    handled_by=admin.id if handled else None,
                    handled_at=days_ago(days) if handled else None,
                    resolved_at=days_ago(days) if status == "resolved" else None,
                    created_at=days_ago(days + 1),
                    updated_at=days_ago(days),
                )
            )

    if only_missing and Feedback.query.count() > 0:
        pass
    else:
        for (
            user_index,
            place_name,
            category,
            comment,
            status,
            days,
            note,
        ) in FEEDBACK_DATA:
            user = community[user_index % len(community)]
            db.session.add(
                Feedback(
                    place=places[place_name],
                    user_id=user.id,
                    category=category,
                    comment=comment,
                    status=status,
                    reviewer_id=admin.id if status == "verified" else None,
                    verification_notes=note,
                    reviewed_at=days_ago(days - 1) if status == "verified" else None,
                    created_at=days_ago(days),
                )
            )


def backfill_accessibility_data():
    admin = User.query.filter_by(role="admin").order_by(User.id).first()
    if admin is None:
        return "No administrator found. Run the seed command first."
    names = set(LIFT_DATA) | set(EMERGENCY_DATA) | set(CONTACT_DATA) | set(ROUTE_DATA)
    places = {
        place.name: place
        for place in Place.query.filter(Place.name.in_(names)).all()
    }
    if not places:
        return "No matching demo places found. Run the seed command first."
    community = []
    for email in (
        "demo@accesscheck.dev",
        "priya@accesscheck.dev",
        "arjun@accesscheck.dev",
    ):
        user = User.query.filter_by(email=email).first()
        if user is not None:
            community.append(user)
    if not community:
        community = [admin]

    seed_accessibility_extras(places, admin, community, only_missing=True)
    db.session.flush()
    for place in Place.query.all():
        recompute_place_score(place)
    db.session.commit()
    return (
        f"Accessibility data backfilled for {len(places)} places without deleting "
        "existing records."
    )


def seed_database():
    if User.query.filter_by(email=ADMIN_EMAIL).first():
        return "Seed skipped: sample data already exists."

    categories = {}
    for name, slug, description in CATEGORY_DATA:
        category = Category(name=name, slug=slug, description=description)
        db.session.add(category)
        categories[slug] = category

    features = {}
    for code, label, description, weight, order in FEATURE_DATA:
        feature = Feature(
            code=code,
            label=label,
            description=description,
            weight=weight,
            sort_order=order,
        )
        db.session.add(feature)
        features[code] = feature
    db.session.flush()

    admin = User(name="AccessCheck Admin", email=ADMIN_EMAIL, role="admin")
    admin.set_password(ADMIN_PASSWORD)
    db.session.add(admin)
    db.session.flush()
    db.session.add(Admin(user_id=admin.id))

    community = []
    for name, email in [
        ("Demo User", "demo@accesscheck.dev"),
        ("Priya Sharma", "priya@accesscheck.dev"),
        ("Arjun Rao", "arjun@accesscheck.dev"),
    ]:
        user = User(name=name, email=email, role="user")
        user.set_password(DEMO_PASSWORD)
        db.session.add(user)
        community.append(user)
    db.session.flush()

    places = {}
    for spec in PLACES:
        place = Place(
            name=spec["name"],
            category=categories[spec["category"]],
            address=spec["address"],
            city=spec["city"],
            description=spec["description"],
            latitude=spec["latitude"],
            longitude=spec["longitude"],
            status="approved",
            source="seed",
            created_by=admin.id,
            created_at=days_ago(spec["days"]),
            updated_at=days_ago(spec["days"]),
            approved_at=days_ago(max(1, spec["days"] - 1)),
        )
        db.session.add(place)
        db.session.flush()
        places[spec["name"]] = place

        for index, (code, status) in enumerate(spec["features"].items()):
            report = Report(
                place=place,
                user=community[index % len(community)],
                feature=features[code],
                observed_status=status,
                comment=(
                    f"Sample verified observation for {features[code].label.lower()} "
                    "recorded during the AccessCheck onboarding review."
                ),
                status="approved",
                created_at=days_ago(max(1, spec["days"] - 2)),
                reviewed_at=days_ago(max(0, spec["days"] - 3)),
            )
            db.session.add(report)
            db.session.flush()
            db.session.add(
                ReportVerification(
                    report=report,
                    admin_id=admin.id,
                    decision="approved",
                    notes="Seeded verification for the demo dataset.",
                    created_at=report.reviewed_at,
                )
            )
            db.session.add(
                FeatureObservation(
                    place_id=place.id,
                    feature_id=features[code].id,
                    status=status,
                    verified=True,
                    last_report_id=report.id,
                    updated_at=report.reviewed_at,
                )
            )

        for user_index, rating, comment, days in spec["reviews"]:
            db.session.add(
                Review(
                    place=place,
                    user=community[user_index],
                    rating=rating,
                    comment=comment,
                    created_at=days_ago(days),
                )
            )

    pending = Place(
        name=PENDING_PLACE["name"],
        category=categories[PENDING_PLACE["category"]],
        address=PENDING_PLACE["address"],
        city=PENDING_PLACE["city"],
        description=PENDING_PLACE["description"],
        latitude=PENDING_PLACE["latitude"],
        longitude=PENDING_PLACE["longitude"],
        status="pending",
        source="user",
        created_by=community[0].id,
        created_at=days_ago(5),
        updated_at=days_ago(5),
    )
    db.session.add(pending)

    rejected = Place(
        name=REJECTED_PLACE["name"],
        category=categories[REJECTED_PLACE["category"]],
        address=REJECTED_PLACE["address"],
        city=REJECTED_PLACE["city"],
        description=REJECTED_PLACE["description"],
        latitude=REJECTED_PLACE["latitude"],
        longitude=REJECTED_PLACE["longitude"],
        status="rejected",
        source="user",
        rejection_reason=REJECTED_PLACE["reason"],
        created_by=community[1].id,
        created_at=days_ago(7),
        updated_at=days_ago(6),
    )
    db.session.add(rejected)

    db.session.flush()

    for user_index, place_name, code, observed, days, comment in PENDING_REPORTS:
        place = places[place_name]
        report = Report(
            place=place,
            user=community[user_index],
            feature=features[code] if code else None,
            observed_status=observed,
            comment=comment,
            status="pending",
            created_at=days_ago(days),
        )
        db.session.add(report)

    db.session.flush()
    seed_accessibility_extras(places, admin, community)
    db.session.flush()
    for place in Place.query.all():
        recompute_place_score(place)
    db.session.commit()

    return (
        "Seed complete: "
        f"{len(PLACES)} approved demo places, 1 pending suggestion, 1 rejected place, "
        f"{len(PENDING_REPORTS)} pending reports. "
        f"Admin login: {ADMIN_EMAIL} / {ADMIN_PASSWORD}. "
        f"Demo user: demo@accesscheck.dev / {DEMO_PASSWORD}."
    )
