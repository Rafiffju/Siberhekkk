"""
scripts/train_keras.py — MobileNetV2 Local Training Script

Trains a MobileNetV2 Transfer Learning model on images stored in
data/training/ (one sub-folder per class).

Folder structure required:
  data/training/
  ├── fresh_apple/      <- fresh apple images
  ├── rotten_apple/     <- rotten apple images
  ├── fresh_banana/
  ├── rotten_banana/
  └── ...

After training, the script writes:
  models/fruit_classifier.h5   <- Trained Keras model
  models/class_labels.json     <- Class index → name mapping

Usage:
  python scripts/train_keras.py
"""

import os, sys, json, time

# Ensure we run from project root
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import config

# ── Validate dataset directory ────────────────────────────────
DATASET_DIR   = config.TRAINING_DIR
MODEL_OUT     = config.KERAS_MODEL_PATH
LABELS_OUT    = config.KERAS_LABELS_PATH

print("=" * 60)
print("  FruitGuard AI -- MobileNetV2 Training Console")
print("  Powered by TensorFlow + Transfer Learning")
print("=" * 60)

if not os.path.exists(DATASET_DIR):
    print(f"\n[ERROR] Dataset directory not found: {DATASET_DIR}")
    print("  Create sub-folders in data/training/ for each class.")
    sys.exit(1)

classes = sorted([
    d for d in os.listdir(DATASET_DIR)
    if os.path.isdir(os.path.join(DATASET_DIR, d))
])
num_classes = len(classes)

print(f"\n[STEP 1] Scanned {num_classes} classes in data/training/:")
for i, cls in enumerate(classes, 1):
    count = len(os.listdir(os.path.join(DATASET_DIR, cls)))
    print(f"   {i:2}. [{cls.upper()}] : {count} images")

if num_classes < 2:
    print("[ERROR] Need at least 2 classes to train a classifier.")
    sys.exit(1)

# Save class label mapping
os.makedirs(os.path.dirname(LABELS_OUT), exist_ok=True)
label_map = {i: cls for i, cls in enumerate(classes)}
with open(LABELS_OUT, "w") as f:
    json.dump(label_map, f, indent=2)
print(f"\n  Class labels saved to: {LABELS_OUT}")

# ── Data augmentation pipeline ────────────────────────────────
import tensorflow as tf
from tensorflow.keras.preprocessing.image import ImageDataGenerator
from tensorflow.keras.applications import MobileNetV2
from tensorflow.keras.layers import Dense, GlobalAveragePooling2D, Dropout
from tensorflow.keras.models import Model
from tensorflow.keras.callbacks import EarlyStopping

print("\n[STEP 2] Setting up data augmentation pipeline...")

datagen = ImageDataGenerator(
    rescale          = 1.0 / 255,
    rotation_range   = 35,
    width_shift_range= 0.15,
    height_shift_range=0.15,
    shear_range      = 0.15,
    zoom_range       = 0.15,
    horizontal_flip  = True,
    vertical_flip    = True,
    fill_mode        = "nearest",
    validation_split = 0.20,
)

train_gen = datagen.flow_from_directory(
    DATASET_DIR,
    target_size  = (224, 224),
    batch_size   = 8,
    class_mode   = "categorical",
    subset       = "training",
    shuffle      = True,
)

val_gen = datagen.flow_from_directory(
    DATASET_DIR,
    target_size  = (224, 224),
    batch_size   = 8,
    class_mode   = "categorical",
    subset       = "validation",
    shuffle      = False,
)

# ── Build model with transfer learning ────────────────────────
print("\n[STEP 3] Building MobileNetV2 + custom classification head...")

base = MobileNetV2(weights="imagenet", include_top=False, input_shape=(224, 224, 3))
for layer in base.layers:
    layer.trainable = False  # Freeze ImageNet weights

x = GlobalAveragePooling2D()(base.output)
x = Dense(128, activation="relu")(x)
x = Dropout(0.30)(x)
output = Dense(num_classes, activation="softmax")(x)

model = Model(inputs=base.input, outputs=output)
model.compile(
    optimizer = tf.keras.optimizers.Adam(learning_rate=0.0005),
    loss      = "categorical_crossentropy",
    metrics   = ["accuracy"],
)

print(f"  Total params  : {model.count_params():,}")
print(f"  Trainable params: {sum(tf.size(v).numpy() for v in model.trainable_variables):,}")

# ── Train ─────────────────────────────────────────────────────
print("\n[STEP 4] Training (up to 15 epochs with early stopping)...")
t0 = time.time()

history = model.fit(
    train_gen,
    epochs          = 15,
    validation_data = val_gen,
    callbacks       = [EarlyStopping(monitor="val_loss", patience=4,
                                     restore_best_weights=True)],
    verbose         = 1,
)

elapsed = time.time() - t0
print(f"\n  Training finished in {elapsed/60:.1f} minutes.")

# ── Save model ────────────────────────────────────────────────
os.makedirs(os.path.dirname(MODEL_OUT), exist_ok=True)
model.save(MODEL_OUT)
print("\n" + "=" * 60)
print("  [OK] Model saved to: " + MODEL_OUT)
print("  Restart the server to load the new model.")
print("=" * 60)
