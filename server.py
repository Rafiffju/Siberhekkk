"""
server.py — FruitGuard AI Entry Point

Thin Flask application factory. All business logic lives in:
  core/     — AI detection, grading, simulation
  routes/   — HTTP endpoint definitions

To run:
  python server.py
  OR
  Double-click run.bat
"""

from flask import Flask, send_from_directory, Response
from flask_cors import CORS

import config
from core import detector
from routes.api     import api_bp
from routes.history import history_bp


def create_app() -> Flask:
    """Flask application factory."""
    app = Flask(__name__, static_folder="static", static_url_path="/static")
    CORS(app)

    # ── Register route blueprints ─────────────────────────────
    app.register_blueprint(api_bp)
    app.register_blueprint(history_bp)

    # ── Static frontend ───────────────────────────────────────
    @app.route("/")
    def index():
        return send_from_directory("static", "index.html")

    @app.route("/static/<path:path>")
    def serve_static(path):
        return send_from_directory("static", path)

    # ── MJPEG camera stream ───────────────────────────────────
    @app.route("/video_feed")
    def video_feed():
        return Response(
            detector.frame_generator(),
            mimetype="multipart/x-mixed-replace; boundary=frame",
        )

    return app


# ══════════════════════════════════════════════════════════════
# STARTUP
# ══════════════════════════════════════════════════════════════
if __name__ == "__main__":
    # Initialise AI engines and camera before serving
    detector.load_engines()
    detector.init_camera()

    print("\n" + "=" * 54)
    print("  FruitGuard AI -- Sima Arome QC System")
    print("  CyberHack 2026 | Theme 02: Fruit & Raw Material QC")
    print("  AI Engine : " + detector.get_engine())
    print("  Open      : http://127.0.0.1:" + str(config.FLASK_PORT))
    print("=" * 54 + "\n")

    app = create_app()
    app.run(
        host=config.FLASK_HOST,
        port=config.FLASK_PORT,
        debug=config.FLASK_DEBUG,
        threaded=True,
    )
