import os
import sys
import subprocess
import time
import ctypes
import glob
from pathlib import Path
from typing import Dict, Any, Tuple, Optional, List
import psutil
import pyautogui

# Ensure valid COMSPEC
if not os.environ.get("COMSPEC") or not os.path.exists(os.environ.get("COMSPEC", "")):
    os.environ["COMSPEC"] = os.path.join(os.environ.get("SYSTEMROOT", r"C:\Windows"), "System32", "cmd.exe")

from config.settings import (
    get_chrome_path, get_edge_path, get_vscode_path, get_word_path, OUTPUT_DIR
)
from core.logger import ara_logger
from tools.window_manager import activate_application_window
from tools.browser_control import browser_control

# Supported Windows Settings URI protocols
SETTINGS_MAP = {
    "bluetooth": "ms-settings:bluetooth",
    "bluetooth settings": "ms-settings:bluetooth",
    "wifi": "ms-settings:network-wifi",
    "wi-fi": "ms-settings:network-wifi",
    "wifi settings": "ms-settings:network-wifi",
    "wi-fi settings": "ms-settings:network-wifi",
    "network": "ms-settings:network",
    "network settings": "ms-settings:network",
    "display": "ms-settings:display",
    "display settings": "ms-settings:display",
    "screen settings": "ms-settings:display",
    "sound": "ms-settings:sound",
    "sound settings": "ms-settings:sound",
    "audio settings": "ms-settings:sound",
    "settings": "ms-settings:",
    "windows settings": "ms-settings:",
    "system settings": "ms-settings:",
    "apps": "ms-settings:appsfeatures",
    "installed apps": "ms-settings:appsfeatures",
    "apps settings": "ms-settings:appsfeatures",
    "windows update": "ms-settings:windowsupdate",
    "update settings": "ms-settings:windowsupdate",
    "battery": "ms-settings:batterysaver",
    "battery settings": "ms-settings:batterysaver",
    "power settings": "ms-settings:powersleep"
}

# Windows System Management Tools
SYSTEM_TOOLS_MAP = {
    "control panel": ("control.exe", ["control.exe"]),
    "task manager": ("taskmgr.exe", ["taskmgr.exe"]),
    "device manager": ("devmgmt.msc", ["mmc.exe"]),
    "command prompt": ("cmd.exe", ["cmd.exe"]),
    "cmd": ("cmd.exe", ["cmd.exe"]),
    "powershell": ("powershell.exe", ["powershell.exe"]),
    "windows terminal": ("wt.exe", ["windowsterminal.exe", "wt.exe"]),
    "terminal": ("wt.exe", ["windowsterminal.exe", "wt.exe", "powershell.exe"])
}

# Windows Shell Virtual Folders
SHELL_FOLDERS_MAP = {
    "downloads": "shell:Downloads",
    "downloads folder": "shell:Downloads",
    "recycle bin": "shell:RecycleBinFolder",
    "recyclebin": "shell:RecycleBinFolder",
    "documents": "shell:Personal",
    "documents folder": "shell:Personal",
    "pictures": "shell:My Pictures",
    "music": "shell:My Music",
    "videos": "shell:My Video"
}

