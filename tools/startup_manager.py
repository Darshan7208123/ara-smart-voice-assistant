"""
ARA Windows Startup Manager
Manages automatic launch of ARA Desktop Assistant on Windows boot / user login.
Supports shell:startup shortcut creation, script deployment, and registry verification.
"""

import os
import sys
from pathlib import Path
from typing import Dict, Any, Tuple
from core.logger import ara_logger

class StartupManager:
    """Manages Windows startup persistence for ARA background assistant."""

    def __init__(self):
        self.app_dir = Path(__file__).resolve().parent.parent
        self.startup_folder = self._get_startup_folder()
        self.shortcut_bat = self.startup_folder / "ARA_Assistant.bat" if self.startup_folder else None
        self.shortcut_vbs = self.startup_folder / "ARA_Assistant.vbs" if self.startup_folder else None

    def _get_startup_folder(self) -> Path:
        """Resolve the Windows user Startup directory (shell:startup)."""
        appdata = os.environ.get("APPDATA")
        if appdata:
            startup_path = Path(appdata) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup"
            if startup_path.exists():
                return startup_path
        # Fallback to home directory
        home = Path.home()
        fallback = home / "AppData" / "Roaming" / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup"
        fallback.mkdir(parents=True, exist_ok=True)
        return fallback

    def is_startup_enabled(self) -> bool:
        """Check if ARA startup launcher exists in Windows Startup directory."""
        if not self.startup_folder:
            return False
        return (self.shortcut_bat and self.shortcut_bat.exists()) or (self.shortcut_vbs and self.shortcut_vbs.exists())

    def enable_startup(self) -> Tuple[bool, str]:
        """
        Creates a silent VBScript launcher in shell:startup so ARA
        launches seamlessly on Windows boot without a black CMD prompt.
        """
        if not self.startup_folder:
            return False, "Windows Startup folder could not be located."

        try:
            python_exe = sys.executable
            # Prefer pythonw for headless background launch
            pythonw_exe = Path(python_exe).parent / "pythonw.exe"
            runner = str(pythonw_exe) if pythonw_exe.exists() else python_exe
            main_script = str(self.app_dir / "main.py")

            # 1. Create silent VBS wrapper
            vbs_content = f'''Set WshShell = CreateObject("WScript.Shell")
WshShell.CurrentDirectory = "{self.app_dir}"
WshShell.Run """{runner}"" ""{main_script}""", 0, False
'''
            with open(self.shortcut_vbs, "w", encoding="utf-8") as f:
                f.write(vbs_content)

            # 2. Also create batch launcher for safety
            bat_content = f'''@echo off
cd /d "{self.app_dir}"
start "" "{runner}" "{main_script}"
'''
            with open(self.shortcut_bat, "w", encoding="utf-8") as f:
                f.write(bat_content)

            ara_logger.info(f"StartupManager: Enabled Windows auto-start in {self.startup_folder}")
            return True, f"ARA auto-start enabled successfully in Windows Startup ({self.shortcut_vbs.name})."
        except Exception as e:
            ara_logger.error(f"StartupManager: Failed to enable startup: {e}")
            return False, f"Failed to enable startup: {e}"

    def disable_startup(self) -> Tuple[bool, str]:
        """Removes ARA launchers from the Windows Startup directory."""
        removed = 0
        try:
            if self.shortcut_vbs and self.shortcut_vbs.exists():
                self.shortcut_vbs.unlink()
                removed += 1
            if self.shortcut_bat and self.shortcut_bat.exists():
                self.shortcut_bat.unlink()
                removed += 1

            ara_logger.info(f"StartupManager: Disabled auto-start ({removed} launcher file(s) removed).")
            return True, "ARA auto-start disabled successfully."
        except Exception as e:
            ara_logger.error(f"StartupManager: Failed to disable startup: {e}")
            return False, f"Failed to disable startup: {e}"

    def get_startup_status(self) -> Dict[str, Any]:
        """Return diagnostic status of startup configuration."""
        enabled = self.is_startup_enabled()
        return {
            "enabled": enabled,
            "startup_folder": str(self.startup_folder) if self.startup_folder else None,
            "vbs_launcher_exists": bool(self.shortcut_vbs and self.shortcut_vbs.exists()),
            "bat_launcher_exists": bool(self.shortcut_bat and self.shortcut_bat.exists()),
            "app_directory": str(self.app_dir)
        }

startup_manager = StartupManager()
