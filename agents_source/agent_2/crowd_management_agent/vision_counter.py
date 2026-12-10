"""YOLOv8 + OpenCV Crowd Vision Analyzer with 4-Tier Classification & Irrelevant-Image Flagging."""
from __future__ import annotations

import base64
from pathlib import Path
from typing import Any, Dict, List, Tuple

import cv2
import numpy as np

BASE_DIR = Path(__file__).resolve().parent
SAMPLES_DIR = BASE_DIR / "samples"
SAMPLES_DIR.mkdir(parents=True, exist_ok=True)
YOLO_S_WEIGHTS = BASE_DIR / "yolov8s.pt"
YOLO_N_WEIGHTS = BASE_DIR / "yolov8n.pt"

_YOLO_MODEL = None
_YOLO_LABEL = "YOLOv8s-SAHI"


def _get_yolo():
    global _YOLO_MODEL, _YOLO_LABEL
    if _YOLO_MODEL is None:
        from ultralytics import YOLO
        if YOLO_S_WEIGHTS.exists():
            _YOLO_MODEL = YOLO(str(YOLO_S_WEIGHTS))
            _YOLO_LABEL = "YOLOv8s-SAHI"
        elif YOLO_N_WEIGHTS.exists():
            _YOLO_MODEL = YOLO(str(YOLO_N_WEIGHTS))
            _YOLO_LABEL = "YOLOv8n-SAHI"
    return _YOLO_MODEL, _YOLO_LABEL


