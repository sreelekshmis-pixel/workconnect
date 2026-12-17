import os

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DATABASE_PATH = os.environ.get("WORKCONNECT_DB", os.path.join(BASE_DIR, "workconnect.db"))
SECRET_KEY = os.environ.get("WORKCONNECT_SECRET", "workconnect-dev-secret-key-2026-secure")

SKILLS_LIST = [
    "Mason",
    "Painter",
    "Electrician",
    "Plumber",
    "Carpenter",
    "Construction helper",
    "Welder",
    "Cleaning worker",
    "Other daily-wage jobs",
]

AVAILABILITY_OPTIONS = [
    "Immediate (Today)",
    "Tomorrow",
    "Within 3 Days",
    "This Week",
    "Weekends Only",
    "Unavailable",
]

# Known localities with City, PIN code, and approximate (lat, lng) coordinates
# Used for accurate distance estimation when GPS is unavailable or manual locality/PIN is selected.
LOCALITY_DIRECTORY = [
    {"locality": "Dasarahalli", "city": "Bengaluru", "pincode": "560057", "lat": 13.0428, "lng": 77.5130},
    {"locality": "Jalahalli", "city": "Bengaluru", "pincode": "560013", "lat": 13.0487, "lng": 77.5478},
    {"locality": "Peenya", "city": "Bengaluru", "pincode": "560058", "lat": 13.0285, "lng": 77.5197},
    {"locality": "Yeshwanthpur", "city": "Bengaluru", "pincode": "560022", "lat": 13.0238, "lng": 77.5529},
    {"locality": "Malleswaram", "city": "Bengaluru", "pincode": "560003", "lat": 13.0055, "lng": 77.5692},
    {"locality": "Rajajinagar", "city": "Bengaluru", "pincode": "560010", "lat": 12.9982, "lng": 77.5530},
    {"locality": "Yelahanka", "city": "Bengaluru", "pincode": "560064", "lat": 13.1007, "lng": 77.5963},
    {"locality": "Hebbal", "city": "Bengaluru", "pincode": "560024", "lat": 13.0354, "lng": 77.5988},
    {"locality": "Vijayanagar", "city": "Bengaluru", "pincode": "560040", "lat": 12.9719, "lng": 77.5327},
    {"locality": "Indiranagar", "city": "Bengaluru", "pincode": "560038", "lat": 12.9784, "lng": 77.6408},
    {"locality": "Koramangala", "city": "Bengaluru", "pincode": "560034", "lat": 12.9352, "lng": 77.6245},
    {"locality": "Jayanagar", "city": "Bengaluru", "pincode": "560011", "lat": 12.9308, "lng": 77.5838},
    {"locality": "Whitefield", "city": "Bengaluru", "pincode": "560066", "lat": 12.9698, "lng": 77.7500},
    {"locality": "Electronic City", "city": "Bengaluru", "pincode": "560100", "lat": 12.8452, "lng": 77.6602},
    {"locality": "Kengeri", "city": "Bengaluru", "pincode": "560060", "lat": 12.9177, "lng": 77.4833},
    {"locality": "BTM Layout", "city": "Bengaluru", "pincode": "560076", "lat": 12.9166, "lng": 77.6101},
    {"locality": "Vijayanagar 2nd Stage", "city": "Mysuru", "pincode": "570017", "lat": 12.3338, "lng": 76.6197},
    {"locality": "Kuvempunagar", "city": "Mysuru", "pincode": "570023", "lat": 12.2886, "lng": 76.6251},
    {"locality": "Vidyanagar", "city": "Hubballi", "pincode": "580021", "lat": 15.3647, "lng": 75.1240},
    {"locality": "Hampankatta", "city": "Mangaluru", "pincode": "575001", "lat": 12.8698, "lng": 74.8430},
]


def lookup_location_coords(city=None, locality=None, pincode=None):
    """Return (lat, lng, matched_city, matched_locality, matched_pincode) if found in directory."""
    loc_clean = (locality or "").strip().lower()
    pin_clean = (pincode or "").strip()
    city_clean = (city or "").strip().lower()

    if pin_clean:
        for entry in LOCALITY_DIRECTORY:
            if entry["pincode"] == pin_clean:
                return entry["lat"], entry["lng"], entry["city"], entry["locality"], entry["pincode"]

    if loc_clean:
        for entry in LOCALITY_DIRECTORY:
            if entry["locality"].lower() == loc_clean or loc_clean in entry["locality"].lower():
                if not city_clean or entry["city"].lower() == city_clean:
                    return entry["lat"], entry["lng"], entry["city"], entry["locality"], entry["pincode"]

    return None, None, (city or "").strip(), (locality or "").strip(), pin_clean
