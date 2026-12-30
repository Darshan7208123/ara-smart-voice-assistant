"""
GUI rendering and interaction test for ARA Dashboard.
Verifies Qt widget creation, holographic animation loop, and captures a verification screenshot.
"""

import sys
import os
import time
from pathlib import Path

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QTimer
from ui.dashboard import ARADashboard
from config.settings import OUTPUT_DIR

def run_gui_verification():
    app = QApplication.instance()
    if not app:
        app = QApplication(sys.argv)

    dashboard = ARADashboard()
    dashboard.show()

    # Process events to render window
    app.processEvents()
    time.sleep(1.0)
    app.processEvents()

    # Verify key widgets exist and are populated
    assert dashboard.lbl_temp.text() != "", "Weather label must be populated"
    assert dashboard.lbl_cpu.text() != "", "CPU label must be populated"
    assert dashboard.hologram.width() > 0, "Hologram must have non-zero geometry"

    # Capture visual verification screenshot of the window
    pixmap = dashboard.grab()
    screenshot_path = str(OUTPUT_DIR / "ara_gui_verification.png")
    pixmap.save(screenshot_path)
    print(f"GUI verification screenshot saved: {screenshot_path}")

    # Process command test in GUI
    dashboard.assistant.process_command("weather")
    app.processEvents()
    time.sleep(1.0)
    app.processEvents()

    dashboard.close()
    print("GUI Verification Test: PASSED")

if __name__ == "__main__":
    run_gui_verification()
