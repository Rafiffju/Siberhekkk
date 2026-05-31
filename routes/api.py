"""
routes/api.py — Detection & Control API Endpoints

All routes are thin: they delegate all business logic to core/detector.py.
No AI or CV code lives here.

Endpoints:
  GET  /api/engine           → Active AI engine name
  GET  /api/current          → Latest detection result
  POST /api/set_lot          → Set lot number for traceability
  POST /api/select_fruit     → Simulator calibration: set fruit type
  POST /api/select_condition → Simulator calibration: set condition
  POST /api/toggle_mode      → Toggle real camera / simulator
  POST /api/upload           → Analyse a single uploaded image
  GET  /api/stats            → Dashboard QC statistics
"""

import time
import numpy as np
import cv2
from flask import Blueprint, jsonify, request

import config
from core import detector
from routes.history import load_db

api_bp = Blueprint("api", __name__, url_prefix="/api")


# ── Engine info ───────────────────────────────────────────────
@api_bp.route("/engine")
def get_engine():
    return jsonify({"engine": detector.get_engine()})


# ── Live detection result ─────────────────────────────────────
@api_bp.route("/current")
def current():
    state = detector.get_state()
    with state.lock:
        return jsonify(state.last_result)


# ── Lot number (traceability) ─────────────────────────────────
@api_bp.route("/set_lot", methods=["POST"])
def set_lot():
    lot = (request.json or {}).get("lot_number", "").strip()
    if not lot:
        return jsonify({"status": "error", "message": "Lot number is required"}), 400
    state = detector.get_state()
    with state.lock:
        state.lot_number = lot
    return jsonify({"status": "success", "lot_number": lot})


# ── Simulator calibration controls ───────────────────────────
_VALID_FRUITS = [
    "Apple", "Banana", "Orange", "Spinach", "Mushroom",
    "Fresh Apple", "Rotten Apple",
    "Fresh Banana", "Rotten Banana",
    "Fresh Orange", "Rotten Orange",
]

@api_bp.route("/select_fruit", methods=["POST"])
def select_fruit():
    fruit = (request.json or {}).get("fruit", "")
    if fruit not in _VALID_FRUITS:
        return jsonify({"status": "error", "message": "Unknown fruit"}), 400
    state = detector.get_state()
    with state.lock:
        state.current_fruit = fruit
    return jsonify({"status": "success", "fruit": fruit})


_VALID_CONDITIONS = ["Healthy", "Mild Mold", "Rotten Bruise", "Severely Decayed"]

@api_bp.route("/select_condition", methods=["POST"])
def select_condition():
    cond = (request.json or {}).get("condition", "")
    if cond not in _VALID_CONDITIONS:
        return jsonify({"status": "error", "message": "Invalid condition"}), 400
    state = detector.get_state()
    with state.lock:
        state.condition = cond
    return jsonify({"status": "success", "condition": cond})


@api_bp.route("/toggle_mode", methods=["POST"])
def toggle_mode():
    sim = bool((request.json or {}).get("simulation", False))
    state = detector.get_state()
    with state.lock:
        state.sim_mode = sim
    return jsonify({"status": "success", "simulation_mode": sim})


# ── Static image upload & analysis ───────────────────────────
@api_bp.route("/upload", methods=["POST"])
def upload():
    """
    Accept a multipart image upload, run the detection pipeline,
    and return the full QC result as JSON.
    """
    if "image" not in request.files:
        return jsonify({"status": "error", "message": "No image file in request"}), 400

    file  = request.files["image"]
    npimg = np.frombuffer(file.read(), np.uint8)
    frame = cv2.imdecode(npimg, cv2.IMREAD_COLOR)

    if frame is None:
        return jsonify({"status": "error", "message": "Invalid or corrupt image"}), 400

    frame  = cv2.resize(frame, (config.FRAME_WIDTH, config.FRAME_HEIGHT))
    result = detector.detect(frame)
    result.pop("box", None)  # Box coordinates not needed in JSON response

    return jsonify({"status": "success", "result": result})


# ── Dashboard statistics ──────────────────────────────────────
@api_bp.route("/stats")
def stats():
    """Aggregate inspection history into dashboard KPI metrics."""
    history = load_db()
    total   = len(history)

    grade_counts = {"A": 0, "B": 0, "C": 0, "REJECT": 0}
    fruit_counts: dict = {}

    for entry in history:
        grade = entry.get("grade", "—")
        if grade in grade_counts:
            grade_counts[grade] += 1
        name = entry.get("name", "Unknown")
        fruit_counts[name] = fruit_counts.get(name, 0) + 1

    reject_rate = round(grade_counts["REJECT"] / total * 100, 1) if total else 0.0
    pass_rate   = round(100.0 - reject_rate, 1)
    top_fruit   = max(fruit_counts, key=fruit_counts.get) if fruit_counts else "—"

    return jsonify({
        "total_inspections": total,
        "grade_counts":      grade_counts,
        "reject_rate":       reject_rate,
        "pass_rate":         pass_rate,
        "top_fruit":         top_fruit,
        "active_engine":     detector.get_engine(),
        "fruit_counts":      fruit_counts,
    })
