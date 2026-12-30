import os
import shutil
from pathlib import Path
from dotenv import load_dotenv

# Ensure valid Windows COMSPEC
if os.name == 'nt':
    comspec = os.environ.get("COMSPEC", "")
    if not comspec or not os.path.isfile(comspec):
        sys_cmd = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "cmd.exe")
        if os.path.isfile(sys_cmd):
            os.environ["COMSPEC"] = sys_cmd

# Base paths
BASE_DIR = Path(__file__).resolve().parent.parent
OUTPUT_DIR = BASE_DIR / "output"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
STORAGE_DIR = BASE_DIR / "storage"
STORAGE_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = STORAGE_DIR / "ara_memory.db"

# Load environment
ENV_PATH = BASE_DIR / ".env"
if ENV_PATH.exists():
    load_dotenv(ENV_PATH)
else:
    load_dotenv()

# UI & Display
APP_TITLE = "ARA — Autonomous Reasoning Assistant"
ASSISTANT_NAME = "ARA"
VERSION = "2.0.0"

# Colors & Aesthetic matching reference
THEME_BG = "#030811"
THEME_CARD_BG = "rgba(4, 18, 36, 0.75)"
THEME_CARD_BORDER = "#00d2ff"
THEME_CARD_BORDER_DIM = "#0d4361"
THEME_TEXT_PRIMARY = "#00f0ff"
THEME_TEXT_SECONDARY = "#6bd4ff"
THEME_ACCENT_AMBER = "#ffb020"
THEME_ACCENT_GREEN = "#00ff88"
THEME_ACCENT_RED = "#ff3344"

# AI Provider Settings
AI_PROVIDER = os.getenv("AI_PROVIDER", "ollama").lower()
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.1:8b")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
COHERE_API_KEY = os.getenv("COHERE_API_KEY", "")

# Voice Engine Settings
VOICE_NAME_PREFERENCE = os.getenv("VOICE_NAME_PREFERENCE", "Zira")
VOICE_RATE = int(os.getenv("VOICE_RATE", "185"))
VOICE_VOLUME = float(os.getenv("VOICE_VOLUME", "0.9"))
WAKE_WORD = os.getenv("WAKE_WORD", "ara").lower()

# Location & Weather defaults (Matches reference screenshot Bengaluru)
DEFAULT_CITY = os.getenv("DEFAULT_CITY", "Bengaluru")
DEFAULT_LAT = 12.9716
DEFAULT_LON = 77.5946

# Security & Safety
REQUIRE_APPROVAL_ACTIONS = {
    "send_email",
    "delete_file",
    "run_elevated_command",
    "install_software",
    "format_disk",
    "terminate_system_process"
}

# Auto-detected application executable paths
def get_chrome_path() -> str | None:
    paths = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe")
    ]
    for p in paths:
        if os.path.isfile(p):
            return p
    return shutil.which("chrome")

def get_edge_path() -> str | None:
    paths = [
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"
    ]
    for p in paths:
        if os.path.isfile(p):
            return p
    return shutil.which("msedge")

def get_vscode_path() -> str | None:
    paths = [
        os.path.expandvars(r"%LOCALAPPDATA%\Programs\Microsoft VS Code\Code.exe"),
        r"C:\Program Files\Microsoft VS Code\Code.exe",
        r"C:\Program Files (x86)\Microsoft VS Code\Code.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Programs\Microsoft VS Code\bin\code.cmd"),
        r"C:\Program Files\Microsoft VS Code\bin\code.cmd"
    ]
    for p in paths:
        if os.path.isfile(p):
            return p
    return shutil.which("code")

def get_word_path() -> str | None:
    paths = [
        r"C:\Program Files\Microsoft Office\root\Office16\WINWORD.EXE",
        r"C:\Program Files (x86)\Microsoft Office\root\Office16\WINWORD.EXE"
    ]
    for p in paths:
        if os.path.isfile(p):
            return p
    return shutil.which("winword")
