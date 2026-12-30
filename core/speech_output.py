import queue
import re
import threading
import time
import pythoncom
from PySide6.QtCore import QObject, Signal
from config.settings import VOICE_NAME_PREFERENCE, VOICE_RATE, VOICE_VOLUME
from core.logger import ara_logger


def _clean_for_tts(text: str) -> str:
    """Strip HTML tags, entities, and emojis so SAPI5 and Web Speech read cleanly."""
    if not text:
        return ""
    clean = re.sub(r'<[^>]+>', ' ', text)
    clean = clean.replace("&amp;", "and").replace("&lt;", " ").replace("&gt;", " ")
    # Remove emoji / non-printable unicode blocks that make TTS stutter or fail
    clean = re.sub(r'[^\x20-\x7E\u00A0-\u024F\s.,!?\'"():;\-/°%]', ' ', clean)
    clean = re.sub(r'\s+', ' ', clean).strip()
    return clean


class SpeechOutput(QObject):
    """Reliable Windows TTS Engine using direct COM SAPI.SpVoice in an async worker thread."""
    speaking_started = Signal(str)
    speaking_finished = Signal()

    def __init__(self, voice_preference: str = VOICE_NAME_PREFERENCE, rate: int = VOICE_RATE, volume: float = VOICE_VOLUME):
        super().__init__()
        self.voice_preference = voice_preference
        self.rate = rate
        self.volume = volume
        self._queue: queue.Queue = queue.Queue()
        self._running = True
        self._is_speaking = False
        self._engine = None  # truthy string "sapi5_com" when ready

        self._worker_thread = threading.Thread(target=self._speech_worker, daemon=True, name="ARA_TTS_Worker")
        self._worker_thread.start()

    def _speech_worker(self):
        """Worker thread loop using direct win32com SAPI.SpVoice (avoids pyttsx3 thread deadlocks)."""
        pythoncom.CoInitialize()
        sp_voice = None
        try:
            try:
                import win32com.client
                sp_voice = win32com.client.Dispatch("SAPI.SpVoice")
                voices = sp_voice.GetVoices()
                selected_idx = 0
                pref = (self.voice_preference or "Zira").lower()
                for i in range(voices.Count):
                    desc = voices.Item(i).GetDescription()
                    if pref in desc.lower():
                        selected_idx = i
                        break
                if voices.Count > 0:
                    sp_voice.Voice = voices.Item(selected_idx)
                    ara_logger.info(f"TTS voice initialized: {voices.Item(selected_idx).GetDescription()}")
                # Map WPM ~185 -> SAPI Rate (-10..10), default 1 for crisp pace
                sp_voice.Rate = 1
                sp_voice.Volume = max(0, min(100, int(float(self.volume) * 100)))
                self._engine = "sapi5_com"
            except Exception as ex_init:
                ara_logger.warning(f"SAPI5 COM initialization notice: {ex_init}. Browser Web Speech API will handle audio.")
                sp_voice = None
                self._engine = None

            while self._running:
                try:
                    text = self._queue.get(timeout=0.2)
                    if text is None:
                        break

                    clean_text = _clean_for_tts(text)
                    if not clean_text:
                        self._queue.task_done()
                        continue

                    self._is_speaking = True
                    self.speaking_started.emit(clean_text)
                    if sp_voice is not None:
                        try:
                            # Synchronous speak on dedicated worker thread (flag 0)
                            sp_voice.Speak(clean_text, 0)
                        except Exception as sp_ex:
                            ara_logger.warning(f"SAPI Speak warning: {sp_ex}")
                    else:
                        time.sleep(0.05)

                    self._is_speaking = False
                    self.speaking_finished.emit()
                    self._queue.task_done()
                except queue.Empty:
                    continue
                except Exception as e:
                    self._is_speaking = False
                    self.speaking_finished.emit()
                    ara_logger.error(f"TTS Engine execution error: {e}")
                    time.sleep(0.1)
        finally:
            pythoncom.CoUninitialize()

    def is_speaking(self) -> bool:
        """Return True if TTS is actively speaking audio."""
        return self._is_speaking

    def speak(self, text: str):
        """Enqueue short, clean speech text for utterance (drops stale backlog if > 2)."""
        clean_text = _clean_for_tts(text)
        if not clean_text:
            return
        # Prevent old speech pile-up
        while self._queue.qsize() >= 2:
            try:
                self._queue.get_nowait()
                self._queue.task_done()
            except Exception:
                break
        ara_logger.info(f"ARA Speaking: '{clean_text}'")
        self._queue.put(clean_text)

    def stop(self):
        """Stop current speech and clear queue."""
        while not self._queue.empty():
            try:
                self._queue.get_nowait()
                self._queue.task_done()
            except Exception:
                break
        self._is_speaking = False
        self.speaking_finished.emit()

    def close(self):
        self._running = False
        self._queue.put(None)
        if self._worker_thread.is_alive():
            self._worker_thread.join(timeout=1.0)
