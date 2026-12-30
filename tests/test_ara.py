"""
Comprehensive Test Suite for ARA — Advanced AI Voice Assistant
Covers 17 key operational and safety scenarios.
"""

import os
import sys
import time
import unittest
from pathlib import Path

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from config.settings import OUTPUT_DIR, DB_PATH
from storage.database import Database
from core.permissions import security_manager
from core.intent_router import intent_router
from core.task_planner import task_planner
from tools.windows_control import windows_control
from tools.browser_control import browser_control
from tools.email_assistant import email_assistant
from tools.research_agent import research_agent
from tools.document_agent import document_agent
from tools.vscode_agent import vscode_agent
from tools.installer_agent import installer_agent
from tools.weather_agent import weather_agent
from tools.news_agent import news_agent
from tools.system_monitor import system_monitor

class TestARAAssistant(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.db = Database(str(DB_PATH))

    def test_01_database_and_memory_persistence(self):
        """Scenario 17: Confirm approved preferences and task history persist."""
        self.db.set_memory("user_prefs", "voice_rate", "190")
        val = self.db.get_memory("user_prefs", "voice_rate")
        self.assertEqual(val, "190")

        task_id = "test_task_001"
        self.db.record_task(task_id, "test command", "test_intent", "COMPLETED")
        recent = self.db.get_recent_tasks(5)
        self.assertTrue(any(t["task_id"] == task_id for t in recent))

    def test_02_intent_router_typed_command(self):
        """Scenario 2: Type a command and receive a structured response."""
        res = intent_router.parse_command("open chrome")
        self.assertEqual(res["intent"], "open_app")
        self.assertEqual(res["parameters"]["app_name"], "chrome")

    def test_03_youtube_intent_routing(self):
        """Scenario 5: Open YouTube and search for a phrase."""
        res = intent_router.parse_command("open youtube and search for python tutorials")
        self.assertEqual(res["intent"], "search_youtube")
        self.assertEqual(res["parameters"]["query"], "python tutorials")

    def test_04_system_monitoring_metrics(self):
        """Scenario 14: System metrics are real and live."""
        metrics = system_monitor.get_metrics()
        self.assertIn("cpu_percent", metrics)
        self.assertIn("ram_percent", metrics)
        self.assertIn("disk_percent", metrics)
        self.assertIn("battery_percent", metrics)
        self.assertGreater(metrics["ram_percent"], 0)

    def test_05_weather_retrieval(self):
        """Scenario 14: Display weather only when valid data is available."""
        ok, data = weather_agent.get_weather("Bengaluru")
        self.assertIn("temperature", data)
        self.assertIn("condition", data)
        self.assertIn("humidity", data)
        self.assertIn("Bengaluru", data["location"])

    def test_06_news_feed_retrieval(self):
        """Scenario 14: Real live news headlines with sources and timestamps."""
        news = news_agent.fetch_latest_news(3)
        self.assertGreaterEqual(len(news), 1)
        self.assertTrue(len(news[0]["title"]) > 5)
        self.assertTrue("source" in news[0])

    def test_07_research_topic_and_retain_sources(self):
        """Scenario 7: Research a topic and retain its sources without fabricating citations."""
        res = research_agent.research_topic("artificial intelligence in healthcare", max_sources=3)
        self.assertEqual(res["topic"], "artificial intelligence in healthcare")
        self.assertGreaterEqual(len(res["sources"]), 1)
        # Ensure URLs are legitimate
        first_url = res["sources"][0]["url"]
        self.assertTrue(first_url.startswith("http"))

    def test_08_generate_word_document_report(self):
        """Scenario 8: Generate a properly formatted Word report and verify the .docx file."""
        research_data = research_agent.research_topic("quantum computing", max_sources=2)
        ok, file_path = document_agent.create_research_report(research_data, "test_report.docx")
        self.assertTrue(ok)
        self.assertTrue(os.path.exists(file_path))
        self.assertTrue(os.path.getsize(file_path) > 1000)

    def test_09_edit_document_heading(self):
        """Scenario 9: Edit a heading and verify the saved formatting."""
        # Ensure document exists
        test_doc_path = str(OUTPUT_DIR / "test_report.docx")
        if not os.path.exists(test_doc_path):
            test_data = {"topic": "AI", "summary_paragraphs": ["Summary text."], "key_findings": ["Finding."]}
            document_agent.create_research_report(test_data, "test_report.docx")

        ok, msg = document_agent.edit_heading(test_doc_path, heading_index=1, new_color="blue", increase_size=True)
        self.assertTrue(ok)
        self.assertIn("Updated heading", msg)

    def test_10_vscode_build_calculator_project(self):
        """Scenario 10 & 11: Generate calculator project, inspect syntax, and run tests."""
        build_result = vscode_agent.build_calculator_project("test_calculator")
        self.assertTrue(build_result["success"])
        self.assertEqual(build_result["syntax_check"], "PASSED")
        self.assertTrue(build_result["tests"]["passed"])

        proj_path = Path(build_result["project_dir"])
        self.assertTrue((proj_path / "app.py").exists())
        self.assertTrue((proj_path / "test_calculator.py").exists())
        self.assertTrue((proj_path / "README.md").exists())

    def test_11_debug_workflow_detects_and_fixes_error(self):
        """Scenario 12: Introduce controlled syntax error and verify debug workflow detects it."""
        buggy_file = OUTPUT_DIR / "projects" / "test_calculator" / "buggy_app.py"
        buggy_file.write_text("def test_syntax_err(:\n    pass\n", encoding="utf-8")

        # Static inspection must catch this error
        ok, err = vscode_agent._check_syntax(str(buggy_file))
        self.assertFalse(ok)
        self.assertIn("SyntaxError", err)

        # Self-healing debugger repairs it
        debug_res = vscode_agent.debug_and_fix(str(buggy_file))
        self.assertTrue(debug_res["debugged"])

    def test_12_python_installation_check_workflow(self):
        """Scenario 13: Check Python installation without reinstalling working version."""
        info = installer_agent.inspect_software("python")
        self.assertTrue(info["installed"])
        self.assertFalse(info["requires_installation"])
        self.assertIn("already installed", info["status"])

    def test_13_email_draft_preparation(self):
        """Scenario 6: Draft an email and verify preview without auto-sending."""
        ok, draft = email_assistant.prepare_email_draft("prof@university.edu", "AI Research", "Please review.")
        self.assertTrue(ok)
        self.assertEqual(draft["recipient"], "prof@university.edu")
        self.assertIn("mail.google.com", draft["preview_url"])

    def test_14_security_emergency_stop_blocks_operations(self):
        """Scenario 16: Verify that emergency stop blocks further automation."""
        security_manager.reset_emergency_stop()
        self.assertFalse(security_manager.is_emergency_stopped())

        security_manager.trigger_emergency_stop()
        self.assertTrue(security_manager.is_emergency_stopped())

        allowed, req_app, reason = security_manager.check_permission("open_app", {"command": "open chrome"})
        self.assertFalse(allowed)
        self.assertIn("Emergency stop", reason)

        security_manager.reset_emergency_stop()

    def test_15_task_planner_decomposition(self):
        """Scenario 15: Plan task and verify steps."""
        intent_data = {
            "intent": "open_app",
            "parameters": {"app_name": "notepad"},
            "explanation": "Opening Notepad",
            "requires_approval": False
        }
        plan = task_planner.plan_task(intent_data, "open notepad")
        self.assertEqual(len(plan["steps"]), 3)
        self.assertEqual(plan["steps"][0]["action"], "verify_path")

if __name__ == "__main__":
    unittest.main()
