"""
ARA Live Progress Bus
Thread-safe publish/subscribe bus so ProjectBuilder, DocumentAgent,
WordController, and TaskManager can stream real-time step-by-step progress
directly to the Chrome HUD dashboard while tasks execute.
"""

import threading
from typing import Callable, Dict, Any, Optional, List

from core.logger import ara_logger


class ProgressBus:
    def __init__(self):
        self._lock = threading.Lock()
        self._subscribers: List[Callable[[str, str, Dict[str, Any]], None]] = []

    def subscribe(self, callback: Callable[[str, str, Dict[str, Any]], None]):
        """Register callback(sender, text, extra)."""
        with self._lock:
            if callback not in self._subscribers:
                self._subscribers.append(callback)

    def unsubscribe(self, callback: Callable[[str, str, Dict[str, Any]], None]):
        with self._lock:
            if callback in self._subscribers:
                self._subscribers.remove(callback)

    def emit(
        self,
        sender: str,
        text: str,
        progress: Optional[int] = None,
        step: Optional[str] = None,
        event_type: str = "progress",
        extra: Optional[Dict[str, Any]] = None,
    ):
        """Broadcast a live visible update to all subscribers (e.g., Web HUD)."""
        payload: Dict[str, Any] = dict(extra or {})
        payload["type"] = event_type
        if progress is not None:
            payload["progress"] = max(0, min(100, int(progress)))
        if step is not None:
            payload["step"] = step

        with self._lock:
            subs = list(self._subscribers)

        for cb in subs:
            try:
                cb(sender, text, payload)
            except Exception as e:
                ara_logger.debug(f"ProgressBus subscriber error: {e}")

    def emit_step(self, phase: str, message: str, progress: Optional[int] = None, status: str = "running"):
        """Helper to emit a formatted live pipeline step for the HUD."""
        icon = {
            "running": "⚙️",
            "done": "✅",
            "error": "❌",
            "warn": "⚠️",
            "info": "ℹ️",
            "plan": "📋",
            "code": "💻",
            "install": "📦",
            "debug": "🛠️",
            "run": "🚀",
            "word": "📄",
            "graph": "📊",
            "edit": "✏️",
        }.get(status, "⚙️")
        formatted = f"{icon} [{phase}] {message}"
        self.emit(
            sender="ARA",
            text=formatted,
            progress=progress,
            step=f"{phase}: {message}",
            event_type="progress",
            extra={"phase": phase, "status": status},
        )


progress_bus = ProgressBus()
