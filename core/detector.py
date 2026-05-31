"""
core/detector.py — Triple AI Detection Pipeline

Responsibility:
  - Load AI engines in priority order (YOLO > Keras > OpenCV)
  - Run detection + QC metric computation on a single frame
  - Draw HUD overlay on frames
  - Manage webcam and generate MJPEG stream frames
  - Hold shared scan state (lot number, current fruit, last result)

AI Priority:
  Tier 1: YOLOv8     — models/best.pt (from Roboflow training)
  Tier 2: MobileNetV2— models/fruit_classifier.h5 (local training)
  Tier 3: OpenCV HSV — Heuristic fallback (always available)
"""

import math
import time
import threading
import numpy as np
import cv2

import config
from core.grader    import calculate_grade
from core.simulator import generate_sim_frame

# ══════════════════════════════════════════════════════════════
# GLOBAL AI STATE (module-level singletons)
# ══════════════════════════════════════════════════════════════
_model_yolo   = None
_model_keras  = None
_class_labels: dict = {}
_active_engine = "OpenCV Heuristic"

_camera      = None
_camera_lock = threading.Lock()


# ══════════════════════════════════════════════════════════════
# SCAN STATE — shared between camera thread and Flask routes
# ══════════════════════════════════════════════════════════════
class ScanState:
    """Thread-safe container for live scan settings and last result."""

    def __init__(self):
        self.lock          = threading.Lock()
        self.lot_number    = "LOT-001"
        self.current_fruit = "Apple"
        self.condition     = "Healthy"
        self.sim_mode      = True
        self.last_result   = {
            "name":           "Waiting...",
            "confidence":     0.0,
            "ripeness":       0,
            "colour":         0,
            "defects":        0,
            "foreign_matter": 0,
            "grade":          "—",
            "tip":            "Arahkan bahan baku ke kamera untuk memulai inspeksi QC.",
            "ai_engine":      "OpenCV Heuristic",
            "lot_number":     "LOT-001",
        }


_state = ScanState()


def get_state() -> ScanState:
    """Return the global ScanState singleton."""
    return _state


def get_engine() -> str:
    """Return the name of the currently active AI engine."""
    return _active_engine


# ══════════════════════════════════════════════════════════════
# ENGINE LOADER
# ══════════════════════════════════════════════════════════════
def load_engines() -> None:
    """
    Attempt to load AI engines in priority order.
    Falls back gracefully to the next tier if loading fails.
    """
    global _model_yolo, _model_keras, _class_labels, _active_engine

    # ── Tier 1: YOLOv8 ───────────────────────────────────────
    if config.YOLO_MODEL_PATH and __import__("os").path.exists(config.YOLO_MODEL_PATH):
        try:
            from ultralytics import YOLO
            print("[Detector] Loading YOLOv8 engine...")
            _model_yolo    = YOLO(config.YOLO_MODEL_PATH)
            _active_engine = "YOLOv8 Deep Learning"
            print("=" * 54)
            print("  [OK] YOLOv8 LOADED -- models/best.pt")
            print(f"  Classes: {list(_model_yolo.names.values())}")
            print("=" * 54)
            return
        except Exception as e:
            print(f"[Detector] YOLOv8 failed to load: {e}")

    # ── Tier 2: MobileNetV2 / Keras ───────────────────────────
    import os
    if (os.path.exists(config.KERAS_MODEL_PATH) and
            os.path.exists(config.KERAS_LABELS_PATH)):
        try:
            import json
            import tensorflow as tf

            with open(config.KERAS_LABELS_PATH) as f:
                raw = json.load(f)
                _class_labels = {int(k): v for k, v in raw.items()}

            _model_keras   = tf.keras.models.load_model(config.KERAS_MODEL_PATH)
            _active_engine = "MobileNetV2 (Keras)"
            print("=" * 54)
            print("  [OK] MobileNetV2 LOADED -- models/fruit_classifier.h5")
            print(f"  Classes: {list(_class_labels.values())}")
            print("=" * 54)
            return
        except Exception as e:
            print(f"[Detector] MobileNetV2 failed to load: {e}")

    # ── Tier 3: OpenCV Heuristic (always available) ───────────
    _active_engine = "OpenCV Heuristic"
    print("=" * 54)
    print("  [INFO] OpenCV Heuristic Fallback ACTIVE")
    print("  Place models/best.pt to enable YOLOv8 engine.")
    print("=" * 54)


