from copy import deepcopy
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional


# Complete Namma Metro Lines (Stations in order) + Major BMTC Corridors in Bengaluru
BANGALORE_METRO_LINES: Dict[str, Dict[str, Any]] = {
    "PURPLE": {
        "id": "PURPLE",
        "name": "Namma Metro Purple Line (Challaghatta - Whitefield Kadugodi)",
        "mode": "metro",
        "color": "#9333ea",
        "operating_hours": "05:00 - 23:00",
        "published_peak_headway_min": 5,
        "observed_peak_headway_min": 6,
        "off_peak_headway_min": 10,
        "weekend_headway_min": 10,
        "step_time_min": 2.1,
        "vehicle_capacity": 950,
        "peak_load_passengers": 780,
        "on_time_performance_pct": 96.5,
        "wheelchair_spaces_per_vehicle": 8,
        "last_surveyed": "2026-10-15",
        "stops": [
            "Challaghatta", "Kengeri", "Kengeri Bus Terminal", "Pattanagere",
            "Jnanabharathi", "Rajarajeshwari Nagar", "Nayandahalli", "Mysuru Road",
            "Deepanjali Nagar", "Attiguppe", "Vijayanagar", "Hosahalli", "Magadi Road",
            "KSR City Railway Station", "Majestic (Kempegowda)", "Sir M. Visvesvaraya",
            "Vidhana Soudha", "Cubbon Park", "MG Road", "Trinity", "Halasuru",
            "Indiranagar", "Swami Vivekananda Road", "Baiyappanahalli",
            "Benniganahalli", "KR Pura", "Singayyanapalya", "Garudacharpalya",
            "Hoodi", "Seetharampalya", "Kundalahalli", "Nallurahalli",
            "Sri Sathya Sai Hospital", "Pattandur Agrahara", "Kadugodi Tree Park",
            "Hopefarm Channasandra", "Whitefield (Kadugodi)"
        ],
        "notes": "Core East-West Bengaluru metro spine; high peak crowding between Majestic, MG Road, and Indiranagar."
    },
    "GREEN": {
        "id": "GREEN",
        "name": "Namma Metro Green Line (Madavara - Silk Institute)",
        "mode": "metro",
        "color": "#16a34a",
        "operating_hours": "05:00 - 23:00",
        "published_peak_headway_min": 5,
        "observed_peak_headway_min": 6,
        "off_peak_headway_min": 10,
        "weekend_headway_min": 10,
        "step_time_min": 2.1,
        "vehicle_capacity": 950,
        "peak_load_passengers": 720,
        "on_time_performance_pct": 95.8,
        "wheelchair_spaces_per_vehicle": 8,
        "last_surveyed": "2026-10-18",
        "stops": [
            "Madavara", "Chikkabidarakallu", "Manjunathanagar", "Nagasandra",
            "Dasarahalli", "Jalahalli", "Peenya Industry", "Peenya",
            "Goraguntepalya", "Yeshwanthpur", "Sandal Soap Factory", "Mahalakshmi",
            "Rajajinagar", "Kuvempu Road", "Srirampura", "Mantri Square Sampige Road",
            "Majestic (Kempegowda)", "Chickpete", "KR Market", "National College",
            "Lalbagh", "South End Circle", "Jayanagar", "RV Road",
            "Banashankari", "JP Nagar", "Yelachenahalli", "Konanakunte Cross",
            "Doddakallasandra", "Vajarahalli", "Thalaghattapura", "Silk Institute"
        ],
        "notes": "North-South Bengaluru metro line connecting Yeshwanthpur, Majestic, KR Market, Jayanagar, and Banashankari."
    },
    "YELLOW": {
        "id": "YELLOW",
        "name": "Namma Metro Yellow Line (RV Road - Bommasandra)",
        "mode": "metro",
        "color": "#eab308",
        "operating_hours": "05:30 - 23:00",
        "published_peak_headway_min": 12,
        "observed_peak_headway_min": 15,
        "off_peak_headway_min": 20,
        "weekend_headway_min": 20,
        "step_time_min": 2.3,
        "vehicle_capacity": 900,
        "peak_load_passengers": 690,
        "on_time_performance_pct": 89.0,
        "wheelchair_spaces_per_vehicle": 8,
        "last_surveyed": "2026-11-01",
        "stops": [
            "RV Road", "Ragigudda", "Jayadeva Hospital", "BTM Layout",
            "Central Silk Board", "Bommanahalli", "Hongasandra", "Kudlu Gate",
            "Singasandra", "Hosa Road", "Beratena Agrahara", "Electronic City",
            "Infosys Foundation Konappana Agrahara", "Huskur Road",
            "Hebbagodi", "Bommasandra"
        ],
        "notes": "Connects South Bengaluru (RV Road / Jayanagar corridor) to Central Silk Board and Electronic City IT hub."
    },
}


