"""Road Safety Agent - scores segment risk from conditions and recommends safe speeds."""
from dataclasses import dataclass


@dataclass
class Segment:
    name: str
    speed_limit: int            # km/h
    curvature: float            # 0 straight .. 1 sharp
    surface: str                # dry | wet | icy | gravel
    visibility_m: float
    weather: str                # clear | rain | fog | snow
    pothole_reports: int = 0
    accidents_last_year: int = 0
    lighting: bool = True


class RoadSafetyAgent:
    SURFACE = {"dry": 0, "wet": 20, "gravel": 25, "icy": 40}
    WEATHER = {"clear": 0, "rain": 10, "fog": 15, "snow": 20}

    def risk_score(self, s: Segment):
        score = self.SURFACE[s.surface] + self.WEATHER[s.weather] + s.curvature * 20
        score += 15 if s.visibility_m < 100 else 7 if s.visibility_m < 300 else 0
        score += min(s.pothole_reports * 2, 10) + min(s.accidents_last_year * 3, 15)
        score += 0 if s.lighting else 5
        return min(round(score), 100)

    def assess(self, s: Segment):
        r = self.risk_score(s)
        level = "LOW" if r < 25 else "MODERATE" if r < 50 else "HIGH" if r < 75 else "SEVERE"
        factor = {"LOW": 1.0, "MODERATE": 0.85, "HIGH": 0.65, "SEVERE": 0.45}[level]
        warnings = []
        if s.surface in ("wet", "icy"): warnings.append(f"{s.surface} road surface")
        if s.visibility_m < 100: warnings.append("poor visibility")
        if s.curvature > 0.6: warnings.append("sharp curve ahead")
        if s.pothole_reports: warnings.append(f"{s.pothole_reports} pothole report(s)")
        return {"segment": s.name, "risk": r, "level": level,
                "recommended_speed_kmh": int(s.speed_limit * factor), "warnings": warnings}


if __name__ == "__main__":
    agent = RoadSafetyAgent()
    for seg in [Segment("Highway-1", 100, 0.1, "dry", 1000, "clear"),
                Segment("Ghat-Road", 60, 0.8, "wet", 80, "fog", pothole_reports=3, accidents_last_year=4, lighting=False)]:
        print(agent.assess(seg))