class WindowsControl:
    """Controls Windows desktop applications, system settings, shell folders, and windows."""

    def _safe_launch(self, target: str) -> bool:
        """
        Safely launch a file, URI, or command.
        Gracefully handles [WinError 5] Access is denied by falling back to explorer.exe or cmd start.
        """
        try:
            os.startfile(target)
            return True
        except Exception as e:
            ara_logger.info(f"os.startfile note for '{target}': {e}. Launching via explorer fallback...")
            try:
                subprocess.Popen(["explorer.exe", target])
                return True
            except Exception as ex2:
                try:
                    subprocess.Popen(f'start "" "{target}"', shell=True)
                    return True
                except Exception as ex3:
                    ara_logger.error(f"Failed all launch methods for '{target}': {ex3}")
                    return False

    def open_application(self, app_name: str) -> Tuple[bool, str]:
        """
        Locates and visibly launches or activates any requested Windows application,
        Windows settings page, shell folder, system tool, or file.
        """
        app = app_name.lower().strip()
        ara_logger.info(f"WindowsControl: Opening request for '{app}'")

        try:
            # 1. Windows Settings URI Protocols (Bluetooth, Wi-Fi, Display, Sound, etc.)
            if app in SETTINGS_MAP:
                uri = SETTINGS_MAP[app]
                self._safe_launch(uri)
                time.sleep(1.0)
                activate_application_window(["systemsettings.exe"], timeout=3.5)
                return True, f"Windows Settings opened to {app.title()}."

            # Check if command has "settings" suffix: e.g. "bluetooth settings"
            for k, uri in SETTINGS_MAP.items():
                if k in app:
                    self._safe_launch(uri)
                    time.sleep(1.0)
                    activate_application_window(["systemsettings.exe"], timeout=3.5)
                    return True, f"Windows Settings opened to {k.title()}."

            # 2. Windows Shell Folders (Downloads, Recycle Bin, Documents)
            if app in SHELL_FOLDERS_MAP:
                folder_uri = SHELL_FOLDERS_MAP[app]
                self._safe_launch(folder_uri)
                time.sleep(1.0)
                activate_application_window(["explorer.exe"], timeout=3.0)
                return True, f"Opened {app.title()} in File Explorer."

            # 3. Windows System Utilities (Control Panel, Task Manager, Device Manager, etc.)
            if app in SYSTEM_TOOLS_MAP:
                bin_name, proc_names = SYSTEM_TOOLS_MAP[app]
                try:
                    self._safe_launch(bin_name)
                except Exception:
                    # Fallback to direct executable call
                    subprocess.Popen([bin_name], shell=True)
                time.sleep(1.0)
                activate_application_window(proc_names, timeout=3.5)
                return True, f"Opened {app.title()} in foreground."

            # 4. Google Chrome
            if app in ["chrome", "google chrome"]:
                ok, msg = activate_application_window(["chrome.exe"], timeout=1.0)
                if ok:
                    return True, "Google Chrome window activated and brought to the foreground."
                path = get_chrome_path()
                if path and os.path.exists(path):
                    subprocess.Popen([path])
                    activate_application_window(["chrome.exe"], timeout=3.5)
                    return True, "Google Chrome launched and brought to the foreground."
                try:
                    self._safe_launch("chrome.exe")
                    activate_application_window(["chrome.exe"], timeout=3.5)
                    return True, "Google Chrome launched."
                except Exception:
                    return False, "Google Chrome executable was not found."

            # 5. Microsoft Edge
            elif app in ["edge", "msedge", "microsoft edge"]:
                ok, msg = activate_application_window(["msedge.exe"], timeout=1.0)
                if ok:
                    return True, "Microsoft Edge window activated and brought to the foreground."
                path = get_edge_path()
                if path and os.path.exists(path):
                    subprocess.Popen([path])
                    activate_application_window(["msedge.exe"], timeout=3.5)
                    return True, "Microsoft Edge launched and brought to the foreground."
                try:
                    self._safe_launch("msedge.exe")
                    activate_application_window(["msedge.exe"], timeout=3.5)
                    return True, "Microsoft Edge launched."
                except Exception:
                    return False, "Microsoft Edge executable was not found."

            # 6. Popular Web Apps: YouTube, Gmail, WhatsApp
            elif app in ["youtube"]:
                return browser_control.search_youtube("")
            elif app in ["gmail"]:
                return browser_control.open_browser("https://mail.google.com")
            elif app in ["whatsapp"]:
                # Try WhatsApp protocol first
                try:
                    self._safe_launch("whatsapp:")
                    time.sleep(1.0)
                    activate_application_window(["whatsapp.exe"], timeout=3.0)
                    return True, "WhatsApp launched and brought to the foreground."
                except Exception:
                    pass
                # Try installed shortcut search
                lnk = self.find_installed_shortcut("whatsapp")
                if lnk:
                    self._safe_launch(lnk)
                    time.sleep(1.0)
                    activate_application_window(["whatsapp.exe"], timeout=3.0)
                    return True, "WhatsApp launched and brought to the foreground."
                return browser_control.open_browser("https://web.whatsapp.com")

            # 7. File Explorer
            elif app in ["explorer", "file explorer", "files"]:
                ok, msg = activate_application_window(["explorer.exe"], timeout=1.0)
                if ok:
                    return True, "File Explorer activated and brought to the foreground."
                self._safe_launch("explorer.exe")
                time.sleep(0.8)
                activate_application_window(["explorer.exe"], timeout=3.0)
                return True, "File Explorer opened and brought to the foreground."

            # 8. Visual Studio Code
            elif app in ["code", "vscode", "vs code", "visual studio code"]:
                ok, msg = activate_application_window(["code.exe"], timeout=1.0)
                if ok:
                    return True, "Visual Studio Code activated and brought to the foreground."
                path = get_vscode_path()
                if path:
                    subprocess.Popen([path], shell=True)
                    activate_application_window(["code.exe"], timeout=4.0)
                    return True, "Visual Studio Code launched and brought to the foreground."
                return False, "Visual Studio Code executable not found."

            # 9. Microsoft Word / Excel / PowerPoint
            elif app in ["word", "winword", "microsoft word"]:
                ok, msg = activate_application_window(["winword.exe"], timeout=1.0)
                if ok:
                    return True, "Microsoft Word activated and brought to the foreground."
                path = get_word_path()
                if path and os.path.exists(path):
                    subprocess.Popen([path])
                    activate_application_window(["winword.exe"], timeout=4.0)
                    return True, "Microsoft Word launched and brought to the foreground."
                try:
                    self._safe_launch("winword.exe")
                    activate_application_window(["winword.exe"], timeout=4.0)
                    return True, "Microsoft Word launched."
                except Exception:
                    try:
                        self._safe_launch("wordpad.exe")
                        activate_application_window(["wordpad.exe"], timeout=2.5)
                        return True, "Microsoft Word not found; opened WordPad."
                    except Exception:
                        return False, "Microsoft Word is not installed on this system."

            elif app in ["excel", "microsoft excel"]:
                ok, msg = activate_application_window(["excel.exe"], timeout=1.0)
                if ok:
                    return True, "Microsoft Excel activated and brought to the foreground."
                try:
                    self._safe_launch("excel.exe")
                    activate_application_window(["excel.exe"], timeout=4.0)
                    return True, "Microsoft Excel launched and brought to the foreground."
                except Exception:
                    lnk = self.find_installed_shortcut("excel")
                    if lnk:
                        self._safe_launch(lnk)
                        activate_application_window(["excel.exe"], timeout=4.0)
                        return True, "Microsoft Excel launched."
                    return False, "Microsoft Excel is not installed on this system."

            elif app in ["powerpoint", "powerpnt", "microsoft powerpoint"]:
                ok, msg = activate_application_window(["powerpnt.exe"], timeout=1.0)
                if ok:
                    return True, "Microsoft PowerPoint activated and brought to the foreground."
                try:
                    self._safe_launch("powerpnt.exe")
                    activate_application_window(["powerpnt.exe"], timeout=4.0)
                    return True, "Microsoft PowerPoint launched."
                except Exception:
                    lnk = self.find_installed_shortcut("powerpoint")
                    if lnk:
                        self._safe_launch(lnk)
                        activate_application_window(["powerpnt.exe"], timeout=4.0)
                        return True, "Microsoft PowerPoint launched."
                    return False, "Microsoft PowerPoint is not installed on this system."

            # 10. Notepad & Calculator
            elif app in ["notepad", "text editor"]:
                ok, msg = activate_application_window(["notepad.exe"], timeout=1.0)
                if ok:
                    return True, "Notepad activated and brought to the foreground."
                self._safe_launch("notepad.exe")
                activate_application_window(["notepad.exe"], timeout=3.0)
                return True, "Notepad opened and brought to the foreground."

            elif app in ["calc", "calculator"]:
                ok, msg = activate_application_window(["calculatorapp.exe", "calc.exe"], timeout=1.0)
                if ok:
                    return True, "Calculator activated and brought to the foreground."
                self._safe_launch("calc.exe")
                activate_application_window(["calculatorapp.exe", "calc.exe"], timeout=3.0)
                return True, "Calculator opened and brought to the foreground."

            # 11. File or Folder Path
            if os.path.exists(app_name):
                self._safe_launch(app_name)
                return True, f"Opened file/folder: '{app_name}'."

            # 12. Dynamic Windows Application Discovery (Start Menu & App Paths)
            lnk_path = self.find_installed_shortcut(app)
            if lnk_path:
                self._safe_launch(lnk_path)
                time.sleep(1.0)
                activate_application_window([f"{app}.exe", app], timeout=3.5)
                return True, f"Discovered and opened '{app.title()}' via Start Menu shortcut."

            # 13. Direct Shell Execution Fallback
            try:
                self._safe_launch(app)
                time.sleep(1.0)
                activate_application_window([f"{app}.exe", app], timeout=2.5)
                return True, f"Application '{app}' opened."
            except Exception as e:
                return False, f"Could not find or launch application '{app}'. Please verify it is installed."

        except Exception as e:
            ara_logger.error(f"WindowsControl: Failed to open '{app}': {e}")
            return False, f"Application launch error: {e}"

    def find_installed_shortcut(self, query: str) -> Optional[str]:
        """
        Scan Windows Start Menu programs, LocalAppData, and Program Files to discover
        installed application shortcuts (.lnk) or executables dynamically without hardcoding.
        """
        query_clean = query.lower().replace(" ", "").replace(".exe", "")
        search_dirs = []

        # Current user Start Menu
        appdata = os.environ.get("APPDATA")
        if appdata:
            search_dirs.append(os.path.join(appdata, "Microsoft", "Windows", "Start Menu", "Programs"))

        # All users / System Start Menu
        progdata = os.environ.get("PROGRAMDATA")
        if progdata:
            search_dirs.append(os.path.join(progdata, "Microsoft", "Windows", "Start Menu", "Programs"))

        # User Local Programs
        localapp = os.environ.get("LOCALAPPDATA")
        if localapp:
            search_dirs.append(os.path.join(localapp, "Programs"))

        # 1. Scan for .lnk shortcuts first
        for base_dir in search_dirs:
            if not os.path.exists(base_dir):
                continue
            for root, _, files in os.walk(base_dir):
                for f in files:
                    if f.lower().endswith(".lnk"):
                        name_clean = f.lower().replace(".lnk", "").replace(" ", "")
                        if query_clean in name_clean or name_clean in query_clean:
                            full_path = os.path.join(root, f)
                            ara_logger.info(f"WindowsControl: Discovered shortcut for '{query}': {full_path}")
                            return full_path

        # 2. Scan Program Files directories for matching executables (depth limited)
        pf_dirs = [
            os.environ.get("ProgramFiles"),
            os.environ.get("ProgramFiles(x86)"),
            os.path.join(localapp, "Programs") if localapp else None
        ]
        for pf in pf_dirs:
            if not pf or not os.path.exists(pf):
                continue
            try:
                for entry in os.scandir(pf):
                    if entry.is_dir() and query_clean in entry.name.lower().replace(" ", ""):
                        for sub_entry in os.scandir(entry.path):
                            if sub_entry.is_file() and sub_entry.name.lower().endswith(".exe"):
                                sub_name = sub_entry.name.lower().replace(".exe", "").replace(" ", "")
                                if query_clean in sub_name or sub_name in query_clean:
                                    ara_logger.info(f"WindowsControl: Discovered executable in Program Files for '{query}': {sub_entry.path}")
                                    return sub_entry.path
            except Exception:
                pass

        return None

    def close_application(self, process_name: str) -> Tuple[bool, str]:
        """Terminate a running application by process name."""
        proc_clean = process_name.lower().replace(".exe", "")
        count = 0
        try:
            for proc in psutil.process_iter(['pid', 'name']):
                name = proc.info['name'].lower()
                if proc_clean in name:
                    proc.terminate()
                    count += 1
            if count > 0:
                return True, f"Closed {count} process instance(s) matching '{proc_clean}'."
            return False, f"No running processes found matching '{proc_clean}'."
        except Exception as e:
            return False, f"Error closing '{process_name}': {e}"

    def take_screenshot(self, filename: str = None) -> Tuple[bool, str]:
        """Capture the current screen and save to output directory."""
        try:
            if not filename:
                ts = time.strftime("%Y%m%d_%H%M%S")
                filename = f"ara_screenshot_{ts}.png"
            target_path = os.path.join(str(OUTPUT_DIR), filename)
            screenshot = pyautogui.screenshot()
            screenshot.save(target_path)
            ara_logger.info(f"Screenshot saved to: {target_path}")
            return True, f"Screenshot captured: {filename}"
        except Exception as e:
            ara_logger.error(f"Screenshot capture failed: {e}")
            return False, f"Screenshot error: {e}"

    def lock_workstation(self) -> Tuple[bool, str]:
        """Lock the Windows workstation safely."""
        try:
            ctypes.windll.user32.LockWorkStation()
            ara_logger.info("Windows workstation locked.")
            return True, "Workstation locked successfully."
        except Exception as e:
            return False, f"Failed to lock workstation: {e}"

    def type_text(self, text: str, interval: float = 0.05) -> Tuple[bool, str]:
        """Type text into currently focused application."""
        try:
            pyautogui.write(text, interval=interval)
            return True, f"Typed {len(text)} characters into active window."
        except Exception as e:
            return False, f"Typing error: {e}"

windows_control = WindowsControl()