BMTC_ROUTES: Dict[str, Dict[str, Any]] = {
    "226M": {
        "id": "226M",
        "name": "BMTC 226M (Kengeri Satellite Town - Jayanagar - Banashankari)",
        "mode": "bus",
        "color": "#0284c7",
        "operating_hours": "05:45 - 22:15",
        "published_peak_headway_min": 15,
        "observed_peak_headway_min": 24,
        "off_peak_headway_min": 30,
        "weekend_headway_min": 35,
        "step_time_min": 7.5,
        "vehicle_capacity": 60,
        "peak_load_passengers": 72,
        "on_time_performance_pct": 61.0,
        "bunching_rate_pct": 29.0,
        "wheelchair_spaces_per_vehicle": 1,
        "daily_ridership_weekday": 9400,
        "daily_ridership_weekend": 4600,
        "last_surveyed": "2026-09-22",
        "stops": [
            "Kengeri", "Kengeri Bus Terminal", "Rajarajeshwari Nagar Gate",
            "Nayandahalli", "Uttarahalli", "Padmanabhanagar",
            "Banashankari", "JP Nagar", "Jayanagar 4th Block", "Jayanagar"
        ],
        "notes": "Direct Kengeri-Jayanagar bus via Banashankari; heavy peak crowding (120%) and Mysore Rd junction delays."
    },
    "225C": {
        "id": "225C",
        "name": "BMTC 225C (Kengeri - Nayandahalli - KR Market - Majestic)",
        "mode": "bus",
        "color": "#0284c7",
        "operating_hours": "05:30 - 22:45",
        "published_peak_headway_min": 12,
        "observed_peak_headway_min": 18,
        "off_peak_headway_min": 22,
        "weekend_headway_min": 25,
        "step_time_min": 5.5,
        "vehicle_capacity": 60,
        "peak_load_passengers": 65,
        "on_time_performance_pct": 64.0,
        "bunching_rate_pct": 22.0,
        "wheelchair_spaces_per_vehicle": 1,
        "daily_ridership_weekday": 11200,
        "daily_ridership_weekend": 5800,
        "last_surveyed": "2026-10-02",
        "stops": [
            "Kengeri", "Kengeri Bus Terminal", "Rajarajeshwari Nagar",
            "Nayandahalli", "Mysuru Road", "Attiguppe", "KR Market", "Majestic (Kempegowda)"
        ],
        "notes": "Parallels Purple Line along Mysuru Road; high duplication between Kengeri and Majestic."
    },
    "215": {
        "id": "215",
        "name": "BMTC 215 / 215H (Majestic - KR Market - Jayanagar - Bannerghatta Rd)",
        "mode": "bus",
        "color": "#0284c7",
        "operating_hours": "05:30 - 23:00",
        "published_peak_headway_min": 10,
        "observed_peak_headway_min": 15,
        "off_peak_headway_min": 20,
        "weekend_headway_min": 22,
        "step_time_min": 5.0,
        "vehicle_capacity": 60,
        "peak_load_passengers": 58,
        "on_time_performance_pct": 69.0,
        "bunching_rate_pct": 18.0,
        "wheelchair_spaces_per_vehicle": 2,
        "daily_ridership_weekday": 12600,
        "daily_ridership_weekend": 6900,
        "last_surveyed": "2026-09-10",
        "stops": [
            "Majestic (Kempegowda)", "KR Market", "Lalbagh",
            "South End Circle", "Jayanagar", "Jayanagar 4th Block",
            "Jayadeva Hospital", "BTM Layout"
        ],
        "notes": "Key bus spine serving Jayanagar, Lalbagh, and Jayadeva Hospital."
    },
    "401K": {
        "id": "401K",
        "name": "BMTC 401K (Yelahanka - Yeshwanthpur - Vijayanagar - Kengeri)",
        "mode": "bus",
        "color": "#0284c7",
        "operating_hours": "05:30 - 22:00",
        "published_peak_headway_min": 15,
        "observed_peak_headway_min": 22,
        "off_peak_headway_min": 28,
        "weekend_headway_min": 30,
        "step_time_min": 6.0,
        "vehicle_capacity": 60,
        "peak_load_passengers": 56,
        "on_time_performance_pct": 67.0,
        "bunching_rate_pct": 16.0,
        "wheelchair_spaces_per_vehicle": 1,
        "daily_ridership_weekday": 8800,
        "daily_ridership_weekend": 4300,
        "last_surveyed": "2026-08-20",
        "stops": [
            "Yelahanka", "Hebbal", "Yeshwanthpur", "Rajajinagar",
            "Vijayanagar", "Nayandahalli", "Rajarajeshwari Nagar", "Kengeri"
        ],
        "notes": "North-West Outer Ring connector linking Yelahanka & Yeshwanthpur directly to Kengeri."
    },
    "500D": {
        "id": "500D",
        "name": "BMTC 500D / V-500D (Hebbal - KR Pura - Marathahalli - Central Silk Board)",
        "mode": "bus",
        "color": "#0284c7",
        "operating_hours": "05:00 - 23:30",
        "published_peak_headway_min": 6,
        "observed_peak_headway_min": 11,
        "off_peak_headway_min": 15,
        "weekend_headway_min": 15,
        "step_time_min": 7.5,
        "vehicle_capacity": 75,
        "peak_load_passengers": 86,
        "on_time_performance_pct": 54.0,
        "bunching_rate_pct": 38.0,
        "wheelchair_spaces_per_vehicle": 2,
        "daily_ridership_weekday": 34000,
        "daily_ridership_weekend": 16500,
        "last_surveyed": "2026-11-02",
        "stops": [
            "Hebbal", "Nagawara", "Kalyan Nagar", "KR Pura",
            "Mahadevapura", "Marathahalli", "Bellandur", "HSR Layout", "Central Silk Board"
        ],
        "notes": "Busiest IT Outer Ring Road bus corridor; severe peak crowding (115%) and ORR bus-lane congestion."
    },
    "500CA": {
        "id": "500CA",
        "name": "BMTC 500CA (Banashankari - Jayanagar - Silk Board - KR Pura)",
        "mode": "bus",
        "color": "#0284c7",
        "operating_hours": "05:30 - 22:30",
        "published_peak_headway_min": 12,
        "observed_peak_headway_min": 18,
        "off_peak_headway_min": 25,
        "weekend_headway_min": 25,
        "step_time_min": 6.0,
        "vehicle_capacity": 70,
        "peak_load_passengers": 68,
        "on_time_performance_pct": 60.0,
        "bunching_rate_pct": 25.0,
        "wheelchair_spaces_per_vehicle": 2,
        "daily_ridership_weekday": 15800,
        "daily_ridership_weekend": 8200,
        "last_surveyed": "2026-10-12",
        "stops": [
            "Banashankari", "JP Nagar", "Jayanagar", "BTM Layout",
            "Central Silk Board", "HSR Layout", "Marathahalli", "KR Pura"
        ],
        "notes": "Connects South Bengaluru (Banashankari/Jayanagar) to Silk Board & East Bengaluru IT belt."
    },
    "335E": {
        "id": "335E",
        "name": "BMTC V-335E / 335E (Majestic - MG Road - Indiranagar - Whitefield)",
        "mode": "bus",
        "color": "#0284c7",
        "operating_hours": "05:00 - 23:30",
        "published_peak_headway_min": 8,
        "observed_peak_headway_min": 13,
        "off_peak_headway_min": 18,
        "weekend_headway_min": 20,
        "step_time_min": 5.5,
        "vehicle_capacity": 70,
        "peak_load_passengers": 62,
        "on_time_performance_pct": 66.0,
        "bunching_rate_pct": 21.0,
        "wheelchair_spaces_per_vehicle": 2,
        "daily_ridership_weekday": 21500,
        "daily_ridership_weekend": 11800,
        "last_surveyed": "2026-10-25",
        "stops": [
            "Majestic (Kempegowda)", "Shivajinagar", "MG Road", "Indiranagar",
            "HAL", "Marathahalli", "Kundalahalli", "Hoodi", "Whitefield (Kadugodi)"
        ],
        "notes": "Classic Volvo Vajra East-Central corridor; complements Purple Line via HAL & Marathahalli."
    },
    "G4": {
        "id": "G4",
        "name": "BMTC G-4 (MG Road / Brigade Rd - Jayanagar - Bannerghatta)",
        "mode": "bus",
        "color": "#0284c7",
        "operating_hours": "06:00 - 22:30",
        "published_peak_headway_min": 12,
        "observed_peak_headway_min": 16,
        "off_peak_headway_min": 22,
        "weekend_headway_min": 25,
        "step_time_min": 5.0,
        "vehicle_capacity": 60,
        "peak_load_passengers": 50,
        "on_time_performance_pct": 72.0,
        "bunching_rate_pct": 14.0,
        "wheelchair_spaces_per_vehicle": 2,
        "daily_ridership_weekday": 9100,
        "daily_ridership_weekend": 5400,
        "last_surveyed": "2023-08-14",
        "stops": [
            "MG Road", "Richmond Circle", "Wilson Garden", "Nimhans",
            "Jayanagar", "Jayanagar 4th Block", "Jayadeva Hospital", "Bannerghatta"
        ],
        "notes": "Direct hospital/central access serving NIMHANS, Jayanagar, and Jayadeva Hospital (2023 survey needs update)."
    },
    "MF2": {
        "id": "MF2",
        "name": "BMTC MF-2 Metro Feeder (Kengeri Metro - RR Nagar - Uttarahalli - Banashankari)",
        "mode": "bus",
        "color": "#0d9488",
        "operating_hours": "06:00 - 22:00",
        "published_peak_headway_min": 15,
        "observed_peak_headway_min": 20,
        "off_peak_headway_min": 25,
        "weekend_headway_min": 30,
        "step_time_min": 8.0,
        "vehicle_capacity": 40,
        "peak_load_passengers": 36,
        "on_time_performance_pct": 78.0,
        "bunching_rate_pct": 10.0,
        "wheelchair_spaces_per_vehicle": 2,
        "daily_ridership_weekday": 4300,
        "daily_ridership_weekend": 2200,
        "last_surveyed": "2026-10-08",
        "stops": [
            "Kengeri", "Kengeri Bus Terminal", "Rajarajeshwari Nagar",
            "Uttarahalli", "Banashankari", "RV Road", "Jayanagar"
        ],
        "notes": "Accessible low-floor Metro Feeder bridging Kengeri (Purple Line) and Banashankari/Jayanagar (Green Line)."
    },
    "201R": {
        "id": "201R",
        "name": "BMTC 201R (Banashankari - Jayanagar - Koramangala - Indiranagar - Domlur)",
        "mode": "bus",
        "color": "#0284c7",
        "operating_hours": "05:45 - 22:30",
        "published_peak_headway_min": 12,
        "observed_peak_headway_min": 17,
        "off_peak_headway_min": 22,
        "weekend_headway_min": 25,
        "step_time_min": 5.5,
        "vehicle_capacity": 60,
        "peak_load_passengers": 57,
        "on_time_performance_pct": 68.0,
        "bunching_rate_pct": 17.0,
        "wheelchair_spaces_per_vehicle": 2,
        "daily_ridership_weekday": 10500,
        "daily_ridership_weekend": 5100,
        "last_surveyed": "2026-09-30",
        "stops": [
            "Banashankari", "Jayanagar", "Jayanagar 4th Block", "BTM Layout",
            "Koramangala", "Domlur", "Indiranagar"
        ],
        "notes": "Popular Inner Ring cross-town bus linking Green Line (Jayanagar) to Purple Line (Indiranagar)."
    },
    "KIA7A": {
        "id": "KIA7A",
        "name": "BMTC Vayu Vajra KIA-7A / KIA-4 (Jayanagar / Majestic - Hebbal - Kempegowda Airport)",
        "mode": "bus",
        "color": "#0369a1",
        "operating_hours": "00:00 - 23:59",
        "published_peak_headway_min": 20,
        "observed_peak_headway_min": 22,
        "off_peak_headway_min": 30,
        "weekend_headway_min": 25,
        "step_time_min": 7.5,
        "vehicle_capacity": 50,
        "peak_load_passengers": 41,
        "on_time_performance_pct": 88.0,
        "bunching_rate_pct": 5.0,
        "wheelchair_spaces_per_vehicle": 2,
        "daily_ridership_weekday": 6200,
        "daily_ridership_weekend": 6800,
        "last_surveyed": "2026-11-05",
        "stops": [
            "Banashankari", "Jayanagar", "Jayanagar 4th Block", "Majestic (Kempegowda)",
            "Yeshwanthpur", "Hebbal", "Yelahanka", "Kempegowda International Airport"
        ],
        "notes": "24/7 Airport AC Vayu Vajra service with luggage racks and step-free boarding."
    },
    "356CW": {
        "id": "356CW",
        "name": "BMTC 356CW (KR Market - Silk Board - Electronic City - Bommasandra)",
        "mode": "bus",
        "color": "#0284c7",
        "operating_hours": "05:30 - 22:30",
        "published_peak_headway_min": 10,
        "observed_peak_headway_min": 15,
        "off_peak_headway_min": 20,
        "weekend_headway_min": 22,
        "step_time_min": 6.0,
        "vehicle_capacity": 65,
        "peak_load_passengers": 69,
        "on_time_performance_pct": 63.0,
        "bunching_rate_pct": 24.0,
        "wheelchair_spaces_per_vehicle": 1,
        "daily_ridership_weekday": 13400,
        "daily_ridership_weekend": None,  # Intentional APC gap
        "last_surveyed": "2026-09-18",
        "stops": [
            "KR Market", "Lalbagh", "BTM Layout", "Central Silk Board",
            "Bommanahalli", "Electronic City", "Bommasandra"
        ],
        "notes": "Hosur Road industrial & IT corridor; weekend APC counter offline."
    },
}


