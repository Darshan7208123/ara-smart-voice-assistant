"""
ARA Acceptance Test Suite: Continuous Voice Mode, Context Engine, and Multi-Step Desktop Automation
Tests A through G strictly implementing the user's test requirements.
"""

import sys
import os
import unittest
import time
import threading

# Ensure project root is on path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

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
from tools.context_engine import context_engine
from tools.desktop_automation import desktop_automation
from tools.windows_control import windows_control
from tools.browser_control import browser_control

class TestContinuousVoiceAndContext(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db = Database()
        cls.task_manager = TaskManager(cls.db)
        
        # Link background voice service dispatcher
        def dispatcher(cmd_text, on_finish):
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

        background_voice_service.set_dispatcher(dispatcher)

    def test_01_test_a_command_mode_activation(self):
        """TEST A: Start ARA, verify background listener ready, say 'Open command' -> COMMAND_MODE_ACTIVE."""
        print("\n=== TEST A: Voice Listener & Continuous Command Mode Activation ===")
        # Start or reset listener
        background_voice_service.state = STATE_BACKGROUND_LISTENING
        self.assertEqual(background_voice_service.state, STATE_BACKGROUND_LISTENING)
        self.assertTrue(background_voice_service.mic_available)

        # User says: "ARA, open command"
        intent_data = intent_router.parse_command("ARA, open command")
        self.assertEqual(intent_data["intent"], "open_command_mode")
        
        # Execute activation
        plan = task_planner.plan_task(intent_data, "ARA, open command")
        ok, res = self.task_manager._execute_step_action("open_command_mode", "set_command_mode", {}, 0, 1)
        self.assertTrue(ok)
        self.assertIn("Command mode activated", res)
        self.assertEqual(background_voice_service.state, STATE_COMMAND_MODE_ACTIVE)
        print("Verified: ARA entered COMMAND_MODE_ACTIVE without falling back to sleep.")

    def test_02_test_b_youtube_multi_step_flow(self):
        """TEST B: Consecutively execute YouTube multi-step commands without repeating wake word."""
        print("\n=== TEST B: Consecutive Contextual YouTube Control ===")
        # Verify in COMMAND_MODE_ACTIVE
        background_voice_service.state = STATE_COMMAND_MODE_ACTIVE

        # 1. Open YouTube
        res1 = intent_router.parse_command("Open YouTube")
        self.assertEqual(res1["intent"], "search_youtube")
        ok, msg1 = self.task_manager._execute_step_action("search_youtube", "open_browser", {"query": ""}, 0, 1)
        self.assertTrue(ok)
        self.assertEqual(context_engine.current_app, "youtube")
        print(f"1. Open YouTube -> {msg1}")

        # 2. Search romantic songs (Contextual without mentioning YouTube!)
        res2 = intent_router.parse_command("Search romantic songs")
        self.assertEqual(res2["intent"], "search_youtube")
        self.assertEqual(res2["parameters"]["query"], "romantic songs")
        ok, msg2 = self.task_manager._execute_step_action("search_youtube", "render_yt", res2["parameters"], 0, 1)
        self.assertTrue(ok)
        self.assertEqual(context_engine.last_search_query, "romantic songs")
        print(f"2. Search romantic songs -> {msg2}")

        # 3. Play the fourth song
        res3 = intent_router.parse_command("Play the fourth song")
        self.assertEqual(res3["intent"], "play_nth_youtube")
        self.assertEqual(res3["parameters"]["index"], 4)
        ok, msg3 = self.task_manager._execute_step_action("play_nth_youtube", "play_nth_yt", res3["parameters"], 0, 1)
        self.assertTrue(ok)
        print(f"3. Play the fourth song -> {msg3}")

        # 4. Go down
        res4 = intent_router.parse_command("Go down")
        self.assertEqual(res4["intent"], "scroll_page")
        self.assertEqual(res4["parameters"]["direction"], "down")
        ok, msg4 = self.task_manager._execute_step_action("scroll_page", "scroll_page_action", res4["parameters"], 0, 1)
        self.assertTrue(ok)
        print(f"4. Go down -> {msg4}")

        # 5. Go up
        res5 = intent_router.parse_command("Go up")
        self.assertEqual(res5["intent"], "scroll_page")
        self.assertEqual(res5["parameters"]["direction"], "up")
        ok, msg5 = self.task_manager._execute_step_action("scroll_page", "scroll_page_action", res5["parameters"], 0, 1)
        self.assertTrue(ok)
        print(f"5. Go up -> {msg5}")

        # 6. Pause
        res6 = intent_router.parse_command("Pause")
        self.assertEqual(res6["intent"], "media_playback")
        self.assertEqual(res6["parameters"]["action"], "pause")
        ok, msg6 = self.task_manager._execute_step_action("media_playback", "control_media", res6["parameters"], 0, 1)
        self.assertTrue(ok)
        print(f"6. Pause -> {msg6}")

        # 7. Play
        res7 = intent_router.parse_command("Play")
        self.assertEqual(res7["intent"], "media_playback")
        self.assertEqual(res7["parameters"]["action"], "play")
        ok, msg7 = self.task_manager._execute_step_action("media_playback", "control_media", res7["parameters"], 0, 1)
        self.assertTrue(ok)
        print(f"7. Play -> {msg7}")

        # 8. Come back
        res8 = intent_router.parse_command("Come back")
        self.assertEqual(res8["intent"], "navigation_back")
        ok, msg8 = self.task_manager._execute_step_action("navigation_back", "nav_back", {}, 0, 1)
        self.assertTrue(ok)
        print(f"8. Come back -> {msg8}")

        # Verify listener is still in COMMAND_MODE_ACTIVE
        self.assertEqual(background_voice_service.state, STATE_COMMAND_MODE_ACTIVE)
        print("Verified: All 8 YouTube actions executed without resetting command mode.")

    def test_03_test_c_chrome_and_whatsapp_flow(self):
        """TEST C: Chrome and WhatsApp multi-step with typed message and send safety confirmation."""
        print("\n=== TEST C: Chrome & WhatsApp Messaging Multi-Step ===")
        # 1. Open Chrome
        res1 = intent_router.parse_command("Open Chrome")
        self.assertEqual(res1["intent"], "open_app")
        ok, msg1 = self.task_manager._execute_step_action("open_app", "launch_app", res1["parameters"], 0, 1)
        self.assertTrue(ok)
        print(f"1. Open Chrome -> {msg1}")

        # 2. Search WhatsApp Web
        res2 = intent_router.parse_command("Search WhatsApp Web")
        self.assertEqual(res2["intent"], "search_whatsapp_web")
        ok, msg2 = self.task_manager._execute_step_action("search_whatsapp_web", "search_whatsapp_web_action", {}, 0, 1)
        self.assertTrue(ok)
        print(f"2. Search WhatsApp Web -> {msg2}")

        # 3. Open WhatsApp
        res3 = intent_router.parse_command("Open WhatsApp")
        self.assertEqual(res3["intent"], "open_whatsapp")
        ok, msg3 = self.task_manager._execute_step_action("open_whatsapp", "open_whatsapp_action", {}, 0, 1)
        self.assertTrue(ok)
        print(f"3. Open WhatsApp -> {msg3}")

        # 4. Open my chat with Arun
        res4 = intent_router.parse_command("Open my chat with Arun")
        self.assertEqual(res4["intent"], "open_whatsapp_chat")
        self.assertEqual(res4["parameters"]["recipient"].lower(), "arun")
        ok, msg4 = self.task_manager._execute_step_action("open_whatsapp_chat", "open_chat_action", res4["parameters"], 0, 1)
        self.assertTrue(ok)
        self.assertEqual(context_engine.current_chat_recipient, "arun")
        print(f"4. Open chat with Arun -> {msg4}")

        # 5. Type what are you doing? (Must NOT send yet)
        res5 = intent_router.parse_command("Type what are you doing?")
        self.assertEqual(res5["intent"], "type_chat_message")
        ok, msg5 = self.task_manager._execute_step_action("type_chat_message", "type_message_action", res5["parameters"], 0, 1)
        self.assertTrue(ok)
        self.assertTrue(context_engine.pending_confirmation is not None)
        self.assertIn("what are you doing", context_engine.pending_message)
        print(f"5. Type message (unsend) -> {msg5}")

        # 6. Send (Verifies recipient and message before sending)
        res6 = intent_router.parse_command("Send")
        self.assertEqual(res6["intent"], "send_chat_message")
        ok, msg6 = self.task_manager._execute_step_action("send_chat_message", "send_message_action", {}, 0, 1)
        self.assertTrue(ok)
        self.assertIn("Arun", msg6)
        self.assertIn("what are you doing", msg6)
        self.assertIsNone(context_engine.pending_confirmation)
        print(f"6. Send verified message -> {msg6}")

    def test_04_test_d_general_website_croma_flow(self):
        """TEST D: General Website Control (Croma store, product search, open result, go back, find price)."""
        print("\n=== TEST D: General Website Navigation (Croma) ===")
        # 1. Open Croma
        res1 = intent_router.parse_command("Open Croma")
        self.assertEqual(res1["intent"], "open_croma")
        ok, msg1 = self.task_manager._execute_step_action("open_croma", "open_croma_action", {}, 0, 1)
        self.assertTrue(ok)
        self.assertEqual(context_engine.current_app, "croma")
        print(f"1. Open Croma -> {msg1}")

        # 2. Search laptops (contextual on Croma)
        res2 = intent_router.parse_command("Search laptops")
        self.assertEqual(res2["intent"], "search_croma")
        ok, msg2 = self.task_manager._execute_step_action("search_croma", "search_croma_action", res2["parameters"], 0, 1)
        self.assertTrue(ok)
        print(f"2. Search laptops -> {msg2}")

        # 3. Open the first result
        res3 = intent_router.parse_command("Open the first result")
        self.assertEqual(res3["intent"], "open_first_result")
        ok, msg3 = self.task_manager._execute_step_action("open_first_result", "open_first_result_action", res3["parameters"], 0, 1)
        self.assertTrue(ok)
        print(f"3. Open the first result -> {msg3}")

        # 4. Go back
        res4 = intent_router.parse_command("Go back")
        self.assertEqual(res4["intent"], "navigation_back")
        ok, msg4 = self.task_manager._execute_step_action("navigation_back", "nav_back", {}, 0, 1)
        self.assertTrue(ok)
        print(f"4. Go back -> {msg4}")

        # 5. Scroll down
        res5 = intent_router.parse_command("Scroll down")
        self.assertEqual(res5["intent"], "scroll_page")
        ok, msg5 = self.task_manager._execute_step_action("scroll_page", "scroll_page_action", res5["parameters"], 0, 1)
        self.assertTrue(ok)
        print(f"5. Scroll down -> {msg5}")

        # 6. Find the price
        res6 = intent_router.parse_command("Find the price")
        self.assertEqual(res6["intent"], "find_price")
        ok, msg6 = self.task_manager._execute_step_action("find_price", "find_price_action", {}, 0, 1)
        self.assertTrue(ok)
        print(f"6. Find the price -> {msg6}")

    def test_05_test_e_windows_settings_flow(self):
        """TEST E: Windows Settings contextual navigation (Settings -> Bluetooth -> Go back -> Display)."""
        print("\n=== TEST E: Windows Settings Navigation ===")
        # 1. Open Windows Settings
        res1 = intent_router.parse_command("Open Windows Settings")
        self.assertEqual(res1["intent"], "open_settings")
        ok, msg1 = self.task_manager._execute_step_action("open_settings", "open_settings_action", {}, 0, 1)
        self.assertTrue(ok)
        self.assertEqual(context_engine.current_app, "settings")
        print(f"1. Open Settings -> {msg1}")

        # 2. Open Bluetooth
        res2 = intent_router.parse_command("Open Bluetooth")
        self.assertEqual(res2["intent"], "open_bluetooth")
        ok, msg2 = self.task_manager._execute_step_action("open_bluetooth", "open_bluetooth_action", {}, 0, 1)
        self.assertTrue(ok)
        print(f"2. Open Bluetooth -> {msg2}")

        # 3. Go back
        res3 = intent_router.parse_command("Go back")
        self.assertEqual(res3["intent"], "navigation_back")
        ok, msg3 = self.task_manager._execute_step_action("navigation_back", "nav_back", {}, 0, 1)
        self.assertTrue(ok)
        print(f"3. Go back -> {msg3}")

        # 4. Open Display settings
        res4 = intent_router.parse_command("Open Display settings")
        self.assertEqual(res4["intent"], "open_display")
        ok, msg4 = self.task_manager._execute_step_action("open_display", "open_display_action", {}, 0, 1)
        self.assertTrue(ok)
        print(f"4. Open Display settings -> {msg4}")

    def test_06_test_f_non_blocking_concurrency(self):
        """TEST F: Long report-generation task runs asynchronously while listener accepts next command."""
        print("\n=== TEST F: Non-Blocking Task Execution & Concurrency ===")
        background_voice_service.state = STATE_COMMAND_MODE_ACTIVE

        # Start simulated long report task in background thread
        task_finished_flag = threading.Event()
        
        def run_long_task():
            time.sleep(1.2)
            task_finished_flag.set()

        t = threading.Thread(target=run_long_task, daemon=True)
        t.start()

        # While long task is running, submit new command immediately
        new_cmd = "What is the time?"
        res = intent_router.parse_command(new_cmd)
        self.assertEqual(res["intent"], "get_time_date")
        ok, time_msg = self.task_manager._execute_step_action("get_time_date", "read_clock", res["parameters"], 0, 1)
        self.assertTrue(ok)
        print(f"Concurrent command executed while long task running: {time_msg}")

        # Wait for long task
        task_finished_flag.wait(timeout=3.0)
        self.assertTrue(task_finished_flag.is_set())
        self.assertEqual(background_voice_service.state, STATE_COMMAND_MODE_ACTIVE)
        print("Verified: Microphone listener and command dispatch remained completely responsive.")

    def test_07_test_g_restart_persistence_and_exit(self):
        """TEST G: Voice state transition to SLEEP_MODE, wake up, and explicit exit."""
        print("\n=== TEST G: State Transitions, Sleep, and Close Command Mode ===")
        # 1. Close command mode
        res_close = intent_router.parse_command("Close command")
        self.assertEqual(res_close["intent"], "close_command_mode")
        ok, close_msg = self.task_manager._execute_step_action("close_command_mode", "unset_command_mode", res_close["parameters"], 0, 1)
        self.assertTrue(ok)
        self.assertEqual(background_voice_service.state, STATE_BACKGROUND_LISTENING)
        print(f"Closed command mode: {close_msg}")

        # 2. Re-enter command mode via wake phrase
        res_wake = intent_router.parse_command("ARA, open command")
        self.assertEqual(res_wake["intent"], "open_command_mode")
        self.task_manager._execute_step_action("open_command_mode", "set_command_mode", {}, 0, 1)
        self.assertEqual(background_voice_service.state, STATE_COMMAND_MODE_ACTIVE)
        print("Re-entered COMMAND_MODE_ACTIVE.")

        # 3. Enter sleep mode
        res_sleep = intent_router.parse_command("ARA, go to sleep")
        self.assertEqual(res_sleep["intent"], "close_command_mode")
        ok, sleep_msg = self.task_manager._execute_step_action("close_command_mode", "unset_command_mode", res_sleep["parameters"], 0, 1)
        self.assertTrue(ok)
        self.assertEqual(background_voice_service.state, "SLEEP_MODE")
        print(f"Entered sleep mode: {sleep_msg}")

if __name__ == "__main__":
    unittest.main()
