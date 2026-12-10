"""Rule-based risk scoring. Tune LIMITS to your vessel and company SMS."""
# field: (caution, danger, higher_is_worse, label, unit)
LIMITS = {
    "wind_speed_10m": (22, 34, True, "wind", "kn"),
    "wind_gusts_10m": (34, 48, True, "gusts", "kn"),
    "wave_height": (2.5, 4.0, True, "waves", "m"),
    "visibility": (4000, 1000, False, "visibility", "m"),
}
LEVELS = ["LOW", "CAUTION", "UNKNOWN", "DANGER"]


def assess(sample):
    """Return (level, reasons). Missing data is never treated as safe."""
    level, reasons = 0, []
    for key, (caution, danger, high_bad, label, unit) in LIMITS.items():
        value = sample.get(key)
        if value is None:
            level = max(level, 2)
            reasons.append(f"no {label} data")
            continue
        sign = 1 if high_bad else -1
        if value * sign >= caution * sign:
            level = max(level, 3 if value * sign >= danger * sign else 1)
            reasons.append(f"{label} {value:.1f} {unit}")
    return LEVELS[level], reasons