KARNATAKA_REGIONAL_ROUTES: Dict[str, Dict[str, Any]] = {
    "KSRTC-MYS": {
        "id": "KSRTC-MYS",
        "name": "KSRTC Airavat / Non-Stop Express (Bengaluru - Kengeri - Mandya - Mysuru)",
        "mode": "bus",
        "agency": "KSRTC",
        "color": "#ea580c",
        "operating_hours": "00:00 - 23:59",
        "published_peak_headway_min": 10,
        "observed_peak_headway_min": 12,
        "off_peak_headway_min": 15,
        "weekend_headway_min": 10,
        "step_time_min": 24.0,
        "vehicle_capacity": 50,
        "peak_load_passengers": 46,
        "on_time_performance_pct": 86.0,
        "wheelchair_spaces_per_vehicle": 1,
        "daily_ridership_weekday": 48000,
        "daily_ridership_weekend": 56000,
        "last_surveyed": "2026-10-20",
        "stops": [
            "Majestic (Kempegowda)", "Kengeri", "Ramanagara", "Channapatna",
            "Maddur", "Mandya", "Mysuru"
        ],
        "notes": "High-frequency Bengaluru–Mysuru Expressway KSRTC corridor connecting Kengeri Metro directly to Mysuru."
    },
    "KSRTC-MYS-MDK": {
        "id": "KSRTC-MYS-MDK",
        "name": "KSRTC Rajahamsa / Airavat (Mysuru - Madikeri - Mangaluru)",
        "mode": "bus",
        "agency": "KSRTC",
        "color": "#ea580c",
        "operating_hours": "05:00 - 23:30",
        "published_peak_headway_min": 25,
        "observed_peak_headway_min": 30,
        "off_peak_headway_min": 40,
        "weekend_headway_min": 30,
        "step_time_min": 55.0,
        "vehicle_capacity": 45,
        "peak_load_passengers": 41,
        "on_time_performance_pct": 81.0,
        "wheelchair_spaces_per_vehicle": 1,
        "daily_ridership_weekday": 9200,
        "daily_ridership_weekend": 12500,
        "last_surveyed": "2026-09-28",
        "stops": ["Mysuru", "Hunsur", "Kushalnagar", "Madikeri", "Puttur", "Mangaluru"],
        "notes": "Southern Ghat corridor linking Mysuru, Kodagu (Madikeri), and Coastal Mangaluru via NH-275."
    },
    "KSRTC-MNG": {
        "id": "KSRTC-MNG",
        "name": "KSRTC Airavat / Ambari (Bengaluru - Hassan - Mangaluru - Udupi - Karwar)",
        "mode": "bus",
        "agency": "KSRTC",
        "color": "#ea580c",
        "operating_hours": "05:30 - 23:45",
        "published_peak_headway_min": 20,
        "observed_peak_headway_min": 25,
        "off_peak_headway_min": 35,
        "weekend_headway_min": 20,
        "step_time_min": 52.0,
        "vehicle_capacity": 45,
        "peak_load_passengers": 43,
        "on_time_performance_pct": 80.0,
        "wheelchair_spaces_per_vehicle": 1,
        "daily_ridership_weekday": 16500,
        "daily_ridership_weekend": 21000,
        "last_surveyed": "2026-10-10",
        "stops": [
            "Majestic (Kempegowda)", "Yeshwanthpur", "Kunigal", "Hassan",
            "Sakleshpur", "Mangaluru", "Udupi", "Kundapura", "Bhatkal", "Karwar"
        ],
        "notes": "Primary West-Coast Karnataka link via Shiradi Ghat connecting Bengaluru & Hassan to Mangaluru, Udupi & Karwar."
    },
    "KSRTC-SMG": {
        "id": "KSRTC-SMG",
        "name": "KSRTC Karnataka Sarige / Express (Bengaluru - Tumakuru - Arsikere - Shivamogga - Sagar)",
        "mode": "bus",
        "agency": "KSRTC",
        "color": "#ea580c",
        "operating_hours": "04:30 - 23:30",
        "published_peak_headway_min": 20,
        "observed_peak_headway_min": 25,
        "off_peak_headway_min": 35,
        "weekend_headway_min": 25,
        "step_time_min": 42.0,
        "vehicle_capacity": 55,
        "peak_load_passengers": 50,
        "on_time_performance_pct": 82.0,
        "wheelchair_spaces_per_vehicle": 1,
        "daily_ridership_weekday": 14200,
        "daily_ridership_weekend": 16000,
        "last_surveyed": "2026-09-14",
        "stops": [
            "Majestic (Kempegowda)", "Yeshwanthpur", "Tumakuru", "Tiptur",
            "Arsikere", "Chikkamagaluru", "Bhadravati", "Shivamogga", "Sagar"
        ],
        "notes": "Malnad corridor connecting Bengaluru & Tumakuru to Chikkamagaluru, Shivamogga, and Sagar."
    },
    "NWKRTC-HBL": {
        "id": "NWKRTC-HBL",
        "name": "KSRTC / NWKRTC NH-48 Spine (Bengaluru - Tumakuru - Chitradurga - Davanagere - Hubballi - Belagavi)",
        "mode": "bus",
        "agency": "NWKRTC / KSRTC",
        "color": "#d97706",
        "operating_hours": "00:00 - 23:59",
        "published_peak_headway_min": 15,
        "observed_peak_headway_min": 18,
        "off_peak_headway_min": 25,
        "weekend_headway_min": 15,
        "step_time_min": 48.0,
        "vehicle_capacity": 50,
        "peak_load_passengers": 47,
        "on_time_performance_pct": 84.0,
        "wheelchair_spaces_per_vehicle": 1,
        "daily_ridership_weekday": 31000,
        "daily_ridership_weekend": 35000,
        "last_surveyed": "2026-10-22",
        "stops": [
            "Majestic (Kempegowda)", "Yeshwanthpur", "Tumakuru", "Chitradurga",
            "Davanagere", "Haveri", "Hubballi", "Dharwad", "Belagavi"
        ],
        "notes": "North-West Karnataka NH-48 express backbone linking Central & North Karnataka to Bengaluru."
    },
    "CHIGARI-BRTS": {
        "id": "CHIGARI-BRTS",
        "name": "Hubballi–Dharwad Chigari BRTS (Hubballi CBT - Vidyanagar - Navanagar - Dharwad CBT)",
        "mode": "bus",
        "agency": "HDBRTS / NWKRTC",
        "color": "#0d9488",
        "operating_hours": "05:30 - 22:30",
        "published_peak_headway_min": 4,
        "observed_peak_headway_min": 5,
        "off_peak_headway_min": 8,
        "weekend_headway_min": 8,
        "step_time_min": 8.0,
        "vehicle_capacity": 85,
        "peak_load_passengers": 72,
        "on_time_performance_pct": 93.0,
        "wheelchair_spaces_per_vehicle": 2,
        "daily_ridership_weekday": 95000,
        "daily_ridership_weekend": 68000,
        "last_surveyed": "2026-10-30",
        "stops": [
            "Hubballi", "Unkal Lake", "Navanagar", "SDM Medical", "Dharwad"
        ],
        "notes": "Dedicated 22.25 km segregated Chigari BRTS lane with high-platform step-free stations and AC buses."
    },
    "NWKRTC-BGK": {
        "id": "NWKRTC-BGK",
        "name": "NWKRTC Express (Hubballi - Gadag - Bagalkot - Vijayapura)",
        "mode": "bus",
        "agency": "NWKRTC",
        "color": "#d97706",
        "operating_hours": "05:00 - 22:30",
        "published_peak_headway_min": 20,
        "observed_peak_headway_min": 25,
        "off_peak_headway_min": 30,
        "weekend_headway_min": 25,
        "step_time_min": 48.0,
        "vehicle_capacity": 55,
        "peak_load_passengers": 49,
        "on_time_performance_pct": 80.0,
        "wheelchair_spaces_per_vehicle": 1,
        "daily_ridership_weekday": 14800,
        "daily_ridership_weekend": 15200,
        "last_surveyed": "2026-09-12",
        "stops": ["Hubballi", "Gadag", "Bagalkot", "Vijayapura"],
        "notes": "Links Hubballi twin-city hub to Gadag, Bagalkot, and Vijayapura."
    },
    "KKRTC-KLB": {
        "id": "KKRTC-KLB",
        "name": "KKRTC Kalyana Ratha / Express (Bengaluru - Anantapur/Bellary - Raichur - Yadgir - Kalaburagi - Bidar)",
        "mode": "bus",
        "agency": "KKRTC",
        "color": "#be123c",
        "operating_hours": "05:00 - 23:59",
        "published_peak_headway_min": 25,
        "observed_peak_headway_min": 30,
        "off_peak_headway_min": 45,
        "weekend_headway_min": 30,
        "step_time_min": 58.0,
        "vehicle_capacity": 50,
        "peak_load_passengers": 44,
        "on_time_performance_pct": 79.0,
        "wheelchair_spaces_per_vehicle": 1,
        "daily_ridership_weekday": 19500,
        "daily_ridership_weekend": 21500,
        "last_surveyed": "2026-10-05",
        "stops": [
            "Majestic (Kempegowda)", "Chikkaballapur", "Ballari", "Hospete",
            "Koppal", "Raichur", "Yadgir", "Kalaburagi", "Bidar"
        ],
        "notes": "Kalyana-Karnataka corridor linking Bengaluru to Ballari, Hospete, Raichur, Kalaburagi, and Bidar."
    },
    "KSRTC-KLR": {
        "id": "KSRTC-KLR",
        "name": "KSRTC East Express (Bengaluru - KR Pura - Hoskote - Kolar - Mulbagal)",
        "mode": "bus",
        "agency": "KSRTC",
        "color": "#ea580c",
        "operating_hours": "05:00 - 22:30",
        "published_peak_headway_min": 12,
        "observed_peak_headway_min": 15,
        "off_peak_headway_min": 20,
        "weekend_headway_min": 15,
        "step_time_min": 26.0,
        "vehicle_capacity": 55,
        "peak_load_passengers": 52,
        "on_time_performance_pct": 83.0,
        "wheelchair_spaces_per_vehicle": 1,
        "daily_ridership_weekday": 18000,
        "daily_ridership_weekend": 16200,
        "last_surveyed": "2026-10-16",
        "stops": ["Majestic (Kempegowda)", "KR Pura", "Hoskote", "Kolar", "Mulbagal"],
        "notes": "Connects Purple Line Metro at KR Pura directly to Hoskote and Kolar."
    },
    "MYSURU-CITY": {
        "id": "MYSURU-CITY",
        "name": "KSRTC Mysuru City Bus Loop (Mysuru CBS - Palace - Infosys - Chamundi Foothills)",
        "mode": "bus",
        "agency": "KSRTC Mysuru",
        "color": "#0284c7",
        "operating_hours": "06:00 - 22:00",
        "published_peak_headway_min": 10,
        "observed_peak_headway_min": 12,
        "off_peak_headway_min": 18,
        "weekend_headway_min": 15,
        "step_time_min": 10.0,
        "vehicle_capacity": 50,
        "peak_load_passengers": 38,
        "on_time_performance_pct": 87.0,
        "wheelchair_spaces_per_vehicle": 2,
        "daily_ridership_weekday": 26000,
        "daily_ridership_weekend": 29000,
        "last_surveyed": "2026-10-12",
        "stops": ["Mysuru", "Mysuru Palace", "Hinkal / Infosys Mysuru", "Chamundi Hill Foot"],
        "notes": "High-frequency urban city service inside Mysuru connecting KSRTC Central Bus Stand to Palace & IT campus."
    },
}


