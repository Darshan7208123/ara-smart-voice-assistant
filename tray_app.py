"""
ARA Windows System Tray Application
Provides persistent background controls in the Windows Taskbar Notification Area (System Tray):
- Show ARA Dashboard
- Hide ARA Dashboard
- Pause Listening
- Resume Listening
- Run Mic Diagnostics
- Restart Voice Service
- Toggle Auto-Startup
- Exit ARA
"""

import os
import sys
import threading
import webbrowser
from typing import Optional
from PIL import Image, ImageDraw, ImageFont
import pystray
from pystray import MenuItem as item

from core.logger import ara_logger
from core.background_voice_service import (
    background_voice_service,
    STATE_SLEEP_MODE,
    STATE_BACKGROUND_LISTENING,
    STATE_COMMAND_MODE_ACTIVE
)
from tools.audio_engine import audio_engine
from tools.startup_manager import startup_manager
from tools.desktop_automation import desktop_automation

def create_tray_icon_image(size: int = 64) -> Image.Image:
    """Generate a high-tech cyan/gold ARA arc reactor icon for the system tray."""
    image = Image.new("RGBA", (size, size), color=(0, 0, 0, 0))
    draw = ImageDraw.Draw(image)

    # Outer cyan glow ring
    draw.ellipse((4, 4, size - 4, size - 4), outline=(0, 229, 255, 255), width=3)
    # Inner gold ring
    draw.ellipse((14, 14, size - 14, size - 14), outline=(255, 215, 0, 230), width=2)
    # Center glowing cyan core
    draw.ellipse((22, 22, size - 22, size - 22), fill=(0, 240, 255, 255))
    # Core inner white accent
    draw.ellipse((27, 27, size - 27, size - 27), fill=(255, 255, 255, 255))

    return image

class ARASystemTray:
    """System tray controller for ARA."""

    def __init__(self, port: int = 5000):
        self.port = port
        self.dashboard_url = f"http://127.0.0.1:{self.port}"
        self.icon: Optional[pystray.Icon] = None
        self._tray_thread: Optional[threading.Thread] = None

    def on_show_dashboard(self, icon=None, item=None):
        """Open or focus the ARA holographic dashboard in default browser."""
        ara_logger.info("ARASystemTray: Opening ARA dashboard in browser.")
        webbrowser.open(self.dashboard_url)

    def on_hide_dashboard(self, icon=None, item=None):
        """Minimize the active browser or dashboard window."""
        ara_logger.info("ARASystemTray: Minimizing ARA dashboard window.")
        desktop_automation.minimize_window()

    def on_pause_listening(self, icon=None, item=None):
        """Pause listening by putting voice service into SLEEP_MODE."""
        ara_logger.info("ARASystemTray: Pausing voice listener (SLEEP_MODE).")
        background_voice_service.enter_sleep_mode(prompt_user=False)
        if self.icon:
            self.icon.title = "ARA Assistant - [PAUSED / SLEEP]"

    def on_resume_listening(self, icon=None, item=None):
        """Resume continuous command listening."""
        ara_logger.info("ARASystemTray: Resuming voice listener (COMMAND_MODE_ACTIVE).")
        background_voice_service.enter_command_mode(prompt_user=False)
        if self.icon:
            self.icon.title = "ARA Assistant - [COMMAND MODE ACTIVE]"

    def on_run_diagnostics(self, icon=None, item=None):
        """Run hardware microphone diagnostics."""
        ara_logger.info("ARASystemTray: Running microphone diagnostics...")
        diag = audio_engine.run_diagnostic(duration_sec=1.5)
        ara_logger.info(f"ARASystemTray Diagnostics: {diag.get('status_message')}")
        if self.icon:
            msg = f"Mic: {diag.get('device_name', 'Unknown')}\nSignal: {diag.get('has_signal')}\nPeak: {diag.get('peak_amplitude')}"
            try:
                self.icon.notify(msg, title="ARA Microphone Diagnostics")
            except Exception:
                pass

    def on_restart_voice_service(self, icon=None, item=None):
        """Restart the background voice service."""
        ara_logger.info("ARASystemTray: Restarting background voice service...")
        background_voice_service.stop_service()
        threading.Thread(target=self._delayed_restart, daemon=True).start()

    def _delayed_restart(self):
        import time
        time.sleep(1.0)
        background_voice_service.start_service()
        if self.icon:
            self.icon.title = "ARA Assistant - [LISTENING]"

    def on_toggle_startup(self, icon=None, item=None):
        """Toggle Windows startup persistence."""
        if startup_manager.is_startup_enabled():
            startup_manager.disable_startup()
            ara_logger.info("ARASystemTray: Windows auto-start disabled.")
        else:
            startup_manager.enable_startup()
            ara_logger.info("ARASystemTray: Windows auto-start enabled.")

    def on_exit(self, icon=None, item=None):
        """Cleanly exit ARA background assistant."""
        ara_logger.info("ARASystemTray: Shutting down ARA...")
        background_voice_service.stop_service()
        if self.icon:
            self.icon.stop()
        os._exit(0)

    def _build_menu(self) -> pystray.Menu:
        """Construct system tray context menu."""
        return pystray.Menu(
            item("Show ARA Dashboard", self.on_show_dashboard, default=True),
            item("Hide ARA Dashboard", self.on_hide_dashboard),
            pystray.Menu.SEPARATOR,
            item("Pause Listening", self.on_pause_listening),
            item("Resume Listening", self.on_resume_listening),
            item("Run Mic Diagnostics", self.on_run_diagnostics),
            item("Restart Voice Service", self.on_restart_voice_service),
            pystray.Menu.SEPARATOR,
            item(
                "Windows Auto-Startup",
                self.on_toggle_startup,
                checked=lambda item: startup_manager.is_startup_enabled()
            ),
            pystray.Menu.SEPARATOR,
            item("Exit ARA", self.on_exit)
        )

    def run(self):
        """Run system tray icon in current thread."""
        img = create_tray_icon_image()
        self.icon = pystray.Icon(
            name="ARA_Assistant",
            icon=img,
            title="ARA Desktop AI Assistant - [RUNNING]",
            menu=self._build_menu()
        )
        ara_logger.info("ARASystemTray: System tray icon running.")
        self.icon.run()

    def run_in_background(self):
        """Launch system tray in a background daemon thread."""
        if self._tray_thread and self._tray_thread.is_alive():
            return
        self._tray_thread = threading.Thread(
            target=self.run,
            daemon=True,
            name="ARA_System_Tray"
        )
        self._tray_thread.start()
        ara_logger.info("ARASystemTray: Thread started.")

tray_app = ARASystemTray()

if __name__ == "__main__":
    tray_app.run()
