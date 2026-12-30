import threading
from typing import Dict, Any, Tuple
from config.settings import REQUIRE_APPROVAL_ACTIONS
from core.logger import ara_logger

class SecurityManager:
    """Controls permissions, role-based access control (ADMIN, USER, GUEST), approval requirements, and emergency stopping."""

    def __init__(self):
        self._emergency_stop_active = False
        self._lock = threading.Lock()
        self.auto_approve_safe = True
        # Active user session identity
        self.current_user = {
            "name": "Darshan",
            "role": "ADMIN",
            "auth_method": "biometric_or_default"
        }

    @property
    def current_role(self) -> str:
        with self._lock:
            return self.current_user.get("role", "ADMIN")

    @property
    def current_name(self) -> str:
        with self._lock:
            return self.current_user.get("name", "Darshan")

    def set_current_user(self, name: str, role: str = "USER", auth_method: str = "face"):
        """Update current active user identity and role (ADMIN, USER, GUEST)."""
        with self._lock:
            role_clean = role.upper().strip()
            if role_clean not in ["ADMIN", "USER", "GUEST"]:
                role_clean = "GUEST"

            # If camera momentarily sees no face or unknown face, retain Darshan (ADMIN)
            # as active desktop operator so the user is never locked out of their PC.
            if role_clean == "GUEST" and self.current_user.get("role") == "ADMIN" and auth_method in ["camera_idle", "camera_unrecognized"]:
                ara_logger.debug(f"SecurityManager: Retaining console ADMIN session ({self.current_user['name']}) during camera transition.")
                return

            self.current_user = {
                "name": name.strip().title(),
                "role": role_clean,
                "auth_method": auth_method
            }
            ara_logger.info(f"SecurityManager: Active user set to '{self.current_user['name']}' with role '{role_clean}' (via {auth_method})")

    def get_current_user(self) -> Dict[str, Any]:
        with self._lock:
            return dict(self.current_user)

    def trigger_emergency_stop(self):
        with self._lock:
            self._emergency_stop_active = True
            ara_logger.warning("EMERGENCY STOP TRIGGERED! All automated operations blocked.")

    def reset_emergency_stop(self):
        with self._lock:
            self._emergency_stop_active = False
            ara_logger.info("Emergency stop deactivated. System resumed.")

    def is_emergency_stopped(self) -> bool:
        with self._lock:
            return self._emergency_stop_active

    def check_permission(self, action_type: str, details: Dict[str, Any] = None) -> Tuple[bool, bool, str]:
        """
        Returns (is_allowed, requires_approval, reason).
        If is_allowed is False, action is strictly forbidden.
        If requires_approval is True, user must approve in GUI modal.
        """
        if self.is_emergency_stopped():
            return False, False, "Emergency stop is currently engaged. Command blocked."

        action_type = action_type.lower().strip()
        details = details or {}
        user = self.get_current_user()
        role = user.get("role", "GUEST")

        # Strictly prohibited system-destructive commands for anyone
        destructive_patterns = ["format ", "del /f /s /q c:\\", "rmdir /s /q c:\\windows", "drop database"]
        target = str(details.get("command", "")).lower()
        for pat in destructive_patterns:
            if pat in target:
                ara_logger.error(f"Security Alert: Blocked catastrophic command pattern '{pat}'")
                return False, False, f"Prohibited destructive command detected: '{pat}'"

        # 1. GUEST Role Restrictions
        if role == "GUEST":
            # For safe desktop assistant operations on a local Windows machine,
            # allow standard desktop automation, system info, and app launching.
            # Only block destructive system actions.
            restricted_for_guest = [
                "format_disk", "terminate_system_process", "clear_memory",
                "delete_file", "install_software", "check_install_software",
                "manage_users", "run_elevated_command"
            ]
            if action_type in restricted_for_guest:
                return False, False, f"Access Denied: Action '{action_type}' requires an authenticated user or administrator."

        # 2. USER Role Restrictions
        elif role == "USER":
            # Users cannot change security settings, install software, or delete files
            restricted_for_user = [
                "check_install_software", "install_software", "delete_file",
                "manage_users", "register_face_admin", "clear_memory"
            ]
            if action_type in restricted_for_user:
                return False, False, f"Access Denied: Action '{action_type}' requires Administrator privileges."

        # 3. Actions requiring explicit human confirmation (even for Admin)
        if action_type in REQUIRE_APPROVAL_ACTIONS:
            return True, True, f"Action '{action_type}' requires explicit human authorization."

        return True, False, "Safe action permitted."

security_manager = SecurityManager()