# Build stop metadata automatically from all metro & bus stops plus key equity/accessibility metadata
_SPECIAL_STOPS: Dict[str, Dict[str, Any]] = {
    "Kengeri": {
        "neighborhood": "Kengeri / West Bengaluru",
        "type": "bus_metro_interchange",
        "step_free_access": True,
        "equity_priority": True,
        "older_adult_share_pct": 18,
        "major_destinations": ["Kengeri Metro Station", "Kengeri Bus Terminal", "Rajarajeshwari Medical College"],
    },
    "Jayanagar": {
        "neighborhood": "Jayanagar / South Bengaluru",
        "type": "bus_metro_interchange",
        "step_free_access": True,
        "equity_priority": False,
        "older_adult_share_pct": 29,
        "major_destinations": ["Jayanagar 4th Block Shopping Complex", "Jayanagar General Hospital", "RV Teachers College"],
    },
    "Majestic (Kempegowda)": {
        "neighborhood": "Central Bengaluru (Majestic)",
        "type": "metro_rail_bus_hub",
        "step_free_access": True,
        "equity_priority": True,
        "older_adult_share_pct": 17,
        "major_destinations": ["KSR Bengaluru City Railway Station", "Kempegowda Bus Station (KBS)", "Purple-Green Metro Interchange"],
    },
    "RV Road": {
        "neighborhood": "Jayanagar South",
        "type": "metro_interchange",
        "step_free_access": True,
        "equity_priority": False,
        "older_adult_share_pct": 25,
        "major_destinations": ["Green-Yellow Line Interchange", "Aster RV Hospital"],
    },
    "KR Market": {
        "neighborhood": "Old Bengaluru Market",
        "type": "bus_metro_interchange",
        "step_free_access": False,
        "equity_priority": True,
        "older_adult_share_pct": 22,
        "major_destinations": ["KR Market Wholesale Hub", "Victoria Hospital", "Town Hall"],
    },
    "Central Silk Board": {
        "neighborhood": "South-East Hub",
        "type": "bus_metro_interchange",
        "step_free_access": True,
        "equity_priority": False,
        "older_adult_share_pct": 11,
        "major_destinations": ["ORR Junction", "HSR Layout", "Electronic City Highway"],
    },
    "Whitefield (Kadugodi)": {
        "neighborhood": "East Bengaluru IT Belt",
        "type": "bus_metro_interchange",
        "step_free_access": True,
        "equity_priority": False,
        "older_adult_share_pct": 10,
        "major_destinations": ["ITPL", "Whitefield Railway Station"],
    },
    "Jayadeva Hospital": {
        "neighborhood": "BTM / Jayanagar East",
        "type": "bus_metro_interchange",
        "step_free_access": True,
        "equity_priority": True,
        "older_adult_share_pct": 31,
        "major_destinations": ["Sri Jayadeva Institute of Cardiovascular Sciences", "IIM Bangalore (nearby)"],
    },
    "Kempegowda International Airport": {
        "neighborhood": "Devanahalli",
        "type": "airport_bus_terminal",
        "step_free_access": True,
        "equity_priority": False,
        "older_adult_share_pct": 12,
        "major_destinations": ["BLR Terminal 1 & Terminal 2"],
    },
}


