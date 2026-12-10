"""Synthetic run-to-failure sensor data for aircraft components.

Each component unit is simulated from installation until failure. Sensors stay near a
healthy baseline, then drift non-linearly as the component degrades. A shared
per-flight environmental factor (e.g. ambient temperature) adds realistic common noise.
"""
import numpy as np
import pandas as pd

from .config import COMPONENTS, COMPONENT_NAMES, SENSOR_COLS, SEED


def simulate_unit(component, unit_id, tail, rng):
    cfg = COMPONENTS[component]
    life = int(rng.integers(*cfg["life"]))
    onset = rng.uniform(0.15, 0.45)           # fraction of life when degradation begins
    shape = rng.uniform(1.6, 3.2)             # how sharply it accelerates
    severity = rng.uniform(0.8, 1.25)         # unit-to-unit variation
    cycles = np.arange(1, life + 1)

    age_frac = cycles / life
    health = np.clip((age_frac - onset) / (1 - onset), 0, None) ** shape  # 0 healthy -> 1 failed
    env = rng.normal(0, 1, life)              # shared environmental factor

    data = {
        "unit_id": unit_id,
        "tail_number": tail,
        "component": component,
        "cycle": cycles,
    }
    for col, (name, base, drift, noise) in zip(SENSOR_COLS, cfg["sensors"]):
        unit_bias = rng.normal(0, noise * 0.6)  # each unit has its own healthy offset
        signal = base + unit_bias + drift * severity * health
        signal = signal + rng.normal(0, noise, life) + 0.3 * noise * env
        data[col] = signal
    df = pd.DataFrame(data)
    df["rul"] = life - df["cycle"]            # cycles remaining until failure
    return df


def generate_fleet(units_per_component=100, n_aircraft=40, seed=SEED):
    rng = np.random.default_rng(seed)
    tails = [f"N{100 + i}AX" for i in range(n_aircraft)]
    frames, uid = [], 0
    for comp in COMPONENT_NAMES:
        for _ in range(units_per_component):
            uid += 1
            tail = tails[int(rng.integers(0, n_aircraft))]
            frames.append(simulate_unit(comp, f"U{uid:04d}", tail, rng))
    return pd.concat(frames, ignore_index=True)
