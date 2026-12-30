from typing import Dict, Any, List, Optional
from storage.database import Database
from core.logger import ara_logger

class MemoryManager:
    """Manages short-term session context and long-term persistent memory."""
    
    def __init__(self, db: Database = None):
        self.db = db or Database()
        self.session_context: Dict[str, Any] = {
            "last_active_project": None,
            "last_created_doc": None,
            "last_search_query": None,
            "active_window": None
        }

    def set_session_value(self, key: str, value: Any):
        self.session_context[key] = value

    def get_session_value(self, key: str, default: Any = None) -> Any:
        return self.session_context.get(key, default)

    def remember(self, category: str, key: str, value: str):
        # Prevent storing passwords or secrets
        sensitive_keys = ["password", "token", "secret", "api_key", "pin", "credential"]
        if any(s in key.lower() for s in sensitive_keys):
            ara_logger.warning(f"Refused to store sensitive key '{key}' in persistent memory.")
            return
        self.db.set_memory(category, key, value)
        ara_logger.info(f"Memory saved: [{category}] {key} = {value}")

    def recall(self, category: str, key: str) -> Optional[str]:
        return self.db.get_memory(category, key)

    def list_memories(self, category: Optional[str] = None) -> List[Dict[str, Any]]:
        return self.db.get_all_memories(category)

    def forget(self, category: str, key: str) -> bool:
        success = self.db.delete_memory(category, key)
        if success:
            ara_logger.info(f"Memory forgotten: [{category}] {key}")
        return success

memory_manager = MemoryManager()
