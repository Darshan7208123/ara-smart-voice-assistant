from PySide6.QtCore import QObject, Signal
from core.speech_input import SpeechInput
from core.speech_output import SpeechOutput
from core.intent_router import intent_router
from core.task_planner import task_planner
from core.task_manager import task_manager
from core.permissions import security_manager
from core.memory import memory_manager
from core.logger import ara_logger

class ARAAssistant(QObject):
    """Unified controller coordinating voice, AI reasoning, task execution, and UI signals."""

    # UI status: "STANDBY", "LISTENING", "THINKING", "EXECUTING", "WAITING FOR APPROVAL", "SPEAKING", "ERROR"
    status_changed = Signal(str)
    message_posted = Signal(str, str, str) # sender, text, level (cyan/amber/green/red)

    def __init__(self):
        super().__init__()
        self.speech_in = SpeechInput()
        self.speech_out = SpeechOutput()
        self.router = intent_router
        self.planner = task_planner
        self.executor = task_manager
        self.security = security_manager
        self.memory = memory_manager

        self._connect_signals()

    def _connect_signals(self):
        # Speech input signals
        self.speech_in.listening_started.connect(lambda: self.status_changed.emit("LISTENING"))
        self.speech_in.speech_detected.connect(lambda: self.status_changed.emit("LISTENING"))
        self.speech_in.processing_audio.connect(lambda: self.status_changed.emit("THINKING"))
        self.speech_in.recognition_succeeded.connect(self.process_command)
        self.speech_in.recognition_failed.connect(self._on_recognition_failed)

        # Speech output signals
        self.speech_out.speaking_started.connect(lambda txt: self.status_changed.emit("SPEAKING"))
        self.speech_out.speaking_finished.connect(self._on_speaking_finished)

        # Task manager signals
        self.executor.task_started.connect(self._on_task_started)
        self.executor.task_completed.connect(self._on_task_completed)
        self.executor.task_failed.connect(self._on_task_failed)
        self.executor.approval_requested.connect(self._on_approval_requested)

    def process_command(self, raw_command: str):
        """Main entry point for both voice and typed commands."""
        cmd = raw_command.strip()
        if not cmd:
            return

        self.message_posted.emit("USER", cmd, "#00f0ff")
        self.status_changed.emit("THINKING")
        ara_logger.info(f"Processing command: '{cmd}'")

        # 1. Parse intent
        intent_data = self.router.parse_command(cmd)
        explanation = intent_data.get("explanation", "Processing request.")
        
        # 2. Check security permissions
        allowed, requires_approval, sec_reason = self.security.check_permission(
            intent_data.get("intent", ""), 
            {"command": cmd, **intent_data.get("parameters", {})}
        )

        if not allowed:
            self.message_posted.emit("ARA", f"Security Alert: {sec_reason}", "#ff3344")
            self.speech_out.speak("Operation blocked by security protocol.")
            self.status_changed.emit("ERROR")
            return

        # 3. Create execution plan
        plan = self.planner.plan_task(intent_data, cmd)

        # 4. Announce plan and speak brief acknowledgment
        self.message_posted.emit("ARA", explanation, "#6bd4ff")
        self.speech_out.speak(explanation)

        # 5. Execute task
        self.status_changed.emit("EXECUTING")
        self.executor.execute_plan(plan)

    def toggle_listening(self):
        """Toggle microphone listening state."""
        if self.speech_in.is_listening():
            self.speech_in.stop_listening()
            self.status_changed.emit("STANDBY")
        else:
            self.speech_in.start_listening_phrase()

    def emergency_stop(self):
        """Trigger global emergency stop."""
        self.security.trigger_emergency_stop()
        self.executor.cancel()
        self.speech_out.stop()
        self.status_changed.emit("STANDBY")
        self.message_posted.emit("ARA", "EMERGENCY STOP ENGAGED. All operations cancelled.", "#ff3344")
        self.speech_out.speak("Emergency stop engaged. All operations cancelled.")

    def _on_recognition_failed(self, error: str):
        self.status_changed.emit("STANDBY")
        self.message_posted.emit("ARA", error, "#ffb020")
        self.speech_out.speak("I didn't catch that. Please repeat your instruction.")

    def _on_task_started(self, task_id: str, command: str, steps: list):
        self.status_changed.emit("EXECUTING")

    def _on_task_completed(self, task_id: str, result_message: str):
        self.status_changed.emit("STANDBY")
        self.message_posted.emit("ARA", result_message, "#00ff88")
        self.speech_out.speak("Task execution finished successfully.")

    def _on_task_failed(self, task_id: str, error_message: str):
        self.status_changed.emit("ERROR")
        self.message_posted.emit("ARA", error_message, "#ff3344")
        self.speech_out.speak("Task encountered an error during execution.")

    def _on_approval_requested(self, action_type: str, details: dict):
        self.status_changed.emit("WAITING FOR APPROVAL")

    def _on_speaking_finished(self):
        if not self.executor.is_running():
            self.status_changed.emit("STANDBY")

assistant = ARAAssistant()