# ══════════════════════════════════════════════════════════════
# CAMERA MANAGER
# ══════════════════════════════════════════════════════════════
def init_camera() -> None:
    """Open the default webcam. Falls back to simulator if unavailable."""
    global _camera
    try:
        cap = cv2.VideoCapture(config.CAMERA_INDEX)
        if cap.isOpened():
            _camera = cap
            with _state.lock:
                _state.sim_mode = False
            print("[Camera] Webcam detected and active.")
        else:
            cap.release()
            print("[Camera] No webcam found — simulator mode active.")
    except Exception as e:
        print(f"[Camera] Error opening camera: {e} — simulator active.")


# ══════════════════════════════════════════════════════════════
# INTERNAL HELPERS
# ══════════════════════════════════════════════════════════════

# ── Fruit name prettifier ─────────────────────────────────────
_NAME_MAP = {
    "apel": "Apple",   "jeruk": "Orange",  "bayam": "Spinach",
    "jamur": "Mushroom", "banana": "Banana", "apple": "Apple",
    "orange": "Orange", "spinach": "Spinach", "mushroom": "Mushroom",
    "fresh_apple": "Fresh Apple",   "rotten_apple": "Rotten Apple",
    "fresh_banana": "Fresh Banana", "rotten_banana": "Rotten Banana",
    "fresh_orange": "Fresh Orange", "rotten_orange": "Rotten Orange",
    "freshoranges": "Fresh Orange", "rottenoranges": "Rotten Orange",
    "freshapples":  "Fresh Apple",  "rottenapples":  "Rotten Apple",
    "freshbananas": "Fresh Banana", "rottenbananas": "Rotten Banana",
}

def _prettify(name: str) -> str:
    return _NAME_MAP.get(name.lower().strip(), name.replace("_", " ").title())


# ── QC Tips database ─────────────────────────────────────────
_QC_TIPS = {
    "Fresh Apple":    "Grade A: Warna merah/hijau optimal. Bebas memar mekanis. Simpan 0-4 C.",
    "Rotten Apple":   "REJECT: Pembusukan terdeteksi. Karantina dan pisahkan dari batch.",
    "Fresh Banana":   "Grade A: Kematangan prima. Simpan terpisah dari produk matang lainnya.",
    "Rotten Banana":  "REJECT: Over-ripening terdeteksi. Tidak memenuhi standar produksi.",
    "Fresh Orange":   "Grade A: Warna jeruk seragam. Kulit bebas lesi dan jamur.",
    "Rotten Orange":  "REJECT: Mold/lesi permukaan terdeteksi. Isolasi untuk audit lot.",
    "Apple":    "Grade A: Konsistensi warna optimal. Bebas dari benda asing dan memar.",
    "Banana":   "Grade A: Tingkat kematangan prima. Simpan terpisah dari buah mentah.",
    "Orange":   "Grade A: Vibransi warna seragam. Periksa tangkai untuk benda asing.",
    "Spinach":  "Grade A: Daun hijau segar seragam. Cuci bersih untuk meluruhkan kotoran.",
    "Mushroom": "Grade B: Periksa tudung dari serpihan spora dan bercak kecokelatan.",
}

def _get_tip(name: str) -> str:
    return _QC_TIPS.get(name, "Inspeksi bahan baku sesuai standar QC Sima Arome.")


# ── Find largest foreground contour ──────────────────────────
def _largest_contour(gray: np.ndarray, hsv: np.ndarray):
    """Return (contour_list, bounding_box) of the largest HSV-foreground object."""
    sat = cv2.split(hsv)[1]
    _, thresh = cv2.threshold(sat, 30, 255, cv2.THRESH_BINARY)
    contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    best, max_area = None, 0
    for c in contours:
        a = cv2.contourArea(c)
        if a > 4000 and a > max_area:
            max_area, best = a, c
    if best is not None:
        x, y, bw, bh = cv2.boundingRect(best)
        return [best], (x, y, bw, bh)
    return [], None


