"""
scripts/train_yolo.py — YOLOv8 Training Script (Google Colab Ready)

Run this script in Google Colab (with T4 GPU) to train a YOLOv8 model
on your Roboflow fruit quality dataset.

After training, download: runs/detect/train/weights/best.pt
Then place it in:          ../models/best.pt

Usage (Colab):
  !pip install ultralytics roboflow -q
  !python scripts/train_yolo.py
"""

# ── Step 1: Install dependencies ──────────────────────────────
import subprocess, sys

def install(pkg):
    subprocess.check_call([sys.executable, "-m", "pip", "install", pkg, "-q"])

try:
    import ultralytics  # noqa
except ImportError:
    install("ultralytics")

try:
    import roboflow  # noqa
except ImportError:
    install("roboflow")

# ── Step 2: Download dataset from Roboflow ────────────────────
from roboflow import Roboflow

print("=" * 60)
print("  FruitGuard AI -- YOLOv8 Training Pipeline")
print("  Powered by Ultralytics + Roboflow")
print("=" * 60)

# >>>>>> REPLACE WITH YOUR ROBOFLOW EXPORT CODE <<<<<<<
# Go to Roboflow → Export Dataset → YOLOv8 → Show download code
# Paste the generated code block here:

rf = Roboflow(api_key="YOUR_API_KEY_HERE")
project = rf.workspace("YOUR_WORKSPACE").project("YOUR_PROJECT")
version = project.version(1)
dataset = version.download("yolov8")

# ── Step 3: Train YOLOv8 model ────────────────────────────────
from ultralytics import YOLO

print("\n[TRAIN] Starting YOLOv8 training...")
print("[TRAIN] Model: yolov8n.pt (nano — fast, lightweight)")
print("[TRAIN] Epochs: 50 | Image size: 640px")
print("-" * 60)

model = YOLO("yolov8n.pt")  # nano for speed; use yolov8s.pt for higher accuracy

results = model.train(
    data     = f"{dataset.location}/data.yaml",
    epochs   = 50,
    imgsz    = 640,
    patience = 10,    # Stop early if no improvement
    plots    = True,  # Save training graphs
    project  = "runs/detect",
    name     = "train",
)

print("\n" + "=" * 60)
print("  [OK] Training complete!")
print("  Best model saved at: runs/detect/train/weights/best.pt")
print("  Download best.pt and place it in: ../models/best.pt")
print("=" * 60)

# ── Step 4: Quick validation ──────────────────────────────────
print("\n[EVAL] Running validation on test set...")
metrics = model.val()
print(f"  mAP50    : {metrics.box.map50:.3f}")
print(f"  mAP50-95 : {metrics.box.map:.3f}")
print(f"  Precision: {metrics.box.mp:.3f}")
print(f"  Recall   : {metrics.box.mr:.3f}")
