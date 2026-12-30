"""
ARA — Advanced AI Voice Assistant for Windows
Main Entry Point
"""

import sys
import os

# Ensure project root is in sys.path
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
if CURRENT_DIR not in sys.path:
    sys.path.insert(0, CURRENT_DIR)

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt
from ui.dashboard import ARADashboard
from core.assistant import assistant
from core.logger import ara_logger

def main():
    if "--gui" in sys.argv or "--qt" in sys.argv:
        # Enable High DPI Scaling
        QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
        
        app = QApplication(sys.argv)
        app.setApplicationName("ARA Assistant")
        app.setApplicationDisplayName("ARA — Autonomous Reasoning Assistant")

        ara_logger.info("Initializing ARA Holographic Operating System (Qt GUI)...")

        # Create and display Dashboard window
        dashboard = ARADashboard()
        dashboard.show()

        # Clean shutdown handling
        def on_exit():
            ara_logger.info("Shutting down ARA Assistant...")
            try:
                assistant.speech_out.close()
            except Exception:
                pass

        app.aboutToQuit.connect(on_exit)
        sys.exit(app.exec())
    else:
        from web_app import run_server
        print("Launching ARA Holographic Web HUD at http://127.0.0.1:5000 in browser...")
        run_server(port=5000, launch_browser=True)

if __name__ == "__main__":
    main()
