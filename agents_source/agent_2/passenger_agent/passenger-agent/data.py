"""Mock data. Replace these dicts with a real database/API later."""

BOOKINGS = {
    "PNR123": {"passenger": "Asha Rao", "trip_id": "T100", "seat": "12A", "status": "confirmed"},
    "PNR456": {"passenger": "Ravi Kumar", "trip_id": "T200", "seat": "5C", "status": "confirmed"},
}

TRIPS = {
    "T100": {"route": "Bengaluru to Chennai", "departure": "09:30", "status": "delayed", "delay_min": 45, "platform": "4"},
    "T200": {"route": "Bengaluru to Mysuru", "departure": "11:00", "status": "on_time", "delay_min": 0, "platform": "2"},
}

FAQ = {
    "baggage": "Each passenger may carry one bag up to 15 kg plus one small personal item.",
    "refund": "Cancellations made 24+ hours before departure get a full refund; later cancellations get 50%.",
    "accessibility": "Wheelchair assistance is free. Request it at least 12 hours before departure.",
}
