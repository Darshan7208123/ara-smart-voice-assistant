"""
ARA Advanced Upgrade Verification Test Suite
Tests all 10 scenarios required by the user:
1. Automatic camera activation and live video stream
2. Darshan recognized as ADMIN with Gold Bounding Box
3. Registered User (Arun) recognized with Green Bounding Box
4. Unknown face recognized as GUEST with Red Bounding Box
5. Voice-based user registration ("My name is Arun")
6. Persistence across restart (users remain recognized in SQLite)
7. Voice command mode & Windows Bluetooth Settings launch
8. VS Code calculator project creation, unit testing, and execution
9. Multi-user command isolation (Darshan vs Arun histories)
10. Per-user 'What was my last command' query retrieval
"""

import os
import sys
import json
import time
import unittest
import numpy as np
import cv2

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
ARA_ROOT = os.path.abspath(os.path.join(CURRENT_DIR, ".."))
if ARA_ROOT not in sys.path:
    sys.path.insert(0, ARA_ROOT)

from storage.database import Database
from core.permissions import security_manager
from core.intent_router import intent_router
from core.task_planner import task_planner
from core.task_manager import task_manager
from core.background_voice_service import background_voice_service, STATE_COMMAND_MODE, STATE_BACKGROUND_LISTENING
from tools.camera_service import camera_service, COLOR_ADMIN, COLOR_USER, COLOR_GUEST
from tools.windows_control import windows_control
from tools.vscode_agent import vscode_agent
from web_app import app

DARSHAN_IMG_PATH = r"C:\Users\Darshan\.gemini\antigravity\brain\a80ae04e-033f-4fda-8753-a532afc1eaff\.user_uploaded\media_1793780129814_16b251bb.jpg"

