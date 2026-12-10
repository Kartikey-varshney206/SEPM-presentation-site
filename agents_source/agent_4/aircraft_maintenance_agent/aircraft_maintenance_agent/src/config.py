"""Central configuration: component catalogue, thresholds, recommended actions."""

SENSOR_COLS = ["sensor_1", "sensor_2", "sensor_3", "sensor_4"]

# For each component: life range (cycles) and, per sensor,
# (name, healthy baseline, drift at end-of-life, nominal tolerance / noise sd)
COMPONENTS = {
    "engine": {
        "life": (200, 340),
        "sensors": [
            ("egt_c", 620.0, +65.0, 3.0),
            ("vibration_ips", 0.8, +1.5, 0.08),
            ("oil_pressure_psi", 55.0, -14.0, 1.2),
            ("fuel_flow_kgh", 1100.0, +120.0, 15.0),
        ],
    },
    "hydraulic_pump": {
        "life": (150, 280),
        "sensors": [
            ("outlet_pressure_psi", 3000.0, -380.0, 25.0),
            ("fluid_temp_c", 55.0, +28.0, 1.8),
            ("case_drain_flow_lpm", 1.2, +3.5, 0.15),
            ("motor_current_a", 22.0, +9.0, 0.8),
        ],
    },
    "landing_gear_actuator": {
        "life": (120, 240),
        "sensors": [
            ("extension_time_s", 8.0, +3.2, 0.25),
            ("actuator_pressure_psi", 2800.0, -300.0, 30.0),
            ("seal_leak_ml_min", 0.5, +4.0, 0.3),
            ("position_error_mm", 1.0, +6.0, 0.4),
        ],
    },
    "brake_assembly": {
        "life": (100, 200),
        "sensors": [
            ("pad_thickness_mm", 25.0, -21.0, 0.6),
            ("brake_temp_c", 300.0, +160.0, 12.0),
            ("wheel_speed_diff_pct", 0.5, +5.5, 0.35),
            ("hydraulic_lag_ms", 120.0, +90.0, 6.0),
        ],
    },
    "apu_starter": {
        "life": (130, 260),
        "sensors": [
            ("start_time_s", 35.0, +22.0, 1.5),
            ("egt_peak_c", 560.0, +90.0, 6.0),
            ("rpm_stability_pct", 99.0, -7.0, 0.5),
            ("oil_debris_ppm", 4.0, +30.0, 1.5),
        ],
    },
}

COMPONENT_NAMES = list(COMPONENTS.keys())

# Model / label settings
FAILURE_HORIZON = 30      # classifier target: failure within N cycles
RUL_CAP = 150             # regression target cap (piece-wise linear RUL)
BASELINE_CYCLES = 10      # first N cycles define "healthy" baseline

# Risk policy: (min failure probability, max predicted RUL in cycles)
RISK_POLICY = {
    "CRITICAL": (0.99, 10),
    "HIGH": (0.50, 30),
    "MEDIUM": (0.25, 60),
}
RISK_ORDER = ["LOW", "MEDIUM", "HIGH", "CRITICAL"]

ACTIONS = {
    "engine": {
        "CRITICAL": "Ground aircraft. Borescope inspection, oil analysis, replace/overhaul engine module.",
        "HIGH": "Schedule borescope + oil sample at next overnight stop; pre-position spare engine module.",
        "MEDIUM": "Increase trend monitoring to every flight; plan inspection at next A-check.",
        "LOW": "Continue routine monitoring.",
    },
    "hydraulic_pump": {
        "CRITICAL": "Ground aircraft. Replace hydraulic pump, flush system, check filters.",
        "HIGH": "Replace pump at next available maintenance slot; check case-drain filter for contamination.",
        "MEDIUM": "Inspect fluid quality and filters at next line check; order replacement pump.",
        "LOW": "Continue routine monitoring.",
    },
    "landing_gear_actuator": {
        "CRITICAL": "Ground aircraft. Replace actuator/seals, perform gear swing test.",
        "HIGH": "Replace seals/actuator within next 2 nights; perform leak check and swing test.",
        "MEDIUM": "Add actuator leak check to next line maintenance.",
        "LOW": "Continue routine monitoring.",
    },
    "brake_assembly": {
        "CRITICAL": "Ground aircraft. Replace brake assembly, inspect wheel and hydraulic lines.",
        "HIGH": "Replace brake pack at next turnaround; check wear pins and hydraulic response.",
        "MEDIUM": "Measure wear pins at next walk-around; stock replacement pads.",
        "LOW": "Continue routine monitoring.",
    },
    "apu_starter": {
        "CRITICAL": "Defer APU use (MEL), replace starter/inspect APU oil system before dispatch.",
        "HIGH": "Replace starter at next overnight; sample oil for debris analysis.",
        "MEDIUM": "Monitor start times each flight; schedule oil analysis.",
        "LOW": "Continue routine monitoring.",
    },
}

SEED = 42
