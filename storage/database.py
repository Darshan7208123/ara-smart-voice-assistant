import sqlite3
import datetime
import json
import os
import re
from typing import List, Dict, Any, Optional
from config.settings import DB_PATH, BASE_DIR

DARSHAN_FEAT_PATH = os.path.join(str(BASE_DIR), "scratch", "darshan_feat.json")

class Database:
    """
    SQLite Database manager for ARA assistant:
    Supports multi-user isolated persistent memories, user-specific command histories
    (with strict 20-command rolling retention per user), biometric facial embeddings,
    and user preferences.
    """
    
    def __init__(self, db_path: str = str(DB_PATH)):
        self.db_path = db_path
        self._init_db()

    def _get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            # 1. Multi-User: USERS table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    user_id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    role TEXT NOT NULL DEFAULT 'USER',
                    face_embedding TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    last_seen TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    last_active TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

            # 2. Multi-User: USER_MEMORIES table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS user_memories (
                    memory_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id TEXT NOT NULL,
                    memory_type TEXT NOT NULL,
                    memory_content TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY(user_id) REFERENCES users(user_id)
                )
            """)

            # 3. Multi-User: COMMAND_HISTORY table (per-user command logging)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS command_history (
                    command_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id TEXT NOT NULL,
                    command_text TEXT NOT NULL,
                    command_type TEXT NOT NULL,
                    execution_status TEXT NOT NULL DEFAULT 'COMPLETED',
                    application_name TEXT DEFAULT '',
                    execution_result TEXT DEFAULT '',
                    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY(user_id) REFERENCES users(user_id)
                )
            """)

            # 4. Multi-User: TASK_HISTORY table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS task_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    task_id TEXT UNIQUE,
                    user_id TEXT DEFAULT 'user_darshan',
                    command TEXT NOT NULL,
                    intent TEXT NOT NULL,
                    status TEXT NOT NULL,
                    steps_json TEXT,
                    result TEXT,
                    error TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    completed_at TIMESTAMP
                )
            """)

            # 5. Multi-User: USER_PREFERENCES table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS user_preferences (
                    preference_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id TEXT NOT NULL,
                    preference_name TEXT NOT NULL,
                    preference_value TEXT NOT NULL,
                    UNIQUE(user_id, preference_name),
                    FOREIGN KEY(user_id) REFERENCES users(user_id)
                )
            """)

            # Backward-compatible tables
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS memories (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    category TEXT NOT NULL,
                    key TEXT NOT NULL,
                    value TEXT NOT NULL,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(category, key)
                )
            """)

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS audit_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    action TEXT NOT NULL,
                    details TEXT,
                    approved INTEGER DEFAULT 1,
                    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS face_profiles (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL UNIQUE,
                    role TEXT NOT NULL DEFAULT 'USER',
                    embedding_json TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS user_profile (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    preferred_name TEXT,
                    role TEXT DEFAULT 'ADMIN',
                    pin_hash TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

            # Schema migration for existing database: add user_id column to task_history if missing
            try:
                cursor.execute("ALTER TABLE task_history ADD COLUMN user_id TEXT DEFAULT 'user_darshan'")
            except sqlite3.OperationalError:
                pass
            try:
                cursor.execute("ALTER TABLE command_history ADD COLUMN application_name TEXT DEFAULT ''")
            except sqlite3.OperationalError:
                pass
            try:
                cursor.execute("ALTER TABLE command_history ADD COLUMN execution_result TEXT DEFAULT ''")
            except sqlite3.OperationalError:
                pass

            conn.commit()

        # Seed or sync default Administrator (Darshan)
        self._seed_darshan_admin()

    def _seed_darshan_admin(self):
        """Seed Darshan as ADMIN with authentic biometric embedding extracted from his photo."""
        try:
            feat_json = ""
            if os.path.exists(DARSHAN_FEAT_PATH):
                with open(DARSHAN_FEAT_PATH, "r") as f:
                    feat_json = f.read()

            with self._get_connection() as conn:
                cursor = conn.cursor()
                # Check if Darshan exists
                cursor.execute("SELECT user_id, face_embedding FROM users WHERE user_id = 'user_darshan' OR name = 'Darshan'")
                row = cursor.fetchone()
                now_str = datetime.datetime.now().isoformat()
                if not row:
                    cursor.execute("""
                        INSERT INTO users (user_id, name, role, face_embedding, created_at, last_seen, last_active)
                        VALUES ('user_darshan', 'Darshan', 'ADMIN', ?, ?, ?, ?)
                    """, (feat_json, now_str, now_str, now_str))
                elif feat_json and (not row["face_embedding"] or len(row["face_embedding"]) < 50):
                    cursor.execute("""
                        UPDATE users SET face_embedding = ?, role = 'ADMIN' WHERE user_id = ?
                    """, (feat_json, row["user_id"]))

                # Also sync into face_profiles for dual compatibility
                if feat_json:
                    cursor.execute("""
                        INSERT OR REPLACE INTO face_profiles (name, role, embedding_json, updated_at)
                        VALUES ('Darshan', 'ADMIN', ?, ?)
                    """, (feat_json, now_str))

                # Save user_profile name
                cursor.execute("INSERT OR REPLACE INTO memories (category, key, value) VALUES ('user_profile', 'preferred_name', 'Darshan')")
                conn.commit()
        except Exception as e:
            pass

    # ==========================================
    # MULTI-USER METHODS
    # ==========================================

    def get_or_create_user(self, name: str, role: str = "USER", face_embedding: Optional[str] = None) -> str:
        """Retrieve existing user_id or create new user account."""
        clean_name = name.strip().title()
        user_id = f"user_{re.sub(r'[^a-zA-Z0-9]', '', clean_name.lower())}"
        now = datetime.datetime.now().isoformat()

        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT user_id, role, face_embedding FROM users WHERE user_id = ? OR name = ?", (user_id, clean_name))
            row = cursor.fetchone()
            if row:
                uid = row["user_id"]
                # Update embedding if provided
                if face_embedding:
                    cursor.execute("UPDATE users SET face_embedding = ?, last_active = ? WHERE user_id = ?", (face_embedding, now, uid))
                    conn.commit()
                return uid

            # Create new user (never auto-promote to ADMIN)
            final_role = "ADMIN" if clean_name == "Darshan" else (role.upper() if role.upper() in ["USER", "GUEST"] else "USER")
            cursor.execute("""
                INSERT INTO users (user_id, name, role, face_embedding, created_at, last_seen, last_active)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (user_id, clean_name, final_role, face_embedding or "", now, now, now))
            
            # Sync face_profiles
            if face_embedding:
                cursor.execute("""
                    INSERT OR REPLACE INTO face_profiles (name, role, embedding_json, updated_at)
                    VALUES (?, ?, ?, ?)
                """, (clean_name, final_role, face_embedding, now))

            conn.commit()
            return user_id

    def get_user_by_id(self, user_id: str) -> Optional[Dict[str, Any]]:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
            row = cursor.fetchone()
            return dict(row) if row else None

    def get_user_by_name(self, name: str) -> Optional[Dict[str, Any]]:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM users WHERE LOWER(name) = LOWER(?)", (name.strip(),))
            row = cursor.fetchone()
            return dict(row) if row else None

    def get_all_users(self) -> List[Dict[str, Any]]:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT user_id, name, role, created_at, last_seen, last_active FROM users ORDER BY created_at")
            return [dict(row) for row in cursor.fetchall()]

    def update_user_name(self, user_id: str, new_name: str) -> bool:
        clean_name = new_name.strip().title()
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT name FROM users WHERE user_id = ?", (user_id,))
            old_row = cursor.fetchone()
            if not old_row:
                return False
            old_name = old_row["name"]

            cursor.execute("UPDATE users SET name = ? WHERE user_id = ?", (clean_name, user_id))
            # Also update face_profiles if exists
            cursor.execute("UPDATE face_profiles SET name = ? WHERE name = ?", (clean_name, old_name))
            conn.commit()
            return True

    def update_user_activity(self, user_id: str):
        now = datetime.datetime.now().isoformat()
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("UPDATE users SET last_active = ?, last_seen = ? WHERE user_id = ?", (now, now, user_id))
            conn.commit()

    def delete_user(self, user_id: str) -> bool:
        if user_id == "user_darshan":
            return False # Cannot delete primary Administrator
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT name FROM users WHERE user_id = ?", (user_id,))
            row = cursor.fetchone()
            if row:
                name = row["name"]
                cursor.execute("DELETE FROM face_profiles WHERE name = ?", (name,))
            cursor.execute("DELETE FROM command_history WHERE user_id = ?", (user_id,))
            cursor.execute("DELETE FROM user_memories WHERE user_id = ?", (user_id,))
            cursor.execute("DELETE FROM user_preferences WHERE user_id = ?", (user_id,))
            cursor.execute("DELETE FROM users WHERE user_id = ?", (user_id,))
            conn.commit()
            return True

    # ==========================================
    # USER MEMORIES (ISOLATED PER USER)
    # ==========================================

    def save_user_memory(self, user_id: str, memory_type: str, memory_content: str) -> int:
        now = datetime.datetime.now().isoformat()
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO user_memories (user_id, memory_type, memory_content, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?)
            """, (user_id, memory_type, memory_content, now, now))
            conn.commit()
            return cursor.lastrowid

    def get_user_memories(self, user_id: str, memory_type: Optional[str] = None) -> List[Dict[str, Any]]:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            if memory_type:
                cursor.execute("""
                    SELECT memory_id, memory_type, memory_content, created_at, updated_at 
                    FROM user_memories 
                    WHERE user_id = ? AND memory_type = ? 
                    ORDER BY updated_at DESC
                """, (user_id, memory_type))
            else:
                cursor.execute("""
                    SELECT memory_id, memory_type, memory_content, created_at, updated_at 
                    FROM user_memories 
                    WHERE user_id = ? 
                    ORDER BY updated_at DESC
                """, (user_id,))
            return [dict(row) for row in cursor.fetchall()]

    def delete_user_memory(self, memory_id: int, user_id: Optional[str] = None) -> bool:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            if user_id:
                cursor.execute("DELETE FROM user_memories WHERE memory_id = ? AND user_id = ?", (memory_id, user_id))
            else:
                cursor.execute("DELETE FROM user_memories WHERE memory_id = ?", (memory_id,))
            conn.commit()
            return cursor.rowcount > 0

    # ==========================================
    # COMMAND HISTORY (STRICT 20 LIMIT PER USER)
    # ==========================================

    def record_user_command(self, user_id: str, command_text: str, command_type: str = "conversational",
                            status: str = "COMPLETED", app_name: str = "", result: str = "") -> int:
        """
        Record a command under the specific user's account, and strictly
        auto-prune that user's history so only their latest 20 commands remain.
        """
        now = datetime.datetime.now().isoformat()
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO command_history (user_id, command_text, command_type, execution_status, application_name, execution_result, timestamp)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (user_id, command_text, command_type, status, app_name, result, now))
            cmd_id = cursor.lastrowid

            # Strictly maintain ONLY the latest 20 commands FOR THIS USER
            cursor.execute("""
                DELETE FROM command_history
                WHERE user_id = ? AND command_id NOT IN (
                    SELECT command_id FROM command_history
                    WHERE user_id = ?
                    ORDER BY command_id DESC
                    LIMIT 20
                )
            """, (user_id, user_id))

            conn.commit()
            return cmd_id

    def get_user_commands(self, user_id: str, limit: int = 20) -> List[Dict[str, Any]]:
        """Retrieve recent commands for this specific user."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT command_id, user_id, command_text, command_type, execution_status, application_name, execution_result, timestamp
                FROM command_history
                WHERE user_id = ?
                ORDER BY command_id DESC
                LIMIT ?
            """, (user_id, limit))
            return [dict(row) for row in cursor.fetchall()]

    def get_user_last_command(self, user_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve the last command issued by this specific user."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT command_id, user_id, command_text, command_type, execution_status, execution_result, timestamp
                FROM command_history
                WHERE user_id = ? AND command_text NOT LIKE '%last command%' AND command_text NOT LIKE '%what did i ask%'
                ORDER BY command_id DESC
                LIMIT 1
            """, (user_id,))
            row = cursor.fetchone()
            return dict(row) if row else None

    def get_user_command_before(self, user_id: str, marker: str) -> Optional[Dict[str, Any]]:
        """Find the command issued by this user immediately prior to the referenced marker command."""
        tasks = self.get_user_commands(user_id, limit=20)
        marker_clean = re.sub(r'\b(opening|starting|running|doing|closing|creating|building|searching)\b', 
                              lambda m: m.group(1)[:-3] if m.group(1).endswith('ing') else m.group(1), marker.lower())
        tokens = [w for w in re.findall(r'[a-z0-9]+', marker_clean) if w not in ['the', 'to', 'a', 'an', 'in', 'on', 'before', 'that', 'this', 'you', 'me']]

        matched_idx = -1
        for i, t in enumerate(tasks):
            cmd = t.get("command_text", "").lower()
            if any(q in cmd for q in ["what did i ask", "before"]):
                continue
            if marker.lower() in cmd or marker_clean in cmd:
                matched_idx = i
                break
            if tokens and any(tok in cmd for tok in tokens if len(tok) >= 3):
                matched_idx = i
                break

        if matched_idx >= 0 and matched_idx + 1 < len(tasks):
            return tasks[matched_idx + 1]
        return None

    # ==========================================
    # USER PREFERENCES
    # ==========================================

    def set_user_preference(self, user_id: str, pref_name: str, pref_val: str) -> None:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT OR REPLACE INTO user_preferences (user_id, preference_name, preference_value)
                VALUES (?, ?, ?)
            """, (user_id, pref_name, pref_val))
            conn.commit()

    def get_user_preference(self, user_id: str, pref_name: str) -> Optional[str]:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT preference_value FROM user_preferences WHERE user_id = ? AND preference_name = ?
            """, (user_id, pref_name))
            row = cursor.fetchone()
            return row["preference_value"] if row else None

    def get_all_user_preferences(self, user_id: str) -> Dict[str, str]:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT preference_name, preference_value FROM user_preferences WHERE user_id = ?", (user_id,))
            return {row["preference_name"]: row["preference_value"] for row in cursor.fetchall()}

    # ==========================================
    # BACKWARD COMPATIBILITY METHODS
    # ==========================================

    def record_task(self, task_id: str, command: str, intent: str, status: str = "PENDING", steps_json: str = "[]", user_id: str = "user_darshan") -> None:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            try:
                cursor.execute("""
                    INSERT OR REPLACE INTO task_history (task_id, user_id, command, intent, status, steps_json, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (task_id, user_id, command, intent, status, steps_json, datetime.datetime.now().isoformat()))
            except sqlite3.OperationalError:
                try:
                    cursor.execute("ALTER TABLE task_history ADD COLUMN user_id TEXT DEFAULT 'user_darshan'")
                    cursor.execute("""
                        INSERT OR REPLACE INTO task_history (task_id, user_id, command, intent, status, steps_json, created_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                    """, (task_id, user_id, command, intent, status, steps_json, datetime.datetime.now().isoformat()))
                except Exception:
                    cursor.execute("""
                        INSERT OR REPLACE INTO task_history (task_id, command, intent, status, steps_json, created_at)
                        VALUES (?, ?, ?, ?, ?, ?)
                    """, (task_id, command, intent, status, steps_json, datetime.datetime.now().isoformat()))
            cursor.execute("""
                DELETE FROM task_history
                WHERE id NOT IN (
                    SELECT id FROM task_history ORDER BY id DESC LIMIT 20
                )
            """)
            conn.commit()

        # Also write to command_history under user_id
        try:
            self.record_user_command(user_id=user_id, command_text=command, command_type=intent, status=status)
        except Exception:
            pass

    def update_task_status(self, task_id: str, status: str, result: Optional[str] = None, error: Optional[str] = None) -> None:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                UPDATE task_history 
                SET status = ?, result = ?, error = ?, completed_at = ?
                WHERE task_id = ?
            """, (status, result, error, datetime.datetime.now().isoformat(), task_id))
            conn.commit()

    def get_recent_tasks(self, limit: int = 20) -> List[Dict[str, Any]]:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT task_id, command, intent, status, result, error, created_at, completed_at
                FROM task_history
                ORDER BY id DESC
                LIMIT ?
            """, (limit,))
            return [dict(row) for row in cursor.fetchall()]

    def set_memory(self, category: str, key: str, value: str) -> None:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT OR REPLACE INTO memories (category, key, value, updated_at)
                VALUES (?, ?, ?, ?)
            """, (category, key, value, datetime.datetime.now().isoformat()))
            conn.commit()

    def get_memory(self, category: str, key: str) -> Optional[str]:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT value FROM memories WHERE category = ? AND key = ?
            """, (category, key))
            row = cursor.fetchone()
            return row["value"] if row else None

    def get_all_memories(self, category: Optional[str] = None) -> List[Dict[str, Any]]:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            if category:
                cursor.execute("SELECT category, key, value, updated_at FROM memories WHERE category = ?", (category,))
            else:
                cursor.execute("SELECT category, key, value, updated_at FROM memories ORDER BY category, key")
            return [dict(row) for row in cursor.fetchall()]

    def delete_memory(self, category: str, key: str) -> bool:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM memories WHERE category = ? AND key = ?", (category, key))
            conn.commit()
            return cursor.rowcount > 0

    def log_action(self, action: str, details: str = "", approved: bool = True) -> None:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO audit_logs (action, details, approved, timestamp)
                VALUES (?, ?, ?, ?)
            """, (action, details, 1 if approved else 0, datetime.datetime.now().isoformat()))
            conn.commit()

    def save_face_profile(self, name: str, role: str, embedding_json: str) -> bool:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT OR REPLACE INTO face_profiles (name, role, embedding_json, updated_at)
                VALUES (?, ?, ?, ?)
            """, (name, role, embedding_json, datetime.datetime.now().isoformat()))
            conn.commit()

        # Also register in users table
        self.get_or_create_user(name=name, role=role, face_embedding=embedding_json)
        return True

    def get_face_profiles(self) -> List[Dict[str, Any]]:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT id, name, role, embedding_json, created_at, updated_at FROM face_profiles ORDER BY name")
            return [dict(row) for row in cursor.fetchall()]

    def delete_face_profile(self, name: str) -> bool:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM face_profiles WHERE name = ?", (name,))
            conn.commit()
            return cursor.rowcount > 0

    def clear_face_profiles(self) -> bool:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM face_profiles")
            conn.commit()
            return True
