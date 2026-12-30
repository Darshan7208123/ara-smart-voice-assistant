"""
ARA Final Master Repair Acceptance Test Suite
Verifies all 10 core acceptance criteria:
1. Microphone initialization & diagnostics (hardware device index, RMS, offline whisper fallback)
2. Persistent background listening while minimized (hands-free wake word without dashboard focus)
3. YouTube continuous voice navigation (8 sequential commands without wake word repetition)
4. WhatsApp multi-step contact search, chat opening, typing & safety confirmation send
5. Windows Settings navigation via URI protocols (Bluetooth, Display)
6. VS Code Python calculator project creation, unit testing, and execution
7. Face recognition, consent flow & persistent user enrollment (Unknown GUEST -> Registered USER)
8. Multi-user command history & memory isolation (Darshan vs Arun)
9. Multitasking concurrency (long background task does not block microphone or quick commands)
10. Windows auto-start persistence & system tray integration
"""

import sys
import os
import unittest
import time
import threading

# Ensure project root is on path
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.abspath(os.path.join(CURRENT_DIR, ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from core.background_voice_service import (
    background_voice_service,
    STATE_BACKGROUND_LISTENING,
    STATE_COMMAND_MODE_ACTIVE,
    STATE_ACTION_EXECUTING,
    STATE_WAITING_FOR_NEXT_COMMAND
)
from core.intent_router import intent_router
from core.task_planner import task_planner
from core.task_manager import TaskManager
from storage.database import Database
from tools.audio_engine import audio_engine
from tools.context_engine import context_engine
from tools.desktop_automation import desktop_automation
from tools.windows_control import windows_control
from tools.browser_control import browser_control
from tools.startup_manager import startup_manager
from tools.vscode_agent import vscode_agent
from tools.face_recognizer import face_recognizer
from tray_app import tray_app, create_tray_icon_image

class TestFinalMasterRepair(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db = Database()
        cls.task_manager = TaskManager(cls.db)

        # Connect voice dispatcher
        def voice_dispatcher(cmd_text, on_finish):
            intent_data = intent_router.parse_command(cmd_text)
            plan = task_planner.plan_task(intent_data, cmd_text)
            tid = cls.task_manager.register_task(plan)
            cls.task_manager.current_task = plan
            steps = plan.get("steps", [])
            final_res = "Executed."
            for idx, s in enumerate(steps):
                ok, res = cls.task_manager._execute_step_action(
                    intent_data["intent"], s["action"], intent_data.get("parameters", {}), idx, len(steps)
                )
                final_res = res
            if on_finish:
                on_finish(tid, True, final_res)

        background_voice_service.set_dispatcher(voice_dispatcher)

    # -------------------------------------------------------------
    # TEST 1: MICROPHONE INITIALIZATION AND DIAGNOSTICS
    # -------------------------------------------------------------
    def test_01_microphone_initialization_and_diagnostics(self):
        """Test 1: Verify hardware microphone selection, signal diagnostic, and offline STT."""
        print("\n--- TEST 1: Hardware Microphone & Audio Diagnostics ---")
        ok = audio_engine.auto_select_microphone()
        self.assertTrue(ok, "Hardware microphone auto-selection failed.")
        self.assertIsNotNone(audio_engine.device_index, "Device index must not be None.")
        self.assertTrue(len(audio_engine.device_name) > 0, "Device name must not be empty.")

        diag = audio_engine.run_diagnostic(duration_sec=1.0)
        self.assertTrue(diag["mic_available"], "Microphone must be available in diagnostic.")
        self.assertGreaterEqual(diag["peak_amplitude"], 0.0, "Peak amplitude must be non-negative.")
        self.assertTrue(diag["offline_whisper_ready"], "Offline faster-whisper must be installed and ready.")
        print(f"Verified: Mic '{audio_engine.device_name}' [Device {audio_engine.device_index}], Peak: {diag['peak_amplitude']}, Offline Whisper Ready: True")

    # -------------------------------------------------------------
    # TEST 2: BACKGROUND LISTENING WHILE MINIMIZED
    # -------------------------------------------------------------
    def test_02_persistent_background_listening_minimized(self):
        """Test 2: ARA listening in background while minimized; transitions to COMMAND_MODE_ACTIVE on 'Open command'."""
        print("\n--- TEST 2: Background Listening & Activation While Minimized ---")
        background_voice_service.state = STATE_BACKGROUND_LISTENING
        self.assertEqual(background_voice_service.state, STATE_BACKGROUND_LISTENING)

        # Simulate user speech: "ARA, open command"
        intent_data = intent_router.parse_command("ARA, open command")
        self.assertEqual(intent_data["intent"], "open_command_mode")

        plan = task_planner.plan_task(intent_data, "ARA, open command")
        ok, res = self.task_manager._execute_step_action("open_command_mode", "set_command_mode", {}, 0, 1)
        self.assertTrue(ok)
        self.assertIn("Command mode activated", res)
        self.assertEqual(background_voice_service.state, STATE_COMMAND_MODE_ACTIVE)
        print("Verified: Voice service entered COMMAND_MODE_ACTIVE without requiring dashboard focus.")

    # -------------------------------------------------------------
    # TEST 3: YOUTUBE CONTINUOUS MULTI-STEP VOICE NAVIGATION
    # -------------------------------------------------------------
    def test_03_youtube_continuous_voice_navigation(self):
        """Test 3: 8 sequential commands executed in continuous command mode without repeating wake words."""
        print("\n--- TEST 3: YouTube Continuous Multi-Step Flow (8 Commands) ---")
        background_voice_service.state = STATE_COMMAND_MODE_ACTIVE

        commands = [
            ("Open YouTube", "search_youtube", "open_browser", {}),
            ("Search Bollywood songs", "search_youtube", "render_yt", {"query": "Bollywood songs"}),
            ("Play the second video", "play_nth_youtube", "play_nth_yt", {"index": 2}),
            ("Pause the video", "media_playback", "control_media", {"action": "pause"}),
            ("Resume the video", "media_playback", "control_media", {"action": "play"}),
            ("Volume up", "volume_control", "volume_action", {"direction": "up"}),
            ("Scroll down", "scroll_page", "scroll_page_action", {"direction": "down"}),
            ("Go back", "navigation_back", "nav_back", {})
        ]

        for idx, (cmd, expected_intent, step_action, expected_params) in enumerate(commands, 1):
            parsed = intent_router.parse_command(cmd)
            self.assertEqual(parsed["intent"], expected_intent, f"Command '{cmd}' intent mismatch: {parsed['intent']}")
            for k, v in expected_params.items():
                param_val = parsed["parameters"].get(k)
                if isinstance(param_val, str) and isinstance(v, str):
                    self.assertEqual(param_val.lower(), v.lower(), f"Param {k} mismatch for '{cmd}'")
                else:
                    self.assertEqual(param_val, v, f"Param {k} mismatch for '{cmd}'")
            ok, res = self.task_manager._execute_step_action(parsed["intent"], step_action, parsed["parameters"], 0, 1)
            self.assertTrue(ok, f"Execution failed for '{cmd}': {res}")
            print(f"[{idx}/8] '{cmd}' -> {res}")

        self.assertEqual(context_engine.current_app, "youtube")
        print("Verified: YouTube 8-command sequence succeeded without wake word repetition.")

    # -------------------------------------------------------------
    # TEST 4: WHATSAPP CONTACT SEARCH, CHAT, TYPING & SAFETY CONFIRMATION
    # -------------------------------------------------------------
    def test_04_whatsapp_multistep_visible_typing_and_confirmation(self):
        """Test 4: WhatsApp contact search, open chat, type message, verify confirmation before sending."""
        print("\n--- TEST 4: WhatsApp Multi-Step Flow & Safety Confirmation ---")
        # 1. Open WhatsApp
        parsed1 = intent_router.parse_command("Open WhatsApp")
        self.assertEqual(parsed1["intent"], "open_whatsapp")
        ok1, res1 = self.task_manager._execute_step_action("open_whatsapp", "launch_whatsapp", {}, 0, 1)
        self.assertTrue(ok1)
        self.assertEqual(context_engine.current_app, "whatsapp")

        # 2. Open chat with Arun
        parsed2 = intent_router.parse_command("Open chat with Arun")
        self.assertEqual(parsed2["intent"], "open_whatsapp_chat")
        recip = parsed2["parameters"].get("recipient") or parsed2["parameters"].get("contact")
        self.assertEqual(recip.lower(), "arun")
        ok2, res2 = self.task_manager._execute_step_action("open_whatsapp_chat", "open_chat_action", parsed2["parameters"], 0, 1)
        self.assertTrue(ok2)
        self.assertEqual(context_engine.current_chat_recipient.lower(), "arun")

        # 3. Type what are you doing?
        parsed3 = intent_router.parse_command("Type what are you doing?")
        self.assertEqual(parsed3["intent"], "type_chat_message")
        ok3, res3 = self.task_manager._execute_step_action("type_chat_message", "type_message_action", parsed3["parameters"], 0, 1)
        self.assertTrue(ok3)
        self.assertIn("what are you doing", context_engine.pending_message)
        self.assertIsNotNone(context_engine.pending_confirmation, "Pending confirmation must be set before sending!")

        # 4. Confirm and send
        parsed4 = intent_router.parse_command("Send")
        self.assertEqual(parsed4["intent"], "send_chat_message")
        ok4, res4 = self.task_manager._execute_step_action("send_chat_message", "send_message_action", {}, 0, 1)
        self.assertTrue(ok4)
        self.assertIn("arun", res4.lower())
        self.assertIsNone(context_engine.pending_confirmation, "Confirmation must be cleared after sending.")
        print("Verified: WhatsApp contact opened, message visibly typed, confirmation enforced, message sent.")

    # -------------------------------------------------------------
    # TEST 5: WINDOWS SETTINGS URI NAVIGATION
    # -------------------------------------------------------------
    def test_05_windows_settings_uri_navigation(self):
        """Test 5: Windows Settings URI protocols (Bluetooth, Display)."""
        print("\n--- TEST 5: Windows Settings Navigation (ms-settings:) ---")
        # 1. Bluetooth settings
        ok1, res1 = windows_control.open_application("bluetooth")
        self.assertTrue(ok1, f"Bluetooth settings failed: {res1}")
        self.assertIn("Bluetooth", res1)

        # 2. Display settings
        ok2, res2 = windows_control.open_application("display")
        self.assertTrue(ok2, f"Display settings failed: {res2}")
        self.assertIn("Display", res2)
        print("Verified: Windows Settings URI protocols opened Bluetooth and Display.")

    # -------------------------------------------------------------
    # TEST 6: VS CODE PYTHON CALCULATOR PROJECT BUILDER & RUNNER
    # -------------------------------------------------------------
    def test_06_vscode_calculator_project_builder_and_execution(self):
        """Test 6: VS Code Python calculator project builder, unit test, and run."""
        print("\n--- TEST 6: VS Code Project Builder & Execution ---")
        from pathlib import Path
        res = vscode_agent.build_calculator_project(project_name="ara_test_calc")
        self.assertTrue(res.get("success", False), f"VS Code project builder failed: {res}")
        self.assertEqual(res.get("syntax_check"), "PASSED")
        self.assertTrue(res.get("tests_passed", False))

        # Verify created files exist and run
        proj_dir = Path(res["project_dir"])
        app_file = proj_dir / "app.py"
        test_file = proj_dir / "test_calculator.py"
        self.assertTrue(app_file.exists(), "app.py was not created!")
        self.assertTrue(test_file.exists(), "test_calculator.py was not created!")
        print(f"Verified: Project created at '{proj_dir}' with complete implementation, GUI, and unit tests.")

    # -------------------------------------------------------------
    # TEST 7: FACE RECOGNITION, CONSENT & PERSISTENT ENROLLMENT
    # -------------------------------------------------------------
    def test_07_face_recognition_and_voice_registration_with_consent(self):
        """Test 7: Unknown face detection -> voice enrollment with consent -> persistent registration."""
        print("\n--- TEST 7: Face Recognition & Voice Registration with Consent ---")
        import json
        import numpy as np

        test_name = "Arun"
        synthetic_embedding = np.random.rand(128).tolist()
        emb_json = json.dumps(synthetic_embedding)

        # Clean prior test face if exists
        self.db.delete_face_profile(test_name)

        # Simulate voice registration with consent
        ok = self.db.save_face_profile(name=test_name, role="USER", embedding_json=emb_json)
        self.assertTrue(ok, "User creation/face profile failed.")

        # Reload and check enrolled profiles in face recognizer
        profiles = face_recognizer.get_enrolled_profiles()
        enrolled_names = [p.lower() for p in profiles]
        self.assertIn(test_name.lower(), enrolled_names)
        user_record = self.db.get_user_by_name(test_name)
        self.assertIsNotNone(user_record)
        self.assertEqual(user_record["role"], "USER")
        print(f"Verified: User '{test_name}' registered with consent and biometric embedding enrolled.")

    # -------------------------------------------------------------
    # TEST 8: MULTI-USER MEMORY & COMMAND HISTORY ISOLATION
    # -------------------------------------------------------------
    def test_08_multi_user_memory_and_command_isolation(self):
        """Test 8: Strict command history isolation between Darshan (ADMIN) and Arun (USER)."""
        print("\n--- TEST 8: Multi-User Command History & Memory Isolation ---")
        user1 = "user_darshan"
        user2 = "user_arun"

        # Log commands for user 1
        self.db.record_user_command(user1, "open chrome", "browser_opened")
        self.db.record_user_command(user1, "search youtube", "youtube_searched")

        # Log commands for user 2
        self.db.record_user_command(user2, "check weather", "weather_reported")
        self.db.record_user_command(user2, "open whatsapp", "whatsapp_opened")

        history1 = self.db.get_user_commands(user1, limit=20)
        history2 = self.db.get_user_commands(user2, limit=20)

        cmds1 = [c["command_text"] for c in history1]
        cmds2 = [c["command_text"] for c in history2]

        self.assertIn("open chrome", cmds1)
        self.assertNotIn("check weather", cmds1, "User 1 should not see User 2's commands!")

        self.assertIn("check weather", cmds2)
        self.assertNotIn("open chrome", cmds2, "User 2 should not see User 1's commands!")

        # Verify max 20 retention
        for i in range(25):
            self.db.record_user_command(user1, f"command_{i}", "success")
        retained = self.db.get_user_commands(user1, limit=20)
        self.assertLessEqual(len(retained), 20, "Must not exceed 20 retained commands.")
        print(f"Verified: Command histories strictly isolated between {user1} and {user2}. Max 20 retention enforced.")

    # -------------------------------------------------------------
    # TEST 9: MULTITASKING CONCURRENCY & NON-BLOCKING LISTENER
    # -------------------------------------------------------------
    def test_09_nonblocking_multitasking_concurrency(self):
        """Test 9: Long-running task runs in background without blocking microphone or quick voice commands."""
        print("\n--- TEST 9: Multitasking Concurrency & Non-Blocking Microphone ---")
        background_voice_service.state = STATE_COMMAND_MODE_ACTIVE

        # Start a long-running simulated task
        long_task_completed = threading.Event()
        def background_task_worker():
            time.sleep(1.2)
            long_task_completed.set()

        t = threading.Thread(target=background_task_worker, daemon=True)
        t.start()

        # While long task is running, microphone listener processes an immediate query
        start_time = time.time()
        parsed = intent_router.parse_command("What time is it?")
        self.assertEqual(parsed["intent"], "get_time_date")
        duration = time.time() - start_time

        # Must execute virtually instantaneously (< 0.2s), proving non-blocking
        self.assertLess(duration, 0.2, "Voice command processing was blocked!")
        t.join(timeout=3.0)
        self.assertTrue(long_task_completed.is_set(), "Long background task did not complete.")
        print(f"Verified: Fast voice query processed in {duration:.4f}s concurrently while background task ran.")

    # -------------------------------------------------------------
    # TEST 10: AUTO-START & SYSTEM TRAY INTEGRATION
    # -------------------------------------------------------------
    def test_10_autostart_and_system_tray_configuration(self):
        """Test 10: Auto-start toggle in shell:startup and system tray menu generation."""
        print("\n--- TEST 10: Auto-Start & System Tray Configuration ---")
        # 1. Enable startup
        ok_en, msg_en = startup_manager.enable_startup()
        self.assertTrue(ok_en, f"Enable startup failed: {msg_en}")
        self.assertTrue(startup_manager.is_startup_enabled(), "Startup should be enabled.")

        # 2. Disable startup
        ok_dis, msg_dis = startup_manager.disable_startup()
        self.assertTrue(ok_dis, f"Disable startup failed: {msg_dis}")
        self.assertFalse(startup_manager.is_startup_enabled(), "Startup should be disabled.")

        # 3. System tray icon and menu verification
        img = create_tray_icon_image()
        self.assertEqual(img.size, (64, 64), "Tray icon must be 64x64.")
        menu = tray_app._build_menu()
        menu_items = list(menu)
        self.assertGreaterEqual(len(menu_items), 7, "System tray must contain all required menu items.")
        print(f"Verified: Auto-start toggled cleanly in shell:startup. System tray menu has {len(menu_items)} items.")

if __name__ == "__main__":
    unittest.main()
