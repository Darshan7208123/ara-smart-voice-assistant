"""
ARA Application Context Engine
Maintains real-time awareness of active Windows applications, browser tabs,
websites, search results, chat recipients, and multi-step workflows.
Enables natural follow-up commands without repeating application names or wake words.
"""

import time
import re
import urllib.parse
from typing import Dict, Any, Optional, List, Tuple
import ctypes
from ctypes import wintypes
import psutil

from core.logger import ara_logger
from tools.window_manager import get_visible_windows

user32 = ctypes.windll.user32

class ApplicationContextEngine:
    """Tracks and manages foreground application context and multi-step workflows."""

    def __init__(self):
        self.current_app: str = "desktop"       # e.g. 'youtube', 'whatsapp', 'croma', 'chrome', 'settings', 'word', 'vscode'
        self.current_website: str = ""           # e.g. 'youtube.com', 'web.whatsapp.com', 'croma.com'
        self.current_window_title: str = ""
        self.current_window_hwnd: int = 0
        self.current_process_name: str = ""
        
        # Search & Navigation context
        self.last_search_query: str = ""
        self.last_search_engine: str = ""       # 'youtube', 'croma', 'google'
        self.search_results: List[Dict[str, Any]] = []  # list of {'title': str, 'url': str, 'id': str}
        self.active_media_url: str = ""
        self.is_media_playing: bool = False
        
        # Messaging / WhatsApp context
        self.current_chat_recipient: str = ""
        self.pending_message: str = ""
        self.pending_confirmation: Optional[Dict[str, Any]] = None
        self.trusted_recipients: List[str] = ["darshan", "arun"]
        self.fast_send_enabled: bool = False
        
        # Document context
        self.current_document_path: str = ""
        self.current_document_type: str = ""    # 'word', 'pdf', 'code'

        # Project Builder context
        self.active_project_path: str = ""
        self.active_project_name: str = ""
        self.active_project_type: str = ""      # 'website', 'python_app'
        
        # Navigation / action history
        self.last_action: str = ""
        self.last_action_time: float = 0.0
        self.action_history: List[Dict[str, Any]] = []

    def update_from_action(self, action_name: str, app: str = None, website: str = None, details: Dict[str, Any] = None):
        """Update context immediately after an action executes."""
        now = time.time()
        self.last_action = action_name
        self.last_action_time = now
        
        if app:
            self.current_app = app.lower()
        if website:
            self.current_website = website.lower()
            
        details = details or {}
        if "query" in details:
            self.last_search_query = details["query"]
        if "search_engine" in details:
            self.last_search_engine = details["search_engine"]
        if "search_results" in details:
            self.search_results = details["search_results"]
        if "recipient" in details:
            self.current_chat_recipient = details["recipient"]
        if "message" in details:
            self.pending_message = details["message"]
        if "media_url" in details:
            self.active_media_url = details["media_url"]
            self.is_media_playing = True
        if "project_path" in details:
            self.active_project_path = details["project_path"]
        if "project_name" in details:
            self.active_project_name = details["project_name"]
        if "project_type" in details:
            self.active_project_type = details["project_type"]
        if "document_path" in details:
            self.current_document_path = details["document_path"]
            self.current_document_type = "word"
            
        self.action_history.append({
            "action": action_name,
            "app": self.current_app,
            "website": self.current_website,
            "time": now,
            "details": details
        })
        if len(self.action_history) > 30:
            self.action_history.pop(0)

        ara_logger.info(f"ContextEngine updated: app='{self.current_app}', website='{self.current_website}', last_action='{action_name}'")

    def sync_foreground_window(self) -> Dict[str, Any]:
        """Detect the real-time active Windows foreground window and infer context."""
        try:
            hwnd = user32.GetForegroundWindow()
            if not hwnd:
                return self.get_context_summary()

            pid = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            
            pname = ""
            if pid.value:
                try:
                    pname = psutil.Process(pid.value).name().lower()
                except Exception:
                    pname = ""

            buff = ctypes.create_unicode_buffer(512)
            user32.GetWindowTextW(hwnd, buff, 512)
            title = buff.value.replace('\u200b', '').strip()

            self.current_window_hwnd = hwnd
            self.current_window_title = title
            self.current_process_name = pname

            # Infer app from process and title
            title_lower = title.lower()
            if "youtube" in title_lower:
                self.current_app = "youtube"
                self.current_website = "youtube.com"
            elif "whatsapp" in title_lower or pname == "whatsapp.exe":
                self.current_app = "whatsapp"
                self.current_website = "web.whatsapp.com"
            elif "croma" in title_lower:
                self.current_app = "croma"
                self.current_website = "croma.com"
            elif "settings" in title_lower or pname == "systemsettings.exe":
                self.current_app = "settings"
            elif "chrome.exe" in pname:
                if self.current_app not in ["youtube", "whatsapp", "croma"]:
                    self.current_app = "chrome"
            elif "msedge.exe" in pname:
                if self.current_app not in ["youtube", "whatsapp", "croma"]:
                    self.current_app = "edge"
            elif "code.exe" in pname:
                self.current_app = "vscode"
            elif "winword.exe" in pname or "word" in title_lower:
                self.current_app = "word"
            elif "explorer.exe" in pname:
                self.current_app = "explorer"

        except Exception as e:
            ara_logger.debug(f"sync_foreground_window note: {e}")

        return self.get_context_summary()

    def get_context_summary(self) -> Dict[str, Any]:
        """Return a structured summary of current state for intent routing & frontend."""
        return {
            "current_app": self.current_app,
            "current_website": self.current_website,
            "window_title": self.current_window_title,
            "process_name": self.current_process_name,
            "last_search_query": self.last_search_query,
            "search_results_count": len(self.search_results),
            "chat_recipient": self.current_chat_recipient,
            "pending_message": self.pending_message,
            "has_pending_confirmation": bool(self.pending_confirmation),
            "is_media_playing": self.is_media_playing,
            "active_project_path": self.active_project_path,
            "active_project_name": self.active_project_name,
            "active_project_type": self.active_project_type,
            "current_document_path": self.current_document_path,
            "last_action": self.last_action
        }

    def set_pending_confirmation(self, action: str, details: Dict[str, Any]):
        """Stage an action requiring confirmation before execution."""
        self.pending_confirmation = {
            "action": action,
            "details": details,
            "staged_at": time.time()
        }
        ara_logger.info(f"ContextEngine: Staged confirmation for '{action}': {details}")

    def clear_pending_confirmation(self):
        """Clear any staged confirmation."""
        self.pending_confirmation = None

# Singleton instance
context_engine = ApplicationContextEngine()
