import threading
import time
import speech_recognition as sr
from PySide6.QtCore import QObject, Signal
from config.settings import WAKE_WORD
from core.logger import ara_logger

class SpeechInput(QObject):
    """Speech recognition engine running in an asynchronous background thread."""
    listening_started = Signal()
    speech_detected = Signal()
    processing_audio = Signal()
    recognition_succeeded = Signal(str)
    recognition_failed = Signal(str)
    listening_stopped = Signal()

    def __init__(self, energy_threshold: int = 300, pause_threshold: float = 0.8):
        super().__init__()
        self.recognizer = sr.Recognizer()
        self.recognizer.energy_threshold = energy_threshold
        self.recognizer.dynamic_energy_threshold = True
        self.recognizer.pause_threshold = pause_threshold
        self._is_listening = False
        self._thread = None
        self._stop_event = threading.Event()
        self.mic_available = self._check_mic_available()

    def _check_mic_available(self) -> bool:
        try:
            mics = sr.Microphone.list_microphone_names()
            return len(mics) > 0
        except Exception:
            return False

    def is_listening(self) -> bool:
        return self._is_listening

    def start_listening_phrase(self):
        """Start listening for a single voice phrase in a worker thread."""
        if self._is_listening:
            return
        
        self._stop_event.clear()
        self._is_listening = True
        self.listening_started.emit()
        ara_logger.info("Microphone activated. Listening...")

        self._thread = threading.Thread(target=self._listen_worker, daemon=True, name="ARA_Speech_Worker")
        self._thread.start()

    def stop_listening(self):
        """Cancel/stop current microphone capture."""
        self._stop_event.set()
        self._is_listening = False
        self.listening_stopped.emit()
        ara_logger.info("Microphone listening stopped.")

    def _listen_worker(self):
        try:
            with sr.Microphone() as source:
                # Adjust quickly for ambient noise
                self.recognizer.adjust_for_ambient_noise(source, duration=0.4)
                if self._stop_event.is_set():
                    return
                
                self.speech_detected.emit()
                audio = self.recognizer.listen(source, timeout=6.0, phrase_time_limit=10.0)
                
            if self._stop_event.is_set():
                return
            
            self.processing_audio.emit()
            ara_logger.info("Processing voice audio...")
            
            # Recognize using Google Speech Recognition
            try:
                text = self.recognizer.recognize_google(audio)
                if text and text.strip():
                    ara_logger.info(f"Voice recognized: '{text}'")
                    self.recognition_succeeded.emit(text.strip())
                else:
                    self.recognition_failed.emit("No speech detected.")
            except sr.UnknownValueError:
                ara_logger.warning("Voice unrecognized or unclear.")
                self.recognition_failed.emit("Could not understand audio. Please repeat clearly.")
            except sr.RequestError as e:
                ara_logger.error(f"Speech service error: {e}")
                self.recognition_failed.emit(f"Speech service error: {e}")

        except sr.WaitTimeoutError:
            ara_logger.info("Microphone timed out (no speech detected).")
            self.recognition_failed.emit("Listening timed out. No speech detected.")
        except Exception as e:
            ara_logger.error(f"Microphone capture error: {e}")
            self.recognition_failed.emit(f"Microphone error: {e}")
        finally:
            self._is_listening = False
            self.listening_stopped.emit()