# ── OpenCV HSV classifier ─────────────────────────────────────
def _hsv_classify(mean_h: float, mean_s: float, circularity: float, aspect_ratio: float):
    """Heuristic fruit classification from HSV statistics."""
    name, conf = "Apple", 85.0
    if mean_s > 40:
        if 36 <= mean_h <= 85:
            name = "Spinach"
            conf = round(83 + min(13, (1 - circularity) * 20), 1)
        elif 18 <= mean_h <= 35:
            name = "Banana" if aspect_ratio > 1.3 else "Orange"
            conf = round(87 + min(10, aspect_ratio * 3), 1)
        elif (0 <= mean_h < 18) or (160 <= mean_h <= 180):
            name = "Orange" if (10 < mean_h < 18 and mean_s > 150) else "Apple"
            conf = round(88 + min(9, circularity * 10), 1)
    else:
        name = "Mushroom"
        conf = round(78 + min(15, (1 - circularity) * 15), 1)
    return name, conf


# ── QC metric computation from ROI ───────────────────────────
def _compute_metrics(hsv: np.ndarray, box: tuple, class_name: str) -> tuple:
    """
    Compute (ripeness, colour, defects, foreign_matter) from the HSV region of interest.
    Returns a 4-tuple of integer percentages 0–100.
    """
    bx, by, bw, bh = box
    roi   = hsv[by:by+bh, bx:bx+bw]
    total = max(bw * bh, 1)

    mh, ms = cv2.mean(roi)[:2]
    std_h  = cv2.meanStdDev(roi)[1][0][0]

    # Ripeness — hue distance from optimal maturity spectrum
    key = class_name.lower().replace(" ", "").replace("fresh", "").replace("rotten", "")
    target_h = {"orange": 15, "banana": 26, "spinach": 60, "mushroom": 18}.get(key, 0)
    hue_diff = abs(mh - target_h)
    if hue_diff > 90:
        hue_diff = 180 - hue_diff
    ripeness = max(10, min(100, int(100 - hue_diff * 1.5)))

    # Colour consistency — saturation uniformity
    colour = max(15, min(100, int(100 - std_h * 1.4 - max(0, 100 - ms) * 0.15)))

    # Defects — mold (desaturated bright) + rot (dark reddish)
    mold = cv2.inRange(roi, np.array([0, 0, 120]),    np.array([180, 80, 255]))
    rot1 = cv2.inRange(roi, np.array([0, 30, 20]),    np.array([20, 160, 95]))
    rot2 = cv2.inRange(roi, np.array([165, 30, 20]),  np.array([180, 160, 95]))
    rot  = cv2.bitwise_or(rot1, rot2)
    defects = min(100, int(
        cv2.countNonZero(mold) / total * 100 * 1.8 +
        cv2.countNonZero(rot)  / total * 100 * 2.2
    ))

    # Foreign matter — very dark anomalous particles
    dirt    = cv2.inRange(roi, np.array([0, 0, 0]), np.array([180, 255, 30]))
    foreign = min(100, int(cv2.countNonZero(dirt) / total * 100 * 3.5))

    # Override for rotten class name — ensure metrics reflect poor quality
    if any(kw in class_name.lower() for kw in ("rotten", "busuk", "decay")):
        defects  = max(defects,  35)
        ripeness = min(ripeness, 40)
        foreign  = max(foreign,  10)

    return ripeness, colour, defects, foreign


