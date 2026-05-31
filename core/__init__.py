# core/__init__.py
# Makes 'core' a Python package. Import key functions here for convenience.

from core.detector import load_engines, init_camera, detect, frame_generator, get_state, get_engine, draw_hud

__all__ = [
    "load_engines",
    "init_camera",
    "detect",
    "frame_generator",
    "get_state",
    "get_engine",
    "draw_hud",
]
