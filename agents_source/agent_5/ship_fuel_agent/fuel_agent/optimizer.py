"""Dynamic programming: choose a speed for each leg to minimise fuel and meet the ETA."""
import math

TIME_STEP = 0.05  # hours


def plan(vessel, legs, hours_left):
    """Return a list of speeds, one per leg. Falls back to max speed if the ETA is impossible."""
    budget = int(hours_left / TIME_STEP)
    best = {0: (0.0, [])}  # time used (steps) -> (fuel, speeds)
    for leg in legs:
        options = []
        for v in vessel.speeds():
            hours, fuel = vessel.sail(v, leg)
            options.append((math.ceil(hours / TIME_STEP), fuel, v))
        nxt = {}
        for used, (total, path) in best.items():
            for steps, fuel, v in options:
                t = used + steps
                if t <= budget and (t not in nxt or total + fuel < nxt[t][0]):
                    nxt[t] = (total + fuel, path + [v])
        best = nxt
        if not best:
            return [vessel.max_speed] * len(legs)
    return min(best.values())[1]