# ══════════════════════════════════════════════════════════════
# MAIN DETECTION FUNCTION
# ══════════════════════════════════════════════════════════════
def detect(frame: np.ndarray) -> dict:
    """
    Run the full detection + QC pipeline on a single BGR frame.

    The function modifies `frame` in-place (draws YOLO bounding boxes).
    All QC metrics are computed from the final detection.

    Returns:
        dict with keys: name, confidence, ripeness, colour, defects,
                        foreign_matter, grade, tip, ai_engine, lot_number, box
    """
    hsv  = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

    with _state.lock:
        default_fruit = _state.current_fruit

    detected_name = default_fruit
    confidence    = 85.0
    box           = None

    # ── Tier 1: YOLOv8 ───────────────────────────────────────
    if _model_yolo is not None:
        results = _model_yolo(frame, verbose=False, conf=0.35)
        for r in results:
            if len(r.boxes) > 0:
                best_idx  = r.boxes.conf.argmax().item()
                b         = r.boxes[best_idx]
                x1, y1, x2, y2 = map(int, b.xyxy[0].tolist())
                raw_name  = _model_yolo.names[int(b.cls[0])]
                detected_name = _prettify(raw_name)
                confidence    = round(float(b.conf[0]) * 100, 1)
                box           = (x1, y1, x2 - x1, y2 - y1)

                # Draw YOLO box
                col = (60, 220, 60)  if "fresh"  in raw_name.lower() else \
                      (60,  60, 220) if "rotten" in raw_name.lower() else \
                      (242, 140, 40)
                cv2.rectangle(frame, (x1, y1), (x2, y2), col, 2)
                cv2.rectangle(frame, (x1, y1 - 24), (x2, y1), col, -1)
                cv2.putText(frame, f"{detected_name} {confidence}%",
                            (x1 + 5, y1 - 7), cv2.FONT_HERSHEY_SIMPLEX,
                            0.5, (0, 0, 0), 2, cv2.LINE_AA)

    # ── Tier 2: MobileNetV2 / Keras ───────────────────────────
    elif _model_keras is not None:
        _, box = _largest_contour(gray, hsv)
        if box:
            bx, by, bw, bh = box
            try:
                crop    = frame[by:by+bh, bx:bx+bw]
                resized = cv2.resize(crop, (224, 224)).astype(np.float32) / 255.0
                preds   = _model_keras.predict(np.expand_dims(resized, 0), verbose=0)
                idx     = int(np.argmax(preds[0]))
                conf_v  = float(preds[0][idx])
                if conf_v > 0.35:
                    detected_name = _prettify(_class_labels.get(idx, "Apple"))
                    confidence    = round(conf_v * 100, 1)
            except Exception as e:
                print(f"[Detector] Keras prediction error: {e}")

    # ── Tier 3: OpenCV HSV Heuristic ─────────────────────────
    else:
        contours, box = _largest_contour(gray, hsv)
        if box and contours:
            bx, by, bw, bh = box
            mask = np.zeros(gray.shape, np.uint8)
            cv2.drawContours(mask, contours, -1, 255, -1)
            mh, ms = cv2.mean(hsv, mask=mask)[:2]
            per    = cv2.arcLength(contours[0], True)
            circ   = (4 * math.pi * cv2.contourArea(contours[0])) / (per**2) if per > 0 else 0
            ar     = float(bw) / bh if bh > 0 else 1
            detected_name, confidence = _hsv_classify(mh, ms, circ, ar)
            # Visual contour outline
            cv2.drawContours(frame, contours, -1, (255, 255, 255), 1, cv2.LINE_AA)

    # ── QC Metrics & Grade ────────────────────────────────────
    ripeness, colour, defects, foreign = 88, 85, 0, 0
    if box:
        ripeness, colour, defects, foreign = _compute_metrics(hsv, box, detected_name)

    grade = calculate_grade(ripeness, colour, defects, foreign, detected_name)
    tip   = _get_tip(detected_name)

    with _state.lock:
        lot = _state.lot_number

    return {
        "name":           detected_name,
        "confidence":     confidence,
        "ripeness":       ripeness,
        "colour":         colour,
        "defects":        defects,
        "foreign_matter": foreign,
        "grade":          grade,
        "tip":            tip,
        "ai_engine":      _active_engine,
        "lot_number":     lot,
        "box":            box,
    }


