"""
config.py — Single source of truth for all FruitGuard AI settings.
Edit this file to change paths, thresholds, camera index, etc.
"""
import os

# ─── Base Directory ──────────────────────────────────────────
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# ─── AI Model Paths ──────────────────────────────────────────
YOLO_MODEL_PATH   = os.path.join(BASE_DIR, "models", "best.pt")
KERAS_MODEL_PATH  = os.path.join(BASE_DIR, "models", "fruit_classifier.h5")
KERAS_LABELS_PATH = os.path.join(BASE_DIR, "models", "class_labels.json")

# ─── Data Paths ──────────────────────────────────────────────
DB_PATH       = os.path.join(BASE_DIR, "data", "db.json")
TRAINING_DIR  = os.path.join(BASE_DIR, "data", "training")

# ─── QC Grade Thresholds (Sima Arome Standard) ───────────────
# Lower = easier to pass, Higher = stricter QC
GRADE_A = dict(ripeness=80, colour=80, max_defects=5,   max_foreign=3)
GRADE_B = dict(ripeness=65, colour=65, max_defects=15,  max_foreign=8)
GRADE_C = dict(ripeness=45, colour=45, max_defects=25,  max_foreign=15)
# Anything below Grade C → REJECT

# ─── Camera Settings ─────────────────────────────────────────
CAMERA_INDEX  = 0
FRAME_WIDTH   = 640
FRAME_HEIGHT  = 480
FRAME_RATE    = 24      # Target FPS for MJPEG stream
JPEG_QUALITY  = 85      # JPEG compression quality (1-100)

# ─── History Settings ────────────────────────────────────────
MAX_HISTORY   = 100     # Maximum entries stored in db.json

# ─── Flask Settings ──────────────────────────────────────────
FLASK_HOST    = "0.0.0.0"
FLASK_PORT    = 5000
FLASK_DEBUG   = False
