"""
routes/history.py — Inspection History CRUD Endpoints

Data is persisted in data/db.json (path set in config.py).
The load_db / save_db functions are importable by other modules
(e.g., routes/api.py uses load_db for /api/stats).

Endpoints:
  GET  /api/history           → Full history list (newest first)
  POST /api/history           → Log current scan state as new entry
  DELETE /api/history/<id>    → Delete a single entry by ID
  POST /api/history/clear     → Wipe all history
"""

import json
import time
from flask import Blueprint, jsonify, request

import config
from core import detector

history_bp = Blueprint("history", __name__, url_prefix="/api/history")


# ══════════════════════════════════════════════════════════════
# DATA ACCESS LAYER  (simple JSON file store)
# ══════════════════════════════════════════════════════════════
def load_db() -> list:
    """Read and return all history entries from db.json."""
    try:
        with open(config.DB_PATH, "r") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return []


def save_db(entries: list) -> bool:
    """Persist entries to db.json. Returns True on success."""
    try:
        with open(config.DB_PATH, "w") as f:
            json.dump(entries, f, indent=2)
        return True
    except Exception as e:
        print(f"[History] Failed to save db: {e}")
        return False


def _init_db() -> None:
    """Ensure db.json exists and is valid on startup."""
    import os
    if not os.path.exists(config.DB_PATH):
        save_db([])


_init_db()


# ══════════════════════════════════════════════════════════════
# ROUTES
# ══════════════════════════════════════════════════════════════
@history_bp.route("", methods=["GET"])
def get_history():
    """Return full history list (newest first)."""
    return jsonify(load_db())


@history_bp.route("", methods=["POST"])
def log_entry():
    """
    Snapshot the current detection state and append it as a new
    history entry with a timestamp and unique millisecond ID.
    """
    state = detector.get_state()
    with state.lock:
        entry = {k: v for k, v in state.last_result.items() if k != "box"}

    entry["id"]        = int(time.time() * 1000)
    entry["timestamp"] = time.strftime("%Y-%m-%d %H:%M:%S")

    history = load_db()
    history.insert(0, entry)

    # Trim to maximum configured history size
    if len(history) > config.MAX_HISTORY:
        history = history[: config.MAX_HISTORY]

    if save_db(history):
        return jsonify({"status": "success", "entry": entry}), 201
    return jsonify({"status": "error", "message": "Failed to save entry"}), 500


@history_bp.route("/clear", methods=["POST"])
def clear_history():
    """Delete all history entries."""
    if save_db([]):
        return jsonify({"status": "success", "message": "All history cleared"})
    return jsonify({"status": "error", "message": "Failed to clear history"}), 500


@history_bp.route("/<int:entry_id>", methods=["DELETE"])
def delete_entry(entry_id: int):
    """Delete a single history entry by its millisecond ID."""
    history = load_db()
    updated = [e for e in history if e.get("id") != entry_id]

    if len(updated) == len(history):
        return jsonify({"status": "error", "message": "Entry not found"}), 404

    if save_db(updated):
        return jsonify({"status": "success"})
    return jsonify({"status": "error", "message": "Failed to save"}), 500