def _build_stops_dict(routes: Dict[str, Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    stops: Dict[str, Dict[str, Any]] = {}
    for route in routes.values():
        for stop_name in route.get("stops", []):
            if stop_name not in stops:
                meta = _SPECIAL_STOPS.get(stop_name, {})
                stops[stop_name] = {
                    "id": stop_name,
                    "name": stop_name,
                    "neighborhood": meta.get("neighborhood", "Bengaluru"),
                    "type": meta.get("type", "metro_or_bus_stop"),
                    "step_free_access": meta.get("step_free_access", True),
                    "equity_priority": meta.get("equity_priority", False),
                    "older_adult_share_pct": meta.get("older_adult_share_pct", 16),
                    "major_destinations": meta.get("major_destinations", []),
                    "routes": [],
                }
            if route["id"] not in stops[stop_name]["routes"]:
                stops[stop_name]["routes"].append(route["id"])
    return stops


_ALL_DEFAULT_ROUTES: Dict[str, Dict[str, Any]] = {**BANGALORE_METRO_LINES, **BMTC_ROUTES, **KARNATAKA_REGIONAL_ROUTES}

DEFAULT_TRANSIT_NETWORK: Dict[str, Any] = {
    "network_name": "Karnataka Integrated Namma Metro, BMTC, KSRTC, NWKRTC, KKRTC & Chigari BRTS",
    "city": "Karnataka (Bengaluru, Mysuru, Mangaluru, Hubballi-Dharwad, Belagavi, Kalaburagi)",
    "data_as_of": "2026-11-15",
    "fleet_and_costs": {
        "bus_operating_cost_per_hour_usd": 42.0,
        "ac_bus_operating_cost_per_hour_usd": 58.0,
        "metro_train_operating_cost_per_hour_usd": 290.0,
        "available_spare_standard_buses": 14,
        "available_spare_ac_buses": 6,
        "driver_hours_available_daily": 96,
        "standard_bus_capacity": 60,
        "metro_train_capacity": 950,
    },
    "routes": _ALL_DEFAULT_ROUTES,
    "stops": _build_stops_dict(_ALL_DEFAULT_ROUTES),
    "transfers": [
        {
            "id": "TRF_MAJESTIC_PURPLE_GREEN",
            "location_stop_id": "Majestic (Kempegowda)",
            "location_name": "Nadaprabhu Kempegowda Station, Majestic",
            "from_route": "PURPLE",
            "to_route": "GREEN",
            "daily_transfer_passengers": 68000,
            "walk_time_min": 4.0,
            "step_free_walk_time_min": 5.5,
            "scheduled_connection_wait_min": 4.5,
            "observed_avg_wait_min": 6.0,
            "missed_connection_rate_pct": 8.0,
            "step_free_transfer": True,
        },
        {
            "id": "TRF_RVROAD_GREEN_YELLOW",
            "location_stop_id": "RV Road",
            "location_name": "Rashtreeya Vidyalaya Road Interchange",
            "from_route": "GREEN",
            "to_route": "YELLOW",
            "daily_transfer_passengers": 24000,
            "walk_time_min": 3.5,
            "step_free_walk_time_min": 5.0,
            "scheduled_connection_wait_min": 5.0,
            "observed_avg_wait_min": 9.5,
            "missed_connection_rate_pct": 22.0,
            "step_free_transfer": True,
        },
        {
            "id": "TRF_KRMARKET_GREEN_225C",
            "location_stop_id": "KR Market",
            "location_name": "KR Market Bus-Metro Interchange",
            "from_route": "225C",
            "to_route": "GREEN",
            "daily_transfer_passengers": 14500,
            "walk_time_min": 4.5,
            "step_free_walk_time_min": None,
            "scheduled_connection_wait_min": 2.0,
            "observed_avg_wait_min": 11.0,
            "missed_connection_rate_pct": 48.0,
            "step_free_transfer": False,
        },
    ],
    "disruptions": [
        {
            "id": "DIS_ORR_METRO_WORK",
            "title": "ORR Blue Line Construction & Marathahalli Lane Restrictions",
            "affected_routes": ["500D", "500CA", "335E"],
            "affected_stops": ["KR Pura", "Marathahalli", "Central Silk Board"],
            "window": "Daily Peak Hours 08:00 - 11:30 & 17:30 - 21:00",
            "severity": "high",
            "impact": "Adds 12-18 min delay to 500D/500CA buses on Outer Ring Road; bus bunching rate up to 38%.",
        },
        {
            "id": "DIS_MYSURU_RD_WORK",
            "title": "Mysuru Road Flyover & Nayandahalli Junction Bottleneck",
            "affected_routes": ["226M", "225C", "401K"],
            "affected_stops": ["Nayandahalli", "Rajarajeshwari Nagar"],
            "window": "Weekdays 08:30 - 11:00 & 17:30 - 20:30",
            "severity": "medium",
            "impact": "Slows Kengeri-Jayanagar 226M buses by 10-15 min; Purple + Green Metro at Majestic remains faster.",
        },
    ],
    "data_quality_notes": [
        "BMTC 226M published peak headway is 15 min, contradicting GPS log showing 24 min observed headway.",
        "BMTC 356CW weekend passenger counts are missing (APC sensor offline).",
        "BMTC G-4 (Jayanagar - MG Road) passenger survey dates from 2023-08-14 and requires refresh.",
        "KR Market bus-to-metro surface crossing lacks tactile/step-free direct ramp alignment.",
    ],
}


def resolve_stop_name(query: str, stops: Dict[str, Any]) -> Optional[str]:
    """Fuzzy-match a user stop/area name to a canonical Bengaluru stop name."""
    if not query:
        return None
    q = query.strip().lower()
    aliases = {
        "majestic": "Majestic (Kempegowda)",
        "kempegowda": "Majestic (Kempegowda)",
        "kbs": "Majestic (Kempegowda)",
        "silk board": "Central Silk Board",
        "whitefield": "Whitefield (Kadugodi)",
        "kadugodi": "Whitefield (Kadugodi)",
        "airport": "Kempegowda International Airport",
        "kia": "Kempegowda International Airport",
        "blr": "Kempegowda International Airport",
        "rr nagar": "Rajarajeshwari Nagar",
        "kr market": "KR Market",
        "kr puram": "KR Pura",
        "kr pura": "KR Pura",
        "sv road": "Swami Vivekananda Road",
        "mg road": "MG Road",
        "rv road": "RV Road",
        "jp nagar": "JP Nagar",
        "btm": "BTM Layout",
        "jayadeva": "Jayadeva Hospital",
        "electronic city": "Electronic City",
        "ecity": "Electronic City",
        "bangalore": "Majestic (Kempegowda)",
        "bengaluru": "Majestic (Kempegowda)",
        "mysore": "Mysuru",
        "mangalore": "Mangaluru",
        "hubli": "Hubballi",
        "belgaum": "Belagavi",
        "gulbarga": "Kalaburagi",
        "bijapur": "Vijayapura",
        "bellary": "Ballari",
        "shimoga": "Shivamogga",
        "tumkur": "Tumakuru",
        "chikmagalur": "Chikkamagaluru",
        "hospet": "Hospete",
        "coorg": "Madikeri",
    }
    if q in aliases and aliases[q] in stops:
        return aliases[q]
    for s in stops:
        if s.lower() == q:
            return s
    for s in stops:
        if q in s.lower() or s.lower() in q:
            return s
    return None


def find_bangalore_journeys(
    origin_query: str,
    destination_query: str,
    routes: Dict[str, Dict[str, Any]],
    stops: Dict[str, Dict[str, Any]],
    mode_filter: str = "all",
    step_free_only: bool = False,
) -> Dict[str, Any]:
    """
    Finds practical Metro-only, Metro+Interchange, and BMTC bus journeys between
    two Bengaluru locations using the loaded Namma Metro + BMTC graph.
    """
    origin = resolve_stop_name(origin_query, stops)
    destination = resolve_stop_name(destination_query, stops)

    if not origin or not destination:
        return {
            "found": False,
            "origin_resolved": origin,
            "destination_resolved": destination,
            "missing_stops": [x for x, r in [(origin_query, origin), (destination_query, destination)] if not r],
            "journeys": [],
        }

    if origin == destination:
        return {
            "found": True,
            "origin_resolved": origin,
            "destination_resolved": destination,
            "journeys": [],
        }

    def _allowed(route: Dict[str, Any]) -> bool:
        if mode_filter == "metro" and route.get("mode") != "metro":
            return False
        if mode_filter == "bus" and route.get("mode") != "bus":
            return False
        return True

    def _segment_stops(route: Dict[str, Any], a: str, b: str) -> List[str]:
        slist = route.get("stops", [])
        ia, ib = slist.index(a), slist.index(b)
        if ia <= ib:
            return slist[ia:ib + 1]
        return list(reversed(slist[ib:ia + 1]))

    def _segment_time(route: Dict[str, Any], seg_stops: List[str]) -> int:
        hops = max(1, len(seg_stops) - 1)
        return max(3, round(hops * float(route.get("step_time_min", 3.0))))

    journeys: List[Dict[str, Any]] = []

    # 1. Direct single-route options (Metro or BMTC)
    for rid, r in routes.items():
        if not _allowed(r):
            continue
        slist = r.get("stops", [])
        if origin in slist and destination in slist:
            seg = _segment_stops(r, origin, destination)
            run_min = _segment_time(r, seg)
            wait_min = round(float(r.get("observed_peak_headway_min", 10)) / 2, 1)
            if step_free_only and not (stops.get(origin, {}).get("step_free_access", True) and stops.get(destination, {}).get("step_free_access", True)):
                continue
            journeys.append({
                "type": f"Direct {r['mode'].upper()}",
                "summary": f"Direct {r['name']} ({len(seg) - 1} stops)",
                "total_time_min": round(run_min + wait_min),
                "wait_time_min": wait_min,
                "transfers": 0,
                "step_free": stops.get(origin, {}).get("step_free_access", True) and stops.get(destination, {}).get("step_free_access", True),
                "legs": [{
                    "route_id": rid,
                    "route_name": r["name"],
                    "mode": r["mode"],
                    "color": r.get("color", "#4f46e5"),
                    "from": origin,
                    "to": destination,
                    "stops": seg,
                    "stop_count": len(seg) - 1,
                    "travel_min": run_min,
                    "headway_min": r.get("observed_peak_headway_min"),
                    "otp_pct": r.get("on_time_performance_pct"),
                }],
            })

    # 2. One-transfer options (e.g. Purple -> Majestic -> Green, or Metro + BMTC Feeder)
    origin_routes = [r for r in routes.values() if _allowed(r) and origin in r.get("stops", [])]
    dest_routes = [r for r in routes.values() if _allowed(r) and destination in r.get("stops", [])]

    seen_pairs = set()
    for r1 in origin_routes:
        for r2 in dest_routes:
            if r1["id"] == r2["id"]:
                continue
            pair_key = (r1["id"], r2["id"])
            if pair_key in seen_pairs:
                continue
            common = [s for s in r1.get("stops", []) if s in r2.get("stops", []) and s not in (origin, destination)]
            if not common:
                continue

            # Pick best interchange stop (prefer step-free hub like Majestic or RV Road)
            best_hub = None
            best_score = 10**9
            for hub in common:
                if step_free_only and not stops.get(hub, {}).get("step_free_access", True):
                    continue
                seg1 = _segment_stops(r1, origin, hub)
                seg2 = _segment_stops(r2, hub, destination)
                t = _segment_time(r1, seg1) + _segment_time(r2, seg2)
                if "Majestic" in hub or "RV Road" in hub:
                    t -= 3  # Prefer major metro interchange
                if t < best_score:
                    best_score = t
                    best_hub = hub

            if not best_hub:
                continue

            seen_pairs.add(pair_key)
            seg1 = _segment_stops(r1, origin, best_hub)
            seg2 = _segment_stops(r2, best_hub, destination)
            t1 = _segment_time(r1, seg1)
            t2 = _segment_time(r2, seg2)
            wait1 = round(float(r1.get("observed_peak_headway_min", 10)) / 2, 1)
            transfer_wait = round(4.0 + float(r2.get("observed_peak_headway_min", 10)) / 2, 1)
            is_step_free = (
                stops.get(origin, {}).get("step_free_access", True)
                and stops.get(best_hub, {}).get("step_free_access", True)
                and stops.get(destination, {}).get("step_free_access", True)
            )

            journeys.append({
                "type": f"{r1['mode'].upper()} + {r2['mode'].upper()} (1 Transfer)",
                "summary": f"{r1['id']} to {best_hub} → {r2['id']} to {destination}",
                "total_time_min": round(t1 + t2 + wait1 + transfer_wait),
                "wait_time_min": round(wait1 + transfer_wait, 1),
                "transfers": 1,
                "interchange": best_hub,
                "step_free": is_step_free,
                "legs": [
                    {
                        "route_id": r1["id"],
                        "route_name": r1["name"],
                        "mode": r1["mode"],
                        "color": r1.get("color", "#9333ea"),
                        "from": origin,
                        "to": best_hub,
                        "stops": seg1,
                        "stop_count": len(seg1) - 1,
                        "travel_min": t1,
                        "headway_min": r1.get("observed_peak_headway_min"),
                        "otp_pct": r1.get("on_time_performance_pct"),
                    },
                    {
                        "route_id": r2["id"],
                        "route_name": r2["name"],
                        "mode": r2["mode"],
                        "color": r2.get("color", "#16a34a"),
                        "from": best_hub,
                        "to": destination,
                        "stops": seg2,
                        "stop_count": len(seg2) - 1,
                        "travel_min": t2,
                        "headway_min": r2.get("observed_peak_headway_min"),
                        "otp_pct": r2.get("on_time_performance_pct"),
                    },
                ],
            })

    # 3. Two-transfer fallback if fewer than 2 options found (e.g. Kengeri -> Majestic -> Hubballi -> Dharwad)
    if len(journeys) < 2:
        for r1 in origin_routes:
            for r3 in dest_routes:
                if r1["id"] == r3["id"]:
                    continue
                for r2 in routes.values():
                    if not _allowed(r2) or r2["id"] in (r1["id"], r3["id"]):
                        continue
                    h1_list = [s for s in r1.get("stops", []) if s in r2.get("stops", []) and s != origin]
                    h2_list = [s for s in r2.get("stops", []) if s in r3.get("stops", []) and s != destination]
                    if not h1_list or not h2_list:
                        continue
                    hub1 = h1_list[0]
                    hub2 = h2_list[0]
                    if hub1 == hub2:
                        continue
                    s1 = _segment_stops(r1, origin, hub1)
                    s2 = _segment_stops(r2, hub1, hub2)
                    s3 = _segment_stops(r3, hub2, destination)
                    t1, t2, t3 = _segment_time(r1, s1), _segment_time(r2, s2), _segment_time(r3, s3)
                    total_t = round(t1 + t2 + t3 + 18)
                    journeys.append({
                        "type": f"Multi-Leg ({r1['id']} + {r2['id']} + {r3['id']})",
                        "summary": f"{r1['id']} to {hub1} → {r2['id']} to {hub2} → {r3['id']} to {destination}",
                        "total_time_min": total_t,
                        "wait_time_min": 18,
                        "transfers": 2,
                        "interchange": f"{hub1} & {hub2}",
                        "step_free": True,
                        "legs": [
                            {"route_id": r1["id"], "route_name": r1["name"], "mode": r1["mode"], "color": r1.get("color", "#9333ea"), "from": origin, "to": hub1, "stops": s1, "stop_count": len(s1) - 1, "travel_min": t1, "headway_min": r1.get("observed_peak_headway_min"), "otp_pct": r1.get("on_time_performance_pct")},
                            {"route_id": r2["id"], "route_name": r2["name"], "mode": r2["mode"], "color": r2.get("color", "#ea580c"), "from": hub1, "to": hub2, "stops": s2, "stop_count": len(s2) - 1, "travel_min": t2, "headway_min": r2.get("observed_peak_headway_min"), "otp_pct": r2.get("on_time_performance_pct")},
                            {"route_id": r3["id"], "route_name": r3["name"], "mode": r3["mode"], "color": r3.get("color", "#0d9488"), "from": hub2, "to": destination, "stops": s3, "stop_count": len(s3) - 1, "travel_min": t3, "headway_min": r3.get("observed_peak_headway_min"), "otp_pct": r3.get("on_time_performance_pct")},
                        ],
                    })
                    if len(journeys) >= 5:
                        break
                if len(journeys) >= 5:
                    break
            if len(journeys) >= 5:
                break

    # Rank: Pure Metro / fastest reliable journeys first
    journeys.sort(key=lambda j: (0 if all(l["mode"] == "metro" for l in j["legs"]) else 1, j["total_time_min"], j["transfers"]))

    return {
        "found": len(journeys) > 0,
        "origin_resolved": origin,
        "destination_resolved": destination,
        "missing_stops": [],
        "journeys": journeys[:6],
    }


class TransitDatabase:
    """
    In-memory store for Bengaluru Namma Metro & BMTC network data,
    journey options, optimization reports, and authority proposals.
    Never modifies live routes automatically — recommendations only.
    """

    def __init__(self):
        self.reset()

    def reset(self):
        self.network: Dict[str, Any] = deepcopy(DEFAULT_TRANSIT_NETWORK)
        self.custom_datasets: Dict[str, Dict[str, Any]] = {}
        self.generated_reports: List[Dict[str, Any]] = []
        self.submitted_proposals: List[Dict[str, Any]] = []

    def ingest_custom_data(self, name: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        record = {
            "name": name,
            "ingested_at": datetime.now(timezone.utc).isoformat(),
            "payload": deepcopy(payload),
        }
        self.custom_datasets[name] = record
        return record

    def get_network_summary(self) -> Dict[str, Any]:
        routes = list(self.network.get("routes", {}).values())
        stops = list(self.network.get("stops", {}).values())
        transfers = self.network.get("transfers", [])
        disruptions = self.network.get("disruptions", [])

        overcrowded = [
            r["id"] for r in routes
            if r.get("peak_load_passengers") and r.get("vehicle_capacity")
            and r["peak_load_passengers"] > r["vehicle_capacity"]
        ]
        low_otp = [
            r["id"] for r in routes
            if r.get("on_time_performance_pct") is not None and r["on_time_performance_pct"] < 75.0
        ]
        inaccessible_stops = [
            s["id"] for s in stops if s.get("step_free_access") is False
        ]

        return {
            "network_name": self.network.get("network_name"),
            "city": self.network.get("city", "Bengaluru"),
            "data_as_of": self.network.get("data_as_of"),
            "metro_lines_count": len([r for r in routes if r.get("mode") == "metro"]),
            "bmtc_routes_count": len([r for r in routes if r.get("mode") == "bus"]),
            "route_count": len(routes),
            "stop_count": len(stops),
            "transfer_count": len(transfers),
            "disruption_count": len(disruptions),
            "overcrowded_routes": overcrowded,
            "low_reliability_routes": low_otp,
            "inaccessible_stops": inaccessible_stops,
            "custom_datasets_count": len(self.custom_datasets),
            "reports_generated": len(self.generated_reports),
            "proposals_submitted": len(self.submitted_proposals),
        }


transit_db = TransitDatabase()