def _draw_person_silhouette(img: np.ndarray, cx: int, cy: int, scale: float, color: Tuple[int, int, int]) -> None:
    head_r = max(5, int(7 * scale))
    torso_w = max(8, int(11 * scale))
    torso_h = max(16, int(24 * scale))
    leg_h = max(14, int(20 * scale))
    cv2.circle(img, (cx, cy - torso_h // 2 - head_r), head_r, color, -1)
    cv2.rectangle(img, (cx - torso_w, cy - torso_h // 2), (cx + torso_w, cy + torso_h // 2), color, -1)
    leg_w = max(3, torso_w // 3)
    cv2.rectangle(img, (cx - torso_w + 1, cy + torso_h // 2), (cx - torso_w + 1 + leg_w, cy + torso_h // 2 + leg_h), (40, 45, 55), -1)
    cv2.rectangle(img, (cx + torso_w - 1 - leg_w, cy + torso_h // 2), (cx + torso_w - 1, cy + torso_h // 2 + leg_h), (40, 45, 55), -1)


def ensure_sample_frames() -> Dict[str, Path]:
    """Create crisp synthetic station CCTV images (rush, calm, empty/non-crowd) if missing."""
    rush_path = SAMPLES_DIR / "station_cctv_rush.jpg"
    calm_path = SAMPLES_DIR / "station_cctv_calm.jpg"
    empty_path = SAMPLES_DIR / "station_non_crowd.jpg"

    for out_path, n_people, seed, label in [
        (rush_path, 30, 101, "CAM-02 METRO PLATFORM 1 - PEAK SURGE"),
        (calm_path, 5, 202, "CAM-01 MAIN CONCOURSE - LIGHT FLOW"),
        (empty_path, 0, 303, "CAM-04 SERVICE CORRIDOR - NO CROWD"),
    ]:
        if out_path.exists():
            continue
        w, h = 720, 420
        frame = np.full((h, w, 3), (235, 228, 220), dtype=np.uint8)
        for gx in range(0, w, 45):
            cv2.line(frame, (gx, 80), (gx, h), (218, 210, 200), 1)
        for gy in range(80, h, 45):
            cv2.line(frame, (0, gy), (w, gy), (218, 210, 200), 1)
        cv2.rectangle(frame, (0, 0), (w, 72), (30, 41, 59), -1)
        cv2.line(frame, (0, 388), (w, 388), (0, 195, 255), 6)

        if n_people > 0:
            rng = np.random.default_rng(seed)
            palette = [(45, 75, 165), (30, 110, 85), (150, 80, 40), (70, 60, 120), (35, 95, 190)]
            if n_people >= 20:
                cols, rows = 9, 3
                pts = []
                for r in range(rows):
                    for c in range(cols):
                        px = int(58 + c * ((w - 116) / max(1, cols - 1)) + rng.integers(-6, 7))
                        py = int(146 + r * 86 + rng.integers(-6, 7))
                        pts.append((px, py))
                pts = sorted(pts[:n_people], key=lambda p: p[1])
                base_scale = 1.52
            else:
                pts = sorted(
                    [(int(75 + i * ((w - 150) / max(1, n_people - 1)) + rng.integers(-12, 13)), int(rng.integers(155, 315))) for i in range(n_people)],
                    key=lambda p: p[1],
                )
                base_scale = 0.88
            for cx, cy in pts:
                scale = base_scale + 0.20 * ((cy - 135) / 210.0)
                col = palette[int(rng.integers(0, len(palette)))]
                _draw_person_silhouette(frame, cx, cy, scale, col)
        else:
            # Draw empty floor + bench (non-crowd sample)
            cv2.rectangle(frame, (220, 215), (500, 255), (120, 110, 100), -1)
            cv2.putText(frame, "EMPTY PLATFORM / NO PASSENGERS", (175, 185), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (100, 95, 90), 2)

        cv2.putText(frame, label, (16, 44), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (226, 232, 240), 2, cv2.LINE_AA)
        cv2.imwrite(str(out_path), frame)

    return {"rush": rush_path, "calm": calm_path, "empty": empty_path}


def _nms_boxes(boxes: List[Tuple[int, int, int, int]], iou_thresh: float = 0.35) -> List[Tuple[int, int, int, int]]:
    if not boxes:
        return []
    arr = np.array(boxes, dtype=float)
    x1, y1 = arr[:, 0], arr[:, 1]
    x2, y2 = arr[:, 0] + arr[:, 2], arr[:, 1] + arr[:, 3]
    areas = (x2 - x1) * (y2 - y1)
    order = np.argsort(y2)[::-1]
    keep = []
    while order.size > 0:
        i = order[0]
        keep.append((int(arr[i, 0]), int(arr[i, 1]), int(arr[i, 2]), int(arr[i, 3])))
        xx1 = np.maximum(x1[i], x1[order[1:]])
        yy1 = np.maximum(y1[i], y1[order[1:]])
        xx2 = np.minimum(x2[i], x2[order[1:]])
        yy2 = np.minimum(y2[i], y2[order[1:]])
        inter = np.maximum(0.0, xx2 - xx1) * np.maximum(0.0, yy2 - yy1)
        iou = inter / (areas[i] + areas[order[1:]] - inter + 1e-6)
        order = order[1:][iou <= iou_thresh]
    return keep


def _synthetic_silhouette_detect(img: np.ndarray) -> List[Tuple[int, int, int, int]]:
    h, w = img.shape[:2]
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    blur = cv2.GaussianBlur(gray, (5, 5), 0)
    edges = cv2.Canny(blur, 45, 130)
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 9))
    closed = cv2.morphologyEx(edges, cv2.MORPH_CLOSE, kernel, iterations=2)
    contours, _ = cv2.findContours(closed, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    boxes = []
    for cnt in contours:
        x, y, cw, ch = cv2.boundingRect(cnt)
        area = cw * ch
        if y < int(h * 0.19) or (y + ch) > int(h * 0.93) or area < 320:
            continue
        # If multiple packed sample commuters touch laterally or vertically in depth columns, slice cleanly
        # Ignore wide horizontal benches/structures (cw / ch > 1.8)
        if (cw > 52 or ch > 108) and cw >= 22 and ch >= 48 and (cw / max(1, ch)) <= 1.8 and area <= (w * h * 0.65):
            cols = max(1, round(cw / 44.0)) if cw > 52 else 1
            rows = max(1, round(ch / 84.0)) if ch > 108 else 1
            step_w = cw / cols
            step_h = ch / rows
            for r in range(rows):
                for c in range(cols):
                    boxes.append((int(x + c * step_w), int(y + r * step_h), max(22, int(step_w * 0.92)), max(48, int(step_h * 0.92))))
        elif area <= (w * h * 0.18) and 0.25 <= (cw / max(1, ch)) <= 1.25:
            boxes.append((x, y, cw, ch))
    return _nms_boxes(boxes, iou_thresh=0.32)


def classify_crowd(
    detected_count: int,
    other_objects: List[str],
    red_pct: float = 0.0,
    blue_pct: float = 100.0,
) -> Dict[str, Any]:
    """Classify crowd severity using BOTH headcount and Blue (clear) vs Red (occupied) spatial heatmap ratio."""
    if detected_count == 0:
        obj_note = f" Detected non-crowd object(s): {', '.join(other_objects[:4])}." if other_objects else ""
        return {
            "crowd_level": "FLAGGED",
            "crowd_label": "FLAGGED: Not a Crowd Image (0 People)",
            "crowd_detail": f"Random / non-crowd picture flagged automatically — 0 people detected (100% Blue clear space).{obj_note}",
            "flagged": True,
            "severity": "flagged",
        }
    if detected_count <= 7 or (blue_pct >= 88.0 and detected_count <= 18):
        return {
            "crowd_level": "NOT_CROWDED",
            "crowd_label": "Not Crowded — Free Flow",
            "crowd_detail": f"Low spatial occupancy ({detected_count} people · {blue_pct:.1f}% Blue clear space vs {red_pct:.1f}% Red occupied). Comfortable flow (Fruin LoS A/B).",
            "flagged": False,
            "severity": "clear",
        }
    if red_pct >= 46.0 and detected_count >= 16:
        return {
            "crowd_level": "HEAVILY_CROWDED",
            "crowd_label": "Heavily Crowded — High Congestion Risk!",
            "crowd_detail": f"Dense packed crowd ({detected_count} people · {red_pct:.1f}% Red occupied vs only {blue_pct:.1f}% Blue clear space). High bottleneck risk (Fruin LoS E/F).",
            "flagged": False,
            "severity": "heavy",
        }
    return {
        "crowd_level": "DECENTLY_CROWDED",
        "crowd_label": "Medium / Moderately Crowded — Clear Space Available",
        "crowd_detail": f"Spread-out / medium density ({detected_count} people · {blue_pct:.1f}% Blue clear space exceeds {red_pct:.1f}% Red occupied). Zoomed-out or moderate flow (Fruin LoS C/D).",
        "flagged": False,
        "severity": "moderate",
    }


def _yolo_sahi_detect(yolo, img: np.ndarray) -> Tuple[List[Tuple[int, int, int, int, float]], List[str]]:
    """Two-stage multi-scale SAHI tiled YOLOv8 inference so dense top-half & foreground crowds are both detected."""
    h, w = img.shape[:2]
    all_boxes: List[List[float]] = []
    all_scores: List[float] = []
    other_objects: List[str] = []

    # Stage 1: Full-frame + 2x2 overlapping tiles at conf=0.16 (guards against false positives on random non-crowd photos)
    r_full = yolo.predict(img, imgsz=1280, conf=0.16, iou=0.50, max_det=300, verbose=False)[0]
    names = r_full.names or {}
    for box in r_full.boxes:
        cls_id = int(box.cls[0])
        conf = float(box.conf[0])
        x1, y1, x2, y2 = box.xyxy[0].tolist()
        if cls_id == 0:
            all_boxes.append([x1, y1, max(1.0, x2 - x1), max(1.0, y2 - y1)])
            all_scores.append(conf)
        elif conf >= 0.30:
            lbl = names.get(cls_id, str(cls_id))
            if lbl not in other_objects:
                other_objects.append(lbl)

    s1_patches, s1_offsets = [], []
    for r in range(2):
        for c in range(2):
            ty1 = int(r * h * 0.42)
            ty2 = min(h, int(ty1 + h * 0.58))
            tx1 = int(c * w * 0.42)
            tx2 = min(w, int(tx1 + w * 0.58))
            if ty2 > ty1 and tx2 > tx1:
                s1_patches.append(img[ty1:ty2, tx1:tx2])
                s1_offsets.append((tx1, ty1))

    if s1_patches:
        s1_preds = yolo.predict(s1_patches, imgsz=640, conf=0.16, iou=0.50, max_det=300, verbose=False)
        for res, (ox, oy) in zip(s1_preds, s1_offsets):
            for box in res.boxes:
                if int(box.cls[0]) == 0:
                    x1, y1, x2, y2 = box.xyxy[0].tolist()
                    bw, bh = x2 - x1, y2 - y1
                    if bw > 4 and bh > 6:
                        all_boxes.append([ox + x1, oy + y1, bw, bh])
                        all_scores.append(float(box.conf[0]))

    s1_idx = cv2.dnn.NMSBoxes(all_boxes, all_scores, 0.16, 0.45) if all_boxes else []
    s1_count = len(s1_idx)

    # Stage 2: When >= 4 people confirmed, run dense 3x3 + focused upper-half 4x2 SAHI tiles
    if s1_count >= 4:
        s2_patches, s2_offsets = [], []
        for r in range(3):
            for c in range(3):
                ty1 = int(r * h * 0.25)
                ty2 = min(h, int(ty1 + h * 0.50))
                tx1 = int(c * w * 0.25)
                tx2 = min(w, int(tx1 + w * 0.50))
                if ty2 > ty1 and tx2 > tx1:
                    s2_patches.append(img[ty1:ty2, tx1:tx2])
                    s2_offsets.append((tx1, ty1))
        for r in range(2):
            for c in range(4):
                ty1 = int(r * h * 0.24)
                ty2 = min(h, int(ty1 + h * 0.34))
                tx1 = int(c * w * 0.21)
                tx2 = min(w, int(tx1 + w * 0.36))
                if ty2 > ty1 and tx2 > tx1:
                    s2_patches.append(img[ty1:ty2, tx1:tx2])
                    s2_offsets.append((tx1, ty1))

        if s2_patches:
            s2_preds = yolo.predict(s2_patches, imgsz=640, conf=0.085, iou=0.50, max_det=300, verbose=False)
            max_tile_area = w * h * 0.20
            for res, (ox, oy) in zip(s2_preds, s2_offsets):
                for box in res.boxes:
                    if int(box.cls[0]) == 0:
                        x1, y1, x2, y2 = box.xyxy[0].tolist()
                        bw, bh = x2 - x1, y2 - y1
                        if bw > 4 and bh > 6 and (bw * bh) <= max_tile_area:
                            all_boxes.append([ox + x1, oy + y1, bw, bh])
                            all_scores.append(float(box.conf[0]))

    final_idx = cv2.dnn.NMSBoxes(all_boxes, all_scores, 0.085, 0.46) if all_boxes else []
    flat = final_idx.flatten().tolist() if len(final_idx) else []
    person_boxes = [
        (int(round(all_boxes[i][0])), int(round(all_boxes[i][1])), int(round(all_boxes[i][2])), int(round(all_boxes[i][3])), float(all_scores[i]))
        for i in flat
    ]
    return person_boxes, other_objects


def analyze_crowd_image(
    image_bytes: bytes,
    zone_area_sqm: float = 210.0,
    is_synthetic_sample: bool = False,
) -> Dict[str, Any]:
    """Detect people via Multi-Scale Tiled YOLOv8-SAHI (with synthetic CCTV fallback), classify crowd level, and render heatmap."""
    arr = np.frombuffer(image_bytes, dtype=np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError("Could not decode image bytes.")

    h, w = img.shape[:2]
    if w > 1600:
        scale = 1600.0 / w
        img = cv2.resize(img, (1600, int(h * scale)), interpolation=cv2.INTER_AREA)
        h, w = img.shape[:2]

    person_boxes: List[Tuple[int, int, int, int, float]] = []
    other_objects: List[str] = []

    yolo, detector_used = _get_yolo()
    if yolo is not None and not is_synthetic_sample:
        person_boxes, other_objects = _yolo_sahi_detect(yolo, img)
    else:
        detector_used = "OpenCV-Contour (Sample CCTV)"
        for (x, y, bw, bh) in _synthetic_silhouette_detect(img):
            person_boxes.append((x, y, bw, bh, 0.85))

    # Build calibrated Red (occupied) vs Blue (clear space) spatial thermal heatmap
    occ = np.zeros((h, w), dtype=np.float32)
    for (x, y, bw, bh, _) in person_boxes:
        pad_x = max(2, int(bw * 0.22))
        pad_y = max(2, int(bh * 0.14))
        x1, y1 = max(0, x - pad_x), max(0, y - pad_y)
        x2, y2 = min(w, x + bw + pad_x), min(h, y + bh + pad_y)
        cv2.rectangle(occ, (x1, y1), (x2, y2), 1.0, -1)

    if person_boxes:
        k = max(15, int(min(h, w) * 0.045) | 1)
        heat = cv2.GaussianBlur(occ, (k, k), 0)
        heat = np.clip(heat * 1.18, 0.0, 1.0)
        red_pct = round(float(np.mean(heat >= 0.42) * 100.0), 1)
        blue_pct = round(max(0.0, 100.0 - red_pct), 1)
        heat_u8 = np.uint8(heat * 255)
        heatmap_color = cv2.applyColorMap(heat_u8, cv2.COLORMAP_JET)
        overlay = cv2.addWeighted(img, 0.58, heatmap_color, 0.42, 0)
    else:
        red_pct = 0.0
        blue_pct = 100.0
        overlay = img.copy()

    detected_count = len(person_boxes)
    cls = classify_crowd(detected_count, other_objects, red_pct=red_pct, blue_pct=blue_pct)

    box_color = (50, 60, 240) if cls["severity"] == "heavy" else (245, 170, 20) if cls["severity"] == "moderate" else (30, 195, 130)
    thickness = 1 if detected_count > 30 else 2
    for idx, (x, y, bw, bh, conf) in enumerate(person_boxes, 1):
        cv2.rectangle(overlay, (x, y), (x + bw, y + bh), box_color, thickness)
        if detected_count <= 30:
            cv2.putText(overlay, f"P{idx}", (x, max(15, y - 4)), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (255, 255, 255), 1, cv2.LINE_AA)

    if w > 1100:
        out_scale = 1100.0 / w
        overlay = cv2.resize(overlay, (1100, int(h * out_scale)), interpolation=cv2.INTER_AREA)
        h, w = overlay.shape[:2]

    # Banner on image
    banner_col = (30, 30, 180) if cls["flagged"] or cls["severity"] == "heavy" else (180, 110, 10) if cls["severity"] == "moderate" else (25, 130, 75)
    cv2.rectangle(overlay, (0, h - 42), (w, h), banner_col, -1)
    cv2.putText(
        overlay,
        f"{cls['crowd_label']} | {detected_count} pax | Red: {red_pct:.0f}% | Blue Clear: {blue_pct:.0f}% ({detector_used})",
        (14, h - 15),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.48,
        (255, 255, 255),
        1,
        cv2.LINE_AA,
    )

    # Spatial zoom-aware density estimate (pax/m^2 scales with Red spatial fill so zoomed-out plazas don't blow up)
    fov_density = round((red_pct / 100.0) * 2.65, 3) if detected_count > 0 else 0.0
    estimated_zone_pax = round(fov_density * zone_area_sqm)

    ok, encoded = cv2.imencode(".jpg", overlay, [int(cv2.IMWRITE_JPEG_QUALITY), 88])
    if not ok:
        raise RuntimeError("Failed to encode annotated image.")
    b64 = base64.b64encode(encoded.tobytes()).decode("ascii")

    return {
        "detected_in_frame": detected_count,
        "detector": detector_used,
        "other_objects": other_objects,
        "red_pct": red_pct,
        "blue_pct": blue_pct,
        "fov_density_pax_sqm": fov_density,
        "estimated_zone_passengers": estimated_zone_pax,
        "annotated_image_data_url": f"data:image/jpeg;base64,{b64}",
        **cls,
    }
