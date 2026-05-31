"""
core/simulator.py — Demo Frame Generator

Generates synthetic OpenCV frames for demo/testing
when no physical webcam is connected.
Completely isolated from AI logic.
"""

import math
import time
import numpy as np
import cv2


def generate_sim_frame(
    fruit_name: str,
    condition:  str,
    width:  int = 640,
    height: int = 480,
) -> np.ndarray:
    """
    Generate a synthetic BGR frame simulating a fruit on a dark background.

    Args:
        fruit_name: One of Apple, Banana, Orange, Spinach, Mushroom, etc.
        condition:  One of Healthy, Mild Mold, Rotten Bruise, Severely Decayed
        width:      Frame width in pixels
        height:     Frame height in pixels

    Returns:
        BGR numpy array of shape (height, width, 3)
    """
    img = np.zeros((height, width, 3), dtype=np.uint8)
    img[:] = (12, 14, 22)  # Dark navy background

    # Subtle grid overlay
    for i in range(0, width, 40):
        cv2.line(img, (i, 0), (i, height), (20, 22, 32), 1)
    for j in range(0, height, 40):
        cv2.line(img, (0, j), (width, j), (20, 22, 32), 1)

    cx = width  // 2
    cy = height // 2
    # Subtle floating animation
    cy += int(math.sin(time.time() * 1.5) * 5)

    # ── Fruit shapes ─────────────────────────────────────────
    name = fruit_name.lower().replace(" ", "")

    if "apple" in name:
        cv2.circle(img, (cx - 15, cy), 50, (35, 50, 210), -1)
        cv2.circle(img, (cx + 15, cy), 50, (35, 50, 210), -1)
        cv2.line(img, (cx, cy - 45), (cx + 5, cy - 65), (50, 90, 60), 3)

    elif "banana" in name:
        pts = []
        for a in range(-55, 55, 5):
            r = math.radians(a)
            pts.append([int(cx + math.sin(r) * 110), int(cy + math.cos(r) * 65 - 30)])
        for a in range(50, -50, -5):
            r = math.radians(a)
            pts.append([int(cx + math.sin(r) * 110), int(cy + math.cos(r) * 45 - 25)])
        cv2.fillPoly(img, [np.array(pts, np.int32)], (40, 200, 230))

    elif "orange" in name:
        cv2.circle(img, (cx, cy), 55, (28, 130, 235), -1)
        cv2.circle(img, (cx - 2, cy - 40), 4, (10, 80, 10), -1)

    elif "spinach" in name or "bayam" in name:
        cv2.ellipse(img, (cx - 25, cy + 10), (30, 50), -15, 0, 360, (20, 150, 40), -1)
        cv2.ellipse(img, (cx + 25, cy - 10), (30, 50),  20, 0, 360, (30, 170, 50), -1)
        cv2.ellipse(img, (cx,       cy - 25), (25, 45),   0, 0, 360, (15, 130, 30), -1)

    elif "mushroom" in name or "jamur" in name:
        cap = np.array([[cx-50,cy],[cx-45,cy-40],[cx,cy-55],[cx+45,cy-40],[cx+50,cy]], np.int32)
        stm = np.array([[cx-15,cy],[cx+15,cy],[cx+12,cy+45],[cx-12,cy+45]], np.int32)
        cv2.fillPoly(img, [cap], (170, 185, 200))
        cv2.fillPoly(img, [stm], (190, 200, 210))

    else:
        # Default: generic circle
        cv2.circle(img, (cx, cy), 50, (80, 80, 160), -1)

    # ── Defect/Condition overlays ─────────────────────────────
    if condition == "Mild Mold":
        cv2.circle(img, (cx - 10, cy - 10), 12, (215, 220, 215), -1)
        cv2.circle(img, (cx + 15, cy + 15),  8, (210, 215, 210), -1)

    elif condition == "Rotten Bruise":
        cv2.ellipse(img, (cx - 5, cy + 10), (25, 15), 30, 0, 360, (20, 45, 60), -1)
        cv2.circle(img, (cx + 20, cy - 10), 3, (4, 4, 4), -1)
        cv2.circle(img, (cx - 25, cy - 25), 4, (4, 4, 4), -1)

    elif condition == "Severely Decayed":
        cv2.circle(img, (cx - 15, cy + 10), 30, (14, 34, 46), -1)
        cv2.circle(img, (cx - 10, cy - 10), 22, (210, 215, 210), -1)
        cv2.circle(img, (cx + 15, cy + 15), 14, (200, 205, 200), -1)
        cv2.circle(img, (cx - 30, cy + 20),  4, (2, 2, 2), -1)
        cv2.circle(img, (cx + 25, cy - 25),  5, (2, 2, 2), -1)

    # ── Corner label ──────────────────────────────────────────
    cv2.putText(img, "SIMULATOR MODE", (10, height - 10),
                cv2.FONT_HERSHEY_SIMPLEX, 0.35, (60, 80, 100), 1, cv2.LINE_AA)

    return img
