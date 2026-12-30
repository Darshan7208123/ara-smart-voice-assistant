import os
import subprocess
import time
import urllib.parse
import webbrowser
from typing import Tuple
from config.settings import get_chrome_path, get_edge_path
from core.logger import ara_logger
from tools.window_manager import activate_application_window

class BrowserControl:
    """Controls visible web browsers for navigation, searching, and media tasks on Windows."""

    def __init__(self):
        self.chrome_path = get_chrome_path()
        self.edge_path = get_edge_path()

    def open_browser(self, url: str = "https://www.google.com") -> Tuple[bool, str]:
        """Launch or navigate browser to requested URL in a visible window and bring it to foreground."""
        ara_logger.info(f"Navigating browser to: {url}")
        try:
            target_processes = ["chrome.exe", "msedge.exe", "firefox.exe"]
            launched = False

            # Use --new-window so Chrome / Edge pops up in a dedicated foreground window
            # directly over the ARA HUD dashboard
            if self.chrome_path and os.path.exists(self.chrome_path):
                try:
                    subprocess.Popen(['cmd', '/c', 'start', '', self.chrome_path, '--new-window', url], shell=False)
                    launched = True
                except Exception:
                    try:
                        subprocess.Popen([self.chrome_path, '--new-window', url])
                        launched = True
                    except Exception:
                        pass

            if not launched and self.edge_path and os.path.exists(self.edge_path):
                try:
                    subprocess.Popen(['cmd', '/c', 'start', '', self.edge_path, '--new-window', url], shell=False)
                    launched = True
                except Exception:
                    try:
                        subprocess.Popen([self.edge_path, '--new-window', url])
                        launched = True
                    except Exception:
                        pass

            if not launched:
                try:
                    os.startfile(url)
                except Exception:
                    webbrowser.open_new(url)

            # Wait and activate browser window to foreground
            time.sleep(1.0)
            ok, msg = activate_application_window(target_processes, timeout=3.5)
            if ok:
                return True, f"Navigated to {url} and brought browser to foreground."
            return True, f"Navigated to {url}."

        except Exception as e:
            ara_logger.error(f"Failed to open browser: {e}")
            return False, f"Browser launch error: {e}"

    def search_youtube(self, query: str = "") -> Tuple[bool, str]:
        """Open YouTube in visible browser and optionally execute search."""
        if not query or not query.strip():
            url = "https://www.youtube.com"
            title = "YouTube Home Page"
            spoken = "Opened YouTube in foreground browser."
        else:
            clean_q = query.strip()
            encoded_query = urllib.parse.quote_plus(clean_q)
            url = f"https://www.youtube.com/results?search_query={encoded_query}"
            title = f"YouTube: '{clean_q}'"
            spoken = f"Opened YouTube and searched for '{clean_q}'."

        ok, detail = self.open_browser(url)
        if ok:
            card_html = (
                f'<div class="hud-card">'
                f'<div class="hud-card-title">▶️ YOUTUBE STREAMING ACTIVE</div>'
                f'<div class="hud-card-meta"><span>Media Target: <b>{title}</b></span> | <span>Window: <b>Foreground Browser</b></span></div>'
                f'<div class="hud-card-preview" style="font-size:12px; color:#c6ecff; margin:5px 0;">'
                f'<div>• <b>URL:</b> <a href="{url}" target="_blank" style="color:#00f0ff;">{url[:45]}...</a></div>'
                f'<div>• <b>Status:</b> Launched in new visible window on desktop.</div>'
                f'</div>'
                f'<div class="hud-card-actions">'
                f'<button class="hud-card-btn" onclick="executeHudCommand(\'play first\')">▶️ PLAY FIRST RESULT</button>'
                f'<button class="hud-card-btn" onclick="executeHudCommand(\'open youtube\')">🔄 RE-OPEN WINDOW</button>'
                f'</div>'
                f'</div>'
            )
            return True, card_html
        return False, detail

    def search_web(self, query: str) -> Tuple[bool, str]:
        """Search Google in the browser for query."""
        clean_q = query.strip()
        encoded = urllib.parse.quote_plus(clean_q)
        url = f"https://www.google.com/search?q={encoded}"
        ok, detail = self.open_browser(url)
        if ok:
            return True, f"Searched Google for '{clean_q}'."
        return False, detail

browser_control = BrowserControl()
