"""
ARA Continuous Background Voice Listener Service
Monitors the microphone continuously across all Windows applications.
Implements the strict multi-state voice lifecycle:
BACKGROUND_LISTENING -> COMMAND_MODE_ACTIVE -> SPEECH_DETECTED -> 
COMMAND_RECOGNIZED -> COMMAND_UNDERSTANDING -> ACTION_EXECUTING -> 
WAITING_FOR_NEXT_COMMAND -> COMMAND_MODE_ACTIVE.

Never blocks the microphone during task execution, avoids TTS audio conflicts,
supports continuous hands-free multi-step commands, and persists in COMMAND_MODE_ACTIVE
until explicitly dismissed.
"""

import threading
import time
import re
from typing import Dict, Any, Optional, Callable, List
import speech_recognition as sr

from core.logger import ara_logger
from core.speech_output import SpeechOutput
from tools.audio_engine import audio_engine

# Strict state machine constants matching requirements
STATE_BACKGROUND_LISTENING     = "BACKGROUND_LISTENING"
STATE_COMMAND_MODE_ACTIVE      = "COMMAND_MODE_ACTIVE"
STATE_SPEECH_DETECTED          = "SPEECH_DETECTED"
STATE_COMMAND_RECOGNIZED       = "COMMAND_RECOGNIZED"
STATE_COMMAND_UNDERSTANDING    = "COMMAND_UNDERSTANDING"
STATE_ACTION_EXECUTING         = "ACTION_EXECUTING"
STATE_WAITING_FOR_NEXT_COMMAND = "WAITING_FOR_NEXT_COMMAND"
STATE_SLEEP_MODE               = "SLEEP_MODE"

# Backward compatibility alias
STATE_COMMAND_MODE = STATE_COMMAND_MODE_ACTIVE