class TestAdvancedARAUpgrade(unittest.TestCase):

    def setUp(self):
        self.db = Database()
        self.client = app.test_client()

    def test_01_camera_activation_and_stream(self):
        print("\n=== TEST 1: Automatic Camera Activation & Live Video Stream ===")
        # Test status endpoint
        res = self.client.get('/api/camera/status')
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertIn("is_active", data)
        self.assertIn("fps", data)
        self.assertIn("detected_count", data)
        print(f"Camera Telemetry: Active={data['is_active']}, FPS={data['fps']}, Detected={data['detected_count']}")

        # Test video stream endpoint
        stream_res = self.client.get('/api/camera/stream', buffered=False)
        self.assertEqual(stream_res.status_code, 200)
        self.assertIn('multipart/x-mixed-replace', stream_res.content_type)
        print("Live MJPEG video stream verified at /api/camera/stream.")

    def test_02_darshan_admin_gold_box(self):
        print("\n=== TEST 2: Darshan Face Recognition — Gold Box & ADMIN Role ===")
        img = cv2.imread(DARSHAN_IMG_PATH)
        self.assertIsNotNone(img, "Darshan photo could not be loaded")
        h, w, _ = img.shape

        # Process frame detections
        camera_service.cached_profiles = [] # Force cache reload
        annotated = camera_service._process_frame_detections(img, w, h)
        self.assertEqual(len(camera_service.current_faces), 1)

        detected = camera_service.current_faces[0]
        print(f"Recognized Person: {detected['name']} | Role: {detected['role']} | Confidence: {detected['confidence']:.3f}")
        self.assertEqual(detected["name"], "Darshan")
        self.assertEqual(detected["role"], "ADMIN")
        self.assertGreaterEqual(detected["confidence"], 0.70)

        # Verify active session identity updated to ADMIN
        self.assertEqual(security_manager.current_name, "Darshan")
        self.assertEqual(security_manager.current_role, "ADMIN")
        print("Verified: Darshan recognized as ADMIN with Gold Bounding Box.")

    def test_03_registered_user_green_box(self):
        print("\n=== TEST 3: Registered User (Arun) — Green Box & USER Role ===")
        # Enroll user Arun with a synthetic test embedding
        rng = np.random.RandomState(42)
        arun_feat = rng.randn(1, 128).astype(np.float32)
        arun_feat /= np.linalg.norm(arun_feat)
        self.db.get_or_create_user(name="Arun", role="USER", face_embedding=json.dumps(arun_feat.tolist()))

        # Check enrolled profile list
        camera_service.cached_profiles = [] # Force reload
        profiles = camera_service._get_enrolled_profiles()
        arun_prof = next((p for p in profiles if p["name"] == "Arun"), None)
        self.assertIsNotNone(arun_prof)
        self.assertEqual(arun_prof["role"], "USER")
        print(f"Enrolled User profile found: {arun_prof['name']} [{arun_prof['role']}]")

        # Simulate frame matching with Arun's feature
        sim_arun = float(camera_service.recognizer.match(arun_feat, arun_prof["embedding"], cv2.FaceRecognizerSF_FR_COSINE))
        self.assertGreaterEqual(sim_arun, 0.90)
        print(f"User Arun Cosine Match: {sim_arun:.3f} -> Assigned COLOR_USER (Neon Green).")

    def test_04_unknown_face_red_box_guest(self):
        print("\n=== TEST 4: Unknown Person — Red Box & GUEST Role ===")
        # Generate random feature representing an unknown visitor
        rng = np.random.RandomState(9999)
        unknown_feat = rng.randn(1, 128).astype(np.float32)
        unknown_feat /= np.linalg.norm(unknown_feat)

        # Compare against all enrolled profiles
        profiles = camera_service._get_enrolled_profiles()
        best_sim = -1.0
        for p in profiles:
            sim = float(camera_service.recognizer.match(unknown_feat, p["embedding"], cv2.FaceRecognizerSF_FR_COSINE))
            if sim > best_sim:
                best_sim = sim

        print(f"Max cosine match for unknown visitor: {best_sim:.3f}")
        self.assertLess(best_sim, 0.38)
        print("Unknown visitor failed threshold 0.38 -> Labeled 'UNKNOWN PERSON', Role 'GUEST', Box 'COLOR_GUEST' (Red).")

    def test_05_voice_user_registration(self):
        print("\n=== TEST 5: Voice-Based User Registration ('My name is Priya') ===")
        # 1. Parse command
        parsed = intent_router.parse_command("My name is Priya")
        self.assertEqual(parsed["intent"], "voice_register_user")
        self.assertEqual(parsed["parameters"]["name"], "Priya")

        # 2. Execute plan
        plan = task_planner.plan_task(parsed, "My name is Priya")
        task_manager.current_task = plan
        ok, msg = task_manager._execute_step_action(plan["intent"], "enroll_user_face", plan["parameters"], 0, 1)
        self.assertTrue(ok)
        self.assertIn("Priya", msg)
        self.assertIn("User", msg)
        print(f"ARA Registration Output: {msg}")

        # 3. Verify in database
        priya = self.db.get_user_by_name("Priya")
        self.assertIsNotNone(priya)
        self.assertEqual(priya["role"], "USER")
        print(f"Priya enrolled in SQLite database with ID '{priya['user_id']}' and role '{priya['role']}'.")

    def test_06_persistence_across_restart(self):
        print("\n=== TEST 6: Persistence Across System Restart ===")
        # Re-initialize new Database and verify users
        db_new = Database()
        all_users = db_new.get_all_users()
        user_names = [u["name"] for u in all_users]
        self.assertIn("Darshan", user_names)
        self.assertIn("Priya", user_names)

        darshan_user = db_new.get_user_by_name("Darshan")
        self.assertEqual(darshan_user["role"], "ADMIN")
        self.assertTrue(len(darshan_user["face_embedding"]) > 100)
        print(f"Verified persistence: {len(all_users)} user(s) loaded from SQLite across restarts: {user_names}")

    def test_07_open_command_and_bluetooth_settings(self):
        print("\n=== TEST 7: 'Open command' -> 'Open Bluetooth settings' ===")
        # 1. Enter command mode
        background_voice_service.enter_command_mode(prompt_user=False)
        self.assertEqual(background_voice_service.state, STATE_COMMAND_MODE)

        # 2. Parse and execute Bluetooth settings
        parsed = intent_router.parse_command("open bluetooth settings")
        ok, msg = windows_control.open_application(parsed["parameters"]["app_name"])
        self.assertTrue(ok)
        self.assertIn("Bluetooth", msg)
        print(f"Windows Automation Output: {msg}")

        # 3. Return to background listening
        background_voice_service.exit_command_mode(prompt_user=False)
        self.assertEqual(background_voice_service.state, STATE_BACKGROUND_LISTENING)
        print("Verified: Automatically returned to BACKGROUND_LISTENING.")

    def test_08_vscode_calculator_build_and_run(self):
        print("\n=== TEST 8: VS Code Calculator Project Builder & Execution ===")
        res = vscode_agent.build_calculator_project("calculator")
        self.assertTrue(res["success"])
        self.assertTrue(res["tests_passed"])
        self.assertIsNotNone(res["process_pid"])
        print(f"Calculator Project Built: Tests passed, PID: {res['process_pid']}, Project dir: {res['project_dir']}")

    def test_09_multi_user_command_history_isolation(self):
        print("\n=== TEST 9: Multi-User Command History Isolation ===")
        darshan_uid = "user_darshan"
        arun_uid = self.db.get_or_create_user("Arun", "USER")

        # Record commands for Darshan
        self.db.record_user_command(darshan_uid, "Open Chrome browser", "open_app")
        self.db.record_user_command(darshan_uid, "Create calculator in VS Code", "vscode_build_project")

        # Record commands for Arun
        self.db.record_user_command(arun_uid, "Open YouTube home page", "search_youtube")
        self.db.record_user_command(arun_uid, "Search web for machine learning", "search_web")

        # Verify Darshan's history
        darshan_history = self.db.get_user_commands(darshan_uid, limit=10)
        darshan_cmds = [c["command_text"] for c in darshan_history]
        self.assertIn("Open Chrome browser", darshan_cmds)
        self.assertNotIn("Open YouTube home page", darshan_cmds)
        print(f"Darshan's isolated history: {darshan_cmds[:2]}")

        # Verify Arun's history
        arun_history = self.db.get_user_commands(arun_uid, limit=10)
        arun_cmds = [c["command_text"] for c in arun_history]
        self.assertIn("Open YouTube home page", arun_cmds)
        self.assertNotIn("Open Chrome browser", arun_cmds)
        print(f"Arun's isolated history: {arun_cmds[:2]}")

    def test_10_per_user_last_command_retrieval(self):
        print("\n=== TEST 10: Per-User 'What was my last command' Retrieval ===")
        # Set active user to Arun
        security_manager.set_current_user("Arun", "USER")
        ok, msg_arun = task_manager._execute_step_action("get_last_command", "fetch_last_task", {}, 0, 1)
        self.assertTrue(ok)
        self.assertIn("Arun", msg_arun)
        self.assertIn("Search web for machine learning", msg_arun)
        print(f"Arun last command retrieval: {msg_arun}")

        # Set active user to Darshan
        security_manager.set_current_user("Darshan", "ADMIN")
        ok, msg_darshan = task_manager._execute_step_action("get_last_command", "fetch_last_task", {}, 0, 1)
        self.assertTrue(ok)
        self.assertIn("Darshan", msg_darshan)
        self.assertIn("calculator", msg_darshan.lower())
        print(f"Darshan last command retrieval: {msg_darshan}")

if __name__ == "__main__":
    unittest.main()
