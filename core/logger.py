import sys
import logging
from datetime import datetime
from PySide6.QtCore import QObject, Signal

class SignaledLogger(QObject):
    """Thread-safe logger that emits Qt signals to update GUI live terminal/log panels."""
    log_emitted = Signal(str, str, str) # level, message, timestamp

    def __init__(self):
        super().__init__()
        self.logger = logging.getLogger("ARA")
        self.logger.setLevel(logging.INFO)
        
        # Ensure stdout handles Unicode without cp1252 crashes
        if hasattr(sys.stdout, 'reconfigure'):
            try:
                sys.stdout.reconfigure(encoding='utf-8', errors='replace')
            except Exception:
                pass

        # Console handler
        ch = logging.StreamHandler(sys.stdout)
        ch.setLevel(logging.INFO)
        formatter = logging.Formatter("[%(asctime)s] [%(levelname)s] %(message)s", datefmt="%H:%M:%S")
        ch.setFormatter(formatter)
        if not self.logger.handlers:
            self.logger.addHandler(ch)

    def log(self, level: str, msg: str):
        ts = datetime.now().strftime("%H:%M:%S")
        lvl = level.upper()
        if lvl == "INFO":
            self.logger.info(msg)
        elif lvl == "WARNING":
            self.logger.warning(msg)
        elif lvl == "ERROR":
            self.logger.error(msg)
        elif lvl == "DEBUG":
            self.logger.debug(msg)
        try:
            self.log_emitted.emit(lvl, msg, ts)
        except RuntimeError:
            pass

    def info(self, msg: str, *args, **kwargs):
        self.log("INFO", msg)

    def warning(self, msg: str, *args, **kwargs):
        self.log("WARNING", msg)

    def error(self, msg: str, *args, **kwargs):
        self.log("ERROR", msg)

    def debug(self, msg: str, *args, **kwargs):
        self.log("DEBUG", msg)

# Singleton logger instance
ara_logger = SignaledLogger()