# ══════════════════════════════════════════════════════════════
# HUD OVERLAY
# ══════════════════════════════════════════════════════════════
def draw_hud(frame: np.ndarray, det: dict) -> None:
    """Draw QC HUD (corners, scan line, grade badge, labels) on frame in-place."""
    h, w = frame.shape[:2]

    # Semi-transparent darkening
    overlay = frame.copy()
    cv2.rectangle(overlay, (0, 0), (w, h), (10, 10, 15), -1)
    cv2.addWeighted(overlay, 0.28, frame, 0.72, 0, frame)

    # Scan zone
    box = det.get("box")
    if box:
        bx, by, bw, bh = box
    else:
        bw, bh = int(w * 0.55), int(h * 0.62)
        bx = (w - bw) // 2
        by = (h - bh) // 2

    # Animated corner brackets
    d, t = 22, 2
    for px, py in [(bx, by), (bx+bw, by), (bx, by+bh), (bx+bw, by+bh)]:
        sx = 1 if px == bx else -1
        sy = 1 if py == by else -1
        cv2.line(frame, (px, py), (px + sx*d, py),      (242, 140, 40), t, cv2.LINE_AA)
        cv2.line(frame, (px, py), (px, py + sy*d), (242, 140, 40), t, cv2.LINE_AA)

    # Animated scan line
    scan_y = int(by + (math.sin(time.time() * 2.8) + 1) / 2 * bh)
    cv2.line(frame, (bx, scan_y), (bx+bw, scan_y), (242, 140, 40), 1, cv2.LINE_AA)

    # Grade badge (bottom-right of scan zone)
    grade  = det.get("grade", "?")
    gc     = {"A": (46,204,113), "B": (52,168,235), "C": (230,165,25),
              "REJECT": (231,60,60)}.get(grade, (150, 150, 150))
    cv2.rectangle(frame, (bx+bw-90, by+bh-34), (bx+bw, by+bh), gc, -1)
    cv2.putText(frame, f"GRADE {grade}",
                (bx+bw-86, by+bh-12), cv2.FONT_HERSHEY_SIMPLEX,
                0.5, (0, 0, 0), 2, cv2.LINE_AA)

    # Top label bar
    label = f"{det['name'].upper()} | {det['confidence']}% | {det['ai_engine']}"
    cv2.rectangle(frame, (bx, by-26), (bx+bw, by), (18, 18, 26), -1)
    cv2.putText(frame, label, (bx+6, by-9),
                cv2.FONT_HERSHEY_SIMPLEX, 0.37, (200, 200, 200), 1, cv2.LINE_AA)

    # Bottom status bar
    cv2.rectangle(frame, (0, h-30), (w, h), (12, 12, 18), -1)
    cv2.putText(
        frame,
        f"FruitGuard AI // LOT: {det.get('lot_number','?')} | {det['ai_engine'].upper()}",
        (12, h-11), cv2.FONT_HERSHEY_SIMPLEX, 0.32, (120, 120, 140), 1, cv2.LINE_AA,
    )


# ══════════════════════════════════════════════════════════════
# MJPEG FRAME GENERATOR
# ══════════════════════════════════════════════════════════════
def frame_generator():
    """
    Infinite generator that yields MJPEG boundary-encoded JPEG frames.
    Used directly by the Flask /video_feed route.
    """
    global _camera

    while True:
        with _camera_lock:
            frame = None

            with _state.lock:
                sim   = _state.sim_mode
                cf    = _state.current_fruit
                cond  = _state.condition

            # Try real camera
            if _camera is not None and not sim:
                ok, raw = _camera.read()
                if ok:
                    frame = cv2.resize(
                        cv2.flip(raw, 1),
                        (config.FRAME_WIDTH, config.FRAME_HEIGHT),
                    )
                else:
                    _camera.release()
                    _camera = None

            # Fallback to simulator
            if frame is None:
                frame = generate_sim_frame(
                    cf, cond, config.FRAME_WIDTH, config.FRAME_HEIGHT
                )

            # Run detection pipeline
            result = detect(frame)
            with _state.lock:
                _state.last_result = result

            # Draw HUD on frame
            draw_hud(frame, result)

            # Encode to JPEG
            _, buf = cv2.imencode(
                ".jpg", frame,
                [int(cv2.IMWRITE_JPEG_QUALITY), config.JPEG_QUALITY],
            )

        yield (
            b"--frame\r\n"
            b"Content-Type: image/jpeg\r\n\r\n"
            + buf.tobytes()
            + b"\r\n"
        )

        time.sleep(1.0 / config.FRAME_RATE)