class BackgroundVoiceService:
    """Dedicated continuous background audio service for ARA Windows assistant."""

    def __init__(self, command_dispatcher: Optional[Callable[[str, Any], Any]] = None):
        self.state = STATE_BACKGROUND_LISTENING
        self.command_dispatcher = command_dispatcher
        self.tts = SpeechOutput()
        
        self.recognizer = sr.Recognizer()
        self.recognizer.energy_threshold = 300
        self.recognizer.dynamic_energy_threshold = True
        self.recognizer.pause_threshold = 0.8
        self.recognizer.non_speaking_duration = 0.5
        
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()
        
        self.audio_engine = audio_engine
        self.mic_available: bool = self._detect_microphone()
        self.mic_index: Optional[int] = self.audio_engine.device_index
        
        self.last_command: str = ""
        self.last_command_time: float = 0.0
        self.command_mode_entered_time: float = 0.0
        self._origin_mode: str = STATE_BACKGROUND_LISTENING  # tracks if command originated from COMMAND_MODE_ACTIVE
        self._hud_mic_suppressed_until: float = 0.0

    def suppress_while_hud_mic_active(self, seconds: float = 5.0):
        """Yield to visible Chrome Web Speech while VOICE: ON is active so commands never execute twice."""
        self._hud_mic_suppressed_until = time.time() + max(0.0, float(seconds))

    def _detect_microphone(self) -> bool:
        """Verify presence of physical or virtual audio capture devices."""
        try:
            available = self.audio_engine.auto_select_microphone()
            self.mic_available = available
            self.mic_index = self.audio_engine.device_index
            ara_logger.info(f"BackgroundVoiceService: Hardware mic selected: '{self.audio_engine.device_name}' [Device {self.mic_index}] (Available: {available})")
            return available
        except Exception as e:
            ara_logger.warning(f"BackgroundVoiceService: Microphone detection notice: {e}")
            return False

    def run_diagnostic(self, duration_sec: float = 2.0) -> Dict[str, Any]:
        """Run full hardware and transcription diagnostics via AudioEngine."""
        res = self.audio_engine.run_diagnostic(duration_sec=duration_sec)
        self.mic_available = res.get("mic_available", False)
        self.mic_index = res.get("device_index")
        return res

    def set_dispatcher(self, dispatcher: Callable[[str, Any], Any]):
        """Set the function called when a voice command is confirmed."""
        self.command_dispatcher = dispatcher

    def get_status(self) -> Dict[str, Any]:
        """Return real-time voice service status for HUD dashboard and API."""
        with self._lock:
            # If microphone is disconnected, never falsely claim active listening
            display_state = self.state if self.mic_available else "MIC_DISCONNECTED"
            return {
                "state": display_state,
                "is_running": self._running,
                "last_command": self.last_command,
                "last_command_time": self.last_command_time,
                "mic_available": self.mic_available,
                "in_command_mode": self.state == STATE_COMMAND_MODE_ACTIVE,
                "device_name": self.audio_engine.device_name,
                "device_index": self.audio_engine.device_index
            }

    def start_service(self):
        """Start the background listener thread if not already running."""
        with self._lock:
            if self._running:
                return
            self._running = True
            self.state = STATE_BACKGROUND_LISTENING
            self.mic_available = self._detect_microphone()
            self._thread = threading.Thread(
                target=self._listener_loop,
                daemon=True,
                name="ARA_Background_Voice_Listener"
            )
            self._thread.start()
            ara_logger.info("BackgroundVoiceService: Service started in BACKGROUND_LISTENING mode.")

    def stop_service(self):
        """Stop background listening."""
        with self._lock:
            self._running = False
            self.state = STATE_SLEEP_MODE
            ara_logger.info("BackgroundVoiceService: Service stopped.")

    def enter_command_mode(self, prompt_user: bool = True):
        """Transition into COMMAND_MODE_ACTIVE, ready for continuous hands-free instructions."""
        with self._lock:
            self.state = STATE_COMMAND_MODE_ACTIVE
            self.command_mode_entered_time = time.time()
            ara_logger.info("BackgroundVoiceService: Entered continuous COMMAND_MODE_ACTIVE.")
        if prompt_user:
            self.tts.speak("Command mode activated. I'm listening.")

    def enter_sleep_mode(self, prompt_user: bool = True):
        """Transition into SLEEP_MODE."""
        with self._lock:
            self.state = STATE_SLEEP_MODE
            ara_logger.info("BackgroundVoiceService: Entered SLEEP_MODE.")
        if prompt_user:
            self.tts.speak("Entering sleep mode. Say 'Open command' or 'Wake up' to resume.")

    def exit_command_mode(self, prompt_user: bool = True, to_sleep: bool = False):
        """Exit COMMAND_MODE_ACTIVE and return to BACKGROUND_LISTENING or SLEEP_MODE."""
        with self._lock:
            self.state = STATE_SLEEP_MODE if to_sleep else STATE_BACKGROUND_LISTENING
            ara_logger.info(f"BackgroundVoiceService: Exited command mode; now in {self.state}.")
        if prompt_user:
            msg = "Entering sleep mode." if to_sleep else "Command mode deactivated. Returning to background listening."
            self.tts.speak(msg)

    def _listener_loop(self):
        """Continuous background audio capture and state machine loop."""
        try:
            mic = self.audio_engine.get_sr_microphone()
            self.mic_available = self.audio_engine.mic_available
        except Exception as e:
            self.mic_available = False
            ara_logger.error(f"BackgroundVoiceService: Microphone initialization failed: {e}")
            return

        # Ambient noise calibration
        try:
            with mic as source:
                ara_logger.info("BackgroundVoiceService: Calibrating microphone for ambient noise...")
                self.recognizer.adjust_for_ambient_noise(source, duration=0.5)
        except Exception as e:
            ara_logger.warning(f"BackgroundVoiceService: Noise calibration notice: {e}")

        while self._running:
            # 1. Sleep mode check
            if self.state == STATE_SLEEP_MODE:
                time.sleep(1.0)
                continue

            # 2. Avoid audio echo/conflicts if ARA is currently speaking OR Chrome foreground VOICE: ON is active
            if self.tts.is_speaking() or time.time() < self._hud_mic_suppressed_until:
                time.sleep(0.25)
                continue

            # 3. Audio Capture window
            try:
                with mic as source:
                    # Dynamically set phrase limit
                    phrase_limit = 4.5 if self.state == STATE_BACKGROUND_LISTENING else 9.5
                    audio = self.recognizer.listen(source, timeout=3.0, phrase_time_limit=phrase_limit)

                # Avoid processing if TTS started speaking or Chrome foreground mic is active
                if self.tts.is_speaking() or time.time() < self._hud_mic_suppressed_until:
                    continue

                # Process captured audio
                self._process_audio(audio)

            except sr.WaitTimeoutError:
                # Normal silence timeout, loop continues seamlessly
                continue
            except Exception as e:
                ara_logger.debug(f"BackgroundVoiceService: Listen loop note: {e}")
                time.sleep(0.2)

    def _process_audio(self, audio):
        """Transcribe audio and execute state machine transitions with dual-engine fallback."""
        # Normalize base listening mode so transient states never trap the state machine
        prev_state = self.state
        if prev_state not in (
            STATE_SLEEP_MODE,
            STATE_BACKGROUND_LISTENING,
            STATE_COMMAND_MODE_ACTIVE,
            STATE_WAITING_FOR_NEXT_COMMAND,
        ):
            prev_state = getattr(self, "_origin_mode", STATE_BACKGROUND_LISTENING) or STATE_BACKGROUND_LISTENING
        self.state = STATE_SPEECH_DETECTED

        text = None
        try:
            text = self.recognizer.recognize_google(audio)
        except sr.UnknownValueError:
            text = None
        except sr.RequestError as e:
            ara_logger.warning(f"BackgroundVoiceService: Google STT request error: {e}. Attempting offline whisper fallback...")
            text = self.audio_engine.transcribe_audio_fallback(audio)
        except Exception as e:
            ara_logger.debug(f"BackgroundVoiceService: Recognition exception: {e}")
            text = None

        # If primary recognition produced no result, try offline whisper fallback
        if not text:
            try:
                text = self.audio_engine.transcribe_audio_fallback(audio)
            except Exception:
                pass

        if not text or not text.strip():
            self.state = prev_state
            return

        raw_text = text.strip()
        lower = raw_text.lower().replace(",", "").replace(".", "").strip()
        ara_logger.info(f"BackgroundVoiceService heard: '{raw_text}' (Prior state: {prev_state})")

        # Transition: COMMAND_RECOGNIZED
        self.state = STATE_COMMAND_RECOGNIZED
        time.sleep(0.05)

        # ----------------------------------------------------
        # CASE A: Currently in SLEEP_MODE
        # ----------------------------------------------------
        if prev_state == STATE_SLEEP_MODE:
            if any(w in lower for w in ["open command", "wake up", "ara wake up", "ara", "start command"]):
                self.enter_command_mode(prompt_user=True)
            else:
                self.state = STATE_SLEEP_MODE
            return

        # ----------------------------------------------------
        # CASE B: Currently in BACKGROUND_LISTENING
        # ----------------------------------------------------
        if prev_state == STATE_BACKGROUND_LISTENING:
            # Check for explicit activation of continuous command mode
            activation_phrases = [
                "open command", "ara open command", "hey ara open command", "hello ara open command",
                "command mode", "start command mode", "enter command mode", "activate command mode",
                "ara command mode", "wake up", "ara wake up"
            ]
            if any(p in lower for p in activation_phrases):
                self.enter_command_mode(prompt_user=True)
                return

            # Check for direct wake-word command: "ARA, open Chrome" or "Hi ARA, search YouTube"
            m_direct = re.match(r'^(?:hi\s+ara|hello\s+ara|hey\s+ara|ara)[,\s]+(.+)$', lower)
            if m_direct:
                cmd_part = m_direct.group(1).strip()
                self._origin_mode = STATE_BACKGROUND_LISTENING
                self._dispatch_command(cmd_part)
                return

            # Normal wake words without follow-up command: "Hi ARA", "ARA"
            if lower in ["hi ara", "hello ara", "hey ara", "ara", "hi"]:
                self.enter_command_mode(prompt_user=True)
                return

            # Direct actionable command detection (execute immediately even without wake word prefix)
            try:
                from core.intent_router import intent_router
                intent_res = intent_router.parse_command(raw_text)
                intent_name = intent_res.get("intent", "conversational")
                confidence = intent_res.get("confidence", 0.0)
                # If high-confidence known desktop command, execute immediately
                if intent_name != "conversational" and confidence >= 0.85:
                    ara_logger.info(f"BackgroundVoiceService: Direct command recognized without wake word: '{raw_text}' (Intent: {intent_name})")
                    self._origin_mode = STATE_BACKGROUND_LISTENING
                    self._dispatch_command(raw_text)
                    return
            except Exception as e:
                ara_logger.debug(f"Direct command parsing note: {e}")

            # If unrelated noise in background listening, return quietly
            self.state = STATE_BACKGROUND_LISTENING
            return

        # ----------------------------------------------------
        # CASE C: Currently in COMMAND_MODE_ACTIVE (Continuous Mode)
        # ----------------------------------------------------
        elif prev_state in [STATE_COMMAND_MODE_ACTIVE, STATE_WAITING_FOR_NEXT_COMMAND]:
            # Check for explicit exit commands
            exit_phrases = [
                "close command", "stop command mode", "stop command", "exit command mode",
                "close command mode", "ara go to sleep", "go to sleep", "sleep mode",
                "stop listening", "ara stop"
            ]
            if any(w in lower for w in exit_phrases):
                to_sleep = "sleep" in lower
                self.exit_command_mode(prompt_user=True, to_sleep=to_sleep)
                return

            # If user says "open command" while already in command mode, reassure them
            if lower in ["open command", "command mode"]:
                self.tts.speak("I am listening. What is your next command?")
                self.state = STATE_COMMAND_MODE_ACTIVE
                return

            # Valid instruction received! Dispatch in continuous mode
            self._origin_mode = STATE_COMMAND_MODE_ACTIVE
            self._dispatch_command(raw_text)

    def _dispatch_command(self, command_text: str):
        """
        Transitions:
        COMMAND_UNDERSTANDING -> ACTION_EXECUTING -> WAITING_FOR_NEXT_COMMAND -> COMMAND_MODE_ACTIVE.
        Never blocks the listener thread.
        """
        now = time.time()
        # Debounce duplicate identical commands within 2.0s
        if command_text.lower() == self.last_command.lower() and (now - self.last_command_time) < 2.0:
            ara_logger.warning(f"BackgroundVoiceService: Debounced duplicate command '{command_text}'.")
            if self._origin_mode == STATE_COMMAND_MODE_ACTIVE:
                self.state = STATE_COMMAND_MODE_ACTIVE
            else:
                self.state = STATE_BACKGROUND_LISTENING
            return

        self.last_command = command_text
        self.last_command_time = now

        # Transition: COMMAND_UNDERSTANDING
        self.state = STATE_COMMAND_UNDERSTANDING
        ara_logger.info(f"BackgroundVoiceService: Understanding command '{command_text}'...")

        # Transition: ACTION_EXECUTING
        self.state = STATE_ACTION_EXECUTING

        def on_task_finish(task_id: str, success: bool, message: str):
            """
            Callback invoked when task execution finishes.
            Transition: ACTION_EXECUTING -> WAITING_FOR_NEXT_COMMAND -> COMMAND_MODE_ACTIVE.
            """
            with self._lock:
                if self._origin_mode == STATE_COMMAND_MODE_ACTIVE:
                    self.state = STATE_WAITING_FOR_NEXT_COMMAND
                    ara_logger.info(f"BackgroundVoiceService: Task [{task_id}] complete. WAITING_FOR_NEXT_COMMAND.")
                    time.sleep(0.3)
                    self.state = STATE_COMMAND_MODE_ACTIVE
                    ara_logger.info("BackgroundVoiceService: Returned to COMMAND_MODE_ACTIVE. Listening for next command.")
                else:
                    self.state = STATE_BACKGROUND_LISTENING
                    ara_logger.info(f"BackgroundVoiceService: Task [{task_id}] complete. Returned to BACKGROUND_LISTENING.")

        if self.command_dispatcher:
            try:
                # Dispatch asynchronously on a dedicated worker thread
                worker = threading.Thread(
                    target=self.command_dispatcher,
                    args=(command_text, on_task_finish),
                    daemon=True,
                    name=f"ARA_Voice_Dispatch_{int(now)}"
                )
                worker.start()
            except Exception as e:
                ara_logger.error(f"BackgroundVoiceService: Asynchronous dispatch error: {e}")
                self.state = STATE_COMMAND_MODE_ACTIVE if self._origin_mode == STATE_COMMAND_MODE_ACTIVE else STATE_BACKGROUND_LISTENING
        else:
            ara_logger.warning("BackgroundVoiceService: No command dispatcher assigned.")
            self.state = STATE_COMMAND_MODE_ACTIVE if self._origin_mode == STATE_COMMAND_MODE_ACTIVE else STATE_BACKGROUND_LISTENING

# Singleton background voice service
background_voice_service = BackgroundVoiceService()
