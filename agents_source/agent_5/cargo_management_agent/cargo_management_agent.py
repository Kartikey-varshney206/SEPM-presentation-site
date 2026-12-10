#!/usr/bin/env python3
"""
CARGO MANAGEMENT AI AGENT
A dependency-free cargo loading planner and 3D container packing optimizer.

What it does
------------
- Plans axis-aligned 3D placements inside a container.
- Tests permitted item rotations.
- Enforces container dimensions, payload, item weight limits, stackability,
  top-load limits, minimum support, and optional dangerous-goods separation.
- Scores feasible placements for space use, balance, low center of gravity,
  loading order, and reduced fragmentation.
- Reports loaded and unplaced cargo with reasons and operational metrics.

Important
---------
This is a practical heuristic, not a mathematically guaranteed global optimum.
It is a planning aid. Validate the final stowage plan against carrier rules,
container CSC plate/payload, axle and floor limits, lashing/securing rules,
IMDG requirements, stability, ventilation, temperature, and local regulations.
It does not replace a qualified load planner or ship stability calculation.

Run:
    python cargo_management_agent.py
    python cargo_management_agent.py --demo
    python cargo_management_agent.py --input cargo.json --output plan.json

Input JSON example:
{
  "container": {
    "id": "CONT-001",
    "length": 590, "width": 235, "height": 239,
    "max_payload": 28000,
    "max_floor_load": 5000,
    "minimum_support_ratio": 0.80,
    "dangerous_goods_separation": 0
  },
  "cargo": [
    {
      "id": "BOX-001", "length": 120, "width": 100, "height": 80,
      "weight": 450, "quantity": 2, "priority": 5,
      "stackable": true, "max_top_load": 800,
      "fragile": false, "hazard_class": null
    }
  ]
}

All dimensions are in the same unit (default example: centimetres);
weights are kilograms. Keep units consistent.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from dataclasses import dataclass, asdict
from typing import Any, Dict, List, Optional, Sequence, Tuple


EPSILON = 1e-7


@dataclass
class Container:
    id: str
    length: float
    width: float
    height: float
    max_payload: float
    max_floor_load: Optional[float] = None
    minimum_support_ratio: float = 0.80
    dangerous_goods_separation: float = 0.0

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Container":
        required = ("length", "width", "height", "max_payload")
        missing = [key for key in required if key not in data]
        if missing:
            raise ValueError("Container is missing: " + ", ".join(missing))
        obj = cls(
            id=str(data.get("id", "CONTAINER-1")),
            length=float(data["length"]),
            width=float(data["width"]),
            height=float(data["height"]),
            max_payload=float(data["max_payload"]),
            max_floor_load=(
                float(data["max_floor_load"])
                if data.get("max_floor_load") is not None else None
            ),
            minimum_support_ratio=float(data.get("minimum_support_ratio", 0.80)),
            dangerous_goods_separation=float(data.get("dangerous_goods_separation", 0)),
        )
        if min(obj.length, obj.width, obj.height, obj.max_payload) <= 0:
            raise ValueError("Container dimensions and payload must be positive.")
        if not 0 <= obj.minimum_support_ratio <= 1:
            raise ValueError("minimum_support_ratio must be between 0 and 1.")
        if obj.max_floor_load is not None and obj.max_floor_load <= 0:
            raise ValueError("max_floor_load must be positive.")
        if obj.dangerous_goods_separation < 0:
            raise ValueError("dangerous_goods_separation cannot be negative.")
        return obj


@dataclass
class CargoItem:
    id: str
    length: float
    width: float
    height: float
    weight: float
    priority: int = 3
    quantity: int = 1
    stackable: bool = True
    max_top_load: float = float("inf")
    fragile: bool = False
    hazard_class: Optional[str] = None
    allowed_rotations: Tuple[int, ...] = (0, 90)
    temperature: Optional[str] = None
    notes: str = ""

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "CargoItem":
        required = ("id", "length", "width", "height", "weight")
        missing = [key for key in required if key not in data]
        if missing:
            raise ValueError("Cargo item is missing: " + ", ".join(missing))
        rotations = data.get("allowed_rotations", [0, 90])
        if not isinstance(rotations, list) or not rotations:
            raise ValueError(f"{data['id']}: allowed_rotations must be a non-empty list.")
        rotations = tuple(sorted(set(int(x) for x in rotations)))
        if any(x not in (0, 90) for x in rotations):
            raise ValueError(f"{data['id']}: allowed_rotations supports only 0 and 90 degrees.")
        item = cls(
            id=str(data["id"]),
            length=float(data["length"]),
            width=float(data["width"]),
            height=float(data["height"]),
            weight=float(data["weight"]),
            priority=int(data.get("priority", 3)),
            quantity=int(data.get("quantity", 1)),
            stackable=bool(data.get("stackable", True)),
            max_top_load=float(data.get("max_top_load", float("inf"))),
            fragile=bool(data.get("fragile", False)),
            hazard_class=(
                str(data["hazard_class"]) if data.get("hazard_class") else None
            ),
            allowed_rotations=rotations,
            temperature=data.get("temperature"),
            notes=str(data.get("notes", "")),
        )
        if min(item.length, item.width, item.height, item.weight) <= 0:
            raise ValueError(f"{item.id}: dimensions and weight must be positive.")
        if item.quantity < 1:
            raise ValueError(f"{item.id}: quantity must be at least 1.")
        if item.max_top_load < 0:
            raise ValueError(f"{item.id}: max_top_load cannot be negative.")
        return item


@dataclass
class Placement:
    cargo_id: str
    unit_number: int
    x: float
    y: float
    z: float
    length: float
    width: float
    height: float
    weight: float
    rotation: int
    priority: int
    hazard_class: Optional[str]
    fragile: bool
    max_top_load: float
    stackable: bool

    @property
    def volume(self) -> float:
        return self.length * self.width * self.height

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class CargoManagementAgent:
    """Heuristic 3D cargo loading planner."""

    def __init__(self, container: Container):
        self.container = container
        self.placements: List[Placement] = []
        self.unplaced: List[Dict[str, Any]] = []
        self.total_weight = 0.0
        self._next_points = {(0.0, 0.0, 0.0)}

    @staticmethod
    def _overlap_1d(a0: float, a1: float, b0: float, b1: float) -> float:
        return max(0.0, min(a1, b1) - max(a0, b0))

    @classmethod
    def _overlap_3d(cls, a: Placement, b: Placement) -> bool:
        return (
            cls._overlap_1d(a.x, a.x + a.length, b.x, b.x + b.length) > EPSILON
            and cls._overlap_1d(a.y, a.y + a.width, b.y, b.y + b.width) > EPSILON
            and cls._overlap_1d(a.z, a.z + a.height, b.z, b.z + b.height) > EPSILON
        )

    def _inside_container(self, p: Placement) -> bool:
        c = self.container
        return (
            p.x >= -EPSILON and p.y >= -EPSILON and p.z >= -EPSILON
            and p.x + p.length <= c.length + EPSILON
            and p.y + p.width <= c.width + EPSILON
            and p.z + p.height <= c.height + EPSILON
        )

    def _support_ratio(self, candidate: Placement) -> float:
        if candidate.z <= EPSILON:
            return 1.0
        # Estimate supported footprint by summing contact rectangles.
        # Overlapping supports are clipped conservatively to avoid double counting.
        contacts = []
        for below in self.placements:
            if abs((below.z + below.height) - candidate.z) <= EPSILON:
                ox = self._overlap_1d(
                    candidate.x, candidate.x + candidate.length,
                    below.x, below.x + below.length
                )
                oy = self._overlap_1d(
                    candidate.y, candidate.y + candidate.width,
                    below.y, below.y + below.width
                )
                if ox > EPSILON and oy > EPSILON:
                    contacts.append((max(candidate.x, below.x),
                                     min(candidate.x + candidate.length, below.x + below.length),
                                     max(candidate.y, below.y),
                                     min(candidate.y + candidate.width, below.y + below.width)))
        if not contacts:
            return 0.0

        # Coordinate compression calculates the union area of contact rectangles.
        xs = sorted({v for r in contacts for v in (r[0], r[1])})
        area = 0.0
        for i in range(len(xs) - 1):
            dx = xs[i + 1] - xs[i]
            if dx <= EPSILON:
                continue
            intervals = []
            for x0, x1, y0, y1 in contacts:
                if x0 < xs[i + 1] - EPSILON and x1 > xs[i] + EPSILON:
                    intervals.append((y0, y1))
            intervals.sort()
            covered = 0.0
            if intervals:
                start, end = intervals[0]
                for y0, y1 in intervals[1:]:
                    if y0 <= end:
                        end = max(end, y1)
                    else:
                        covered += end - start
                        start, end = y0, y1
                covered += end - start
            area += dx * covered
        return min(1.0, area / (candidate.length * candidate.width))

    def _supporting_boxes(self, candidate: Placement) -> List[Placement]:
        if candidate.z <= EPSILON:
            return []
        result = []
        for p in self.placements:
            if abs((p.z + p.height) - candidate.z) <= EPSILON:
                if (
                    self._overlap_1d(candidate.x, candidate.x + candidate.length, p.x, p.x + p.length) > EPSILON
                    and self._overlap_1d(candidate.y, candidate.y + candidate.width, p.y, p.y + p.width) > EPSILON
                ):
                    result.append(p)
        return result

    def _hazard_clear(self, candidate: Placement) -> bool:
        distance = self.container.dangerous_goods_separation
        if not candidate.hazard_class or distance <= 0:
            return True
        for other in self.placements:
            if not other.hazard_class or other.hazard_class == candidate.hazard_class:
                continue
            # Axis-aligned gap between bounding boxes. This is a configurable
            # screening distance, not a substitute for IMDG segregation tables.
            dx = max(0.0, other.x - (candidate.x + candidate.length),
                     candidate.x - (other.x + other.length))
            dy = max(0.0, other.y - (candidate.y + candidate.width),
                     candidate.y - (other.y + other.width))
            dz = max(0.0, other.z - (candidate.z + candidate.height),
                     candidate.z - (other.z + other.height))
            if math.sqrt(dx * dx + dy * dy + dz * dz) < distance - EPSILON:
                return False
        return True

    def _can_place(self, candidate: Placement) -> Tuple[bool, str]:
        if not self._inside_container(candidate):
            return False, "does not fit within container dimensions"
        if self.total_weight + candidate.weight > self.container.max_payload + EPSILON:
            return False, "would exceed container maximum payload"
        if any(self._overlap_3d(candidate, p) for p in self.placements):
            return False, "overlaps cargo already placed"

        if candidate.z <= EPSILON and self.container.max_floor_load is not None:
            floor_area = candidate.length * candidate.width
            pressure = candidate.weight / floor_area
            if pressure > self.container.max_floor_load + EPSILON:
                return False, "exceeds configured floor-load limit"

        if candidate.z > EPSILON:
            supports = self._supporting_boxes(candidate)
            if not supports:
                return False, "has no supporting cargo beneath it"
            if any(not p.stackable for p in supports):
                return False, "would be stacked on non-stackable cargo"
            if any(p.fragile for p in supports):
                return False, "would be stacked on fragile cargo"
            if any(p.weight > p.max_top_load + EPSILON for p in supports):
                return False, "would exceed a supporting item's top-load limit"
            if self._support_ratio(candidate) + EPSILON < self.container.minimum_support_ratio:
                return False, "insufficient footprint support"
        if not self._hazard_clear(candidate):
            return False, "violates configured dangerous-goods separation distance"
        return True, "feasible"

    def _candidate_points(self) -> List[Tuple[float, float, float]]:
        points = set(self._next_points)
        for p in self.placements:
            points.add((p.x + p.length, p.y, p.z))
            points.add((p.x, p.y + p.width, p.z))
            points.add((p.x, p.y, p.z + p.height))
            points.add((p.x + p.length, p.y + p.width, p.z))
            points.add((p.x + p.length, p.y, p.z + p.height))
            points.add((p.x, p.y + p.width, p.z + p.height))
        return sorted(points, key=lambda q: (q[2], q[1], q[0]))

    def _balance_penalty(self, candidate: Placement) -> float:
        c = self.container
        existing_moment_x = sum(p.weight * (p.x + p.length / 2) for p in self.placements)
        existing_moment_y = sum(p.weight * (p.y + p.width / 2) for p in self.placements)
        weight = self.total_weight + candidate.weight
        cx = (existing_moment_x + candidate.weight * (candidate.x + candidate.length / 2)) / weight
        cy = (existing_moment_y + candidate.weight * (candidate.y + candidate.width / 2)) / weight
        # Penalize deviation from the geometric center of the container footprint.
        return abs(cx - c.length / 2) / c.length + abs(cy - c.width / 2) / c.width

    def _placement_score(self, p: Placement) -> float:
        c = self.container
        # Lower is better. Prioritize low z, then compactness, then balance.
        height_penalty = p.z / c.height
        unused_edge = ((c.length - (p.x + p.length)) / c.length
                       + (c.width - (p.y + p.width)) / c.width)
        balance = self._balance_penalty(p)
        # A slight preference for keeping heavy items low.
        weight_height = (p.weight / max(c.max_payload, 1.0)) * (p.z / c.height) * 2.0
        return height_penalty * 4.0 + unused_edge * 0.12 + balance * 0.8 + weight_height

    def _orientations(self, item: CargoItem) -> List[Tuple[float, float, float, int]]:
        result = []
        for rotation in item.allowed_rotations:
            length, width = (item.length, item.width)
            if rotation == 90:
                length, width = width, length
            dims = (length, width, item.height, rotation)
            if dims not in result:
                result.append(dims)
        return result

    def _try_place_unit(self, item: CargoItem, unit_number: int) -> Tuple[Optional[Placement], str]:
        best = None
        best_score = float("inf")
        failure_reasons: Dict[str, int] = {}
        for length, width, height, rotation in self._orientations(item):
            for x, y, z in self._candidate_points():
                candidate = Placement(
                    cargo_id=item.id, unit_number=unit_number,
                    x=x, y=y, z=z, length=length, width=width, height=height,
                    weight=item.weight, rotation=rotation, priority=item.priority,
                    hazard_class=item.hazard_class, fragile=item.fragile,
                    max_top_load=item.max_top_load, stackable=item.stackable,
                )
                valid, reason = self._can_place(candidate)
                if not valid:
                    failure_reasons[reason] = failure_reasons.get(reason, 0) + 1
                    continue
                score = self._placement_score(candidate)
                if score < best_score:
                    best, best_score = candidate, score
        if best:
            return best, "placed"
        if failure_reasons:
            reason = max(failure_reasons.items(), key=lambda x: x[1])[0]
        else:
            reason = "no feasible placement position found"
        return None, reason

    def _sort_items(self, items: Sequence[CargoItem]) -> List[CargoItem]:
        # Expand quantities into units. High priority, large and heavy items are
        # considered early; fragile items are biased toward the top by constraints.
        expanded = []
        for item in items:
            for _ in range(item.quantity):
                expanded.append(item)
        return sorted(
            expanded,
            key=lambda i: (
                -i.priority,
                -i.weight,
                -(i.length * i.width * i.height),
                i.fragile,
                i.id,
            )
        )

    def plan(self, items: Sequence[CargoItem]) -> Dict[str, Any]:
        self.placements = []
        self.unplaced = []
        self.total_weight = 0.0
        self._next_points = {(0.0, 0.0, 0.0)}

        for item in self._sort_items(items):
            unit_number = sum(1 for p in self.placements if p.cargo_id == item.id) + 1
            placement, reason = self._try_place_unit(item, unit_number)
            if placement is None:
                self.unplaced.append({
                    "cargo_id": item.id,
                    "unit_number": unit_number,
                    "weight": item.weight,
                    "volume": item.length * item.width * item.height,
                    "reason": reason,
                    "recommendation": self._recommendation(reason, item),
                })
                continue
            self.placements.append(placement)
            self.total_weight += placement.weight
            self._next_points.update({
                (placement.x + placement.length, placement.y, placement.z),
                (placement.x, placement.y + placement.width, placement.z),
                (placement.x, placement.y, placement.z + placement.height),
            })

        return self._build_report()

    @staticmethod
    def _recommendation(reason: str, item: CargoItem) -> str:
        if "payload" in reason:
            return "Use a higher-payload container or split the shipment."
        if "dimensions" in reason or "fit" in reason:
            return "Use a larger container, split the item, or review permitted orientation."
        if "support" in reason or "stacked" in reason or "top-load" in reason:
            return "Move this cargo to a floor position or use suitable load-bearing dunnage/racking."
        if "dangerous-goods" in reason:
            return "Review the applicable IMDG segregation requirements and use separate stowage if required."
        if "floor-load" in reason:
            return "Use load-spreading material or a container/floor with a higher verified rating."
        return "Review cargo dimensions, restrictions, and container selection."

    def _build_report(self) -> Dict[str, Any]:
        c = self.container
        used_volume = sum(p.volume for p in self.placements)
        container_volume = c.length * c.width * c.height
        center_x = (
            sum(p.weight * (p.x + p.length / 2) for p in self.placements) / self.total_weight
            if self.total_weight else None
        )
        center_y = (
            sum(p.weight * (p.y + p.width / 2) for p in self.placements) / self.total_weight
            if self.total_weight else None
        )
        center_z = (
            sum(p.weight * (p.z + p.height / 2) for p in self.placements) / self.total_weight
            if self.total_weight else None
        )
        total_requested_weight = self.total_weight + sum(x["weight"] for x in self.unplaced)
        return {
            "agent": "Cargo Management AI Agent",
            "container": asdict(c),
            "status": "complete" if not self.unplaced else (
                "partial" if self.placements else "no_feasible_load"
            ),
            "summary": {
                "units_loaded": len(self.placements),
                "units_unplaced": len(self.unplaced),
                "loaded_weight_kg": round(self.total_weight, 2),
                "payload_remaining_kg": round(c.max_payload - self.total_weight, 2),
                "payload_utilization_percent": round(self.total_weight / c.max_payload * 100, 2),
                "loaded_volume": round(used_volume, 2),
                "container_volume": round(container_volume, 2),
                "volume_utilization_percent": round(used_volume / container_volume * 100, 2),
                "estimated_cargo_center_of_gravity": {
                    "x": round(center_x, 2) if center_x is not None else None,
                    "y": round(center_y, 2) if center_y is not None else None,
                    "z": round(center_z, 2) if center_z is not None else None,
                },
                "weight_requested_kg": round(total_requested_weight, 2),
            },
            "placements": [p.to_dict() for p in self.placements],
            "unplaced": self.unplaced,
            "warnings": [
                "Packing is heuristic; another arrangement may load more cargo.",
                "Center-of-gravity values are geometric estimates, not vessel stability results.",
                "Dangerous-goods separation is only a simple optional distance screen; consult IMDG segregation rules.",
                "Verify payload, floor loading, securing, lashing, axle limits, and carrier requirements before use.",
            ],
        }


def load_input(path: str) -> Tuple[Container, List[CargoItem]]:
    with open(path, "r", encoding="utf-8") as handle:
        data = json.load(handle)
    container = Container.from_dict(data["container"])
    cargo_data = data.get("cargo", [])
    if not cargo_data:
        raise ValueError("Input must contain a non-empty 'cargo' array.")
    return container, [CargoItem.from_dict(item) for item in cargo_data]


def demo_data() -> Tuple[Container, List[CargoItem]]:
    container = Container(
        id="DEMO-40FT", length=590, width=235, height=239,
        max_payload=28000, max_floor_load=5000,
        minimum_support_ratio=0.80
    )
    cargo = [
        CargoItem("MACHINERY-A", 120, 100, 100, 850, priority=5, quantity=2,
                  stackable=True, max_top_load=1200),
        CargoItem("PALLET-B", 120, 80, 110, 620, priority=4, quantity=4,
                  stackable=True, max_top_load=500),
        CargoItem("FRAGILE-C", 80, 60, 70, 120, priority=3, quantity=3,
                  stackable=False, fragile=True),
        CargoItem("CARTONS-D", 60, 40, 40, 35, priority=2, quantity=12,
                  stackable=True, max_top_load=200),
    ]
    return container, cargo


def print_console_report(report: Dict[str, Any]) -> None:
    s = report["summary"]
    print("\n" + "=" * 68)
    print("CARGO MANAGEMENT AI AGENT — LOADING PLAN")
    print("=" * 68)
    print(f"Container       : {report['container']['id']}")
    print(f"Plan status     : {report['status'].upper()}")
    print(f"Units loaded    : {s['units_loaded']}")
    print(f"Units unplaced  : {s['units_unplaced']}")
    print(f"Loaded weight   : {s['loaded_weight_kg']:,.2f} kg")
    print(f"Payload used    : {s['payload_utilization_percent']:.2f}%")
    print(f"Volume used     : {s['volume_utilization_percent']:.2f}%")
    cog = s["estimated_cargo_center_of_gravity"]
    if cog["x"] is not None:
        print(f"Estimated CoG   : x={cog['x']}, y={cog['y']}, z={cog['z']}")
    print("\nPLACEMENTS")
    print("-" * 68)
    for p in report["placements"]:
        print(
            f"{p['cargo_id']} #{p['unit_number']}: "
            f"origin=({p['x']:.1f},{p['y']:.1f},{p['z']:.1f}) "
            f"size={p['length']:.1f}x{p['width']:.1f}x{p['height']:.1f} "
            f"weight={p['weight']:.1f}kg rotation={p['rotation']}°"
        )
    if report["unplaced"]:
        print("\nUNPLACED CARGO")
        print("-" * 68)
        for item in report["unplaced"]:
            print(f"{item['cargo_id']} #{item['unit_number']}: {item['reason']}")
            print(f"  Recommendation: {item['recommendation']}")
    print("\nSAFETY NOTES")
    for warning in report["warnings"]:
        print(f"- {warning}")
    print("=" * 68 + "\n")


def interactive() -> None:
    print("Cargo Management AI Agent")
    print("Enter cargo and container details as JSON.")
    print("Type 'demo' to run a sample plan or 'exit' to quit.")
    while True:
        try:
            command = input("\n cargo-agent> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nExiting.")
            return
        if command.lower() in ("exit", "quit"):
            return
        if command.lower() == "demo":
            container, cargo = demo_data()
            report = CargoManagementAgent(container).plan(cargo)
            print_console_report(report)
            continue
        if command:
            print("Use --input cargo.json, --demo, or type 'demo' here.")


def main() -> int:
    parser = argparse.ArgumentParser(description="Optimize cargo loading in a container.")
    parser.add_argument("--input", help="Path to cargo input JSON file.")
    parser.add_argument("--output", help="Optional path to save the JSON loading plan.")
    parser.add_argument("--demo", action="store_true", help="Run the built-in demonstration.")
    args = parser.parse_args()

    if not args.input and not args.demo:
        interactive()
        return 0

    try:
        if args.demo:
            container, cargo = demo_data()
        else:
            container, cargo = load_input(args.input)
        report = CargoManagementAgent(container).plan(cargo)
        print_console_report(report)
        if args.output:
            with open(args.output, "w", encoding="utf-8") as handle:
                json.dump(report, handle, indent=2)
            print(f"JSON plan saved to: {args.output}")
        return 0
    except (ValueError, KeyError, OSError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
