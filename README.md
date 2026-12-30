# ARA — Advanced AI Voice Assistant for Windows 🚀

ARA (**Autonomous Reasoning Assistant**) is a production-quality, real computer-control desktop AI assistant inspired by Iron Man's JARVIS. Built with **PySide6**, **Windows SAPI5**, **SpeechRecognition**, **psutil**, **python-docx**, and a dual-engine AI router (**Local Ollama** + **Cloud LLM** + **Deterministic Computer Control**), ARA is engineered to actually operate your Windows laptop while displaying every action live on a holographic dark HUD dashboard.

---

## 📸 Startup Dashboard & Interface Design
The user interface faithfully reproduces the futuristic holographic dark HUD aesthetic:
- **Central Holographic Core**: Concentric animated scanning rings, radar tracking arcs, particle dots, and a pulsing cyan reactor indicating real-time assistant states (`STANDBY`, `LISTENING`, `THINKING`, `EXECUTING`, `WAITING FOR APPROVAL`, `SPEAKING`, `ERROR`).
- **Left Sidebar**:
  - **✦ WEATHER Card**: Live temperature, meteorological conditions, humidity, and location (powered by Open-Meteo).
  - **✦ SYSTEM STATUS Card**: Real-time CPU, RAM, Disk, and Battery percentages with glowing progress indicators.
  - **✦ QUICK ACTIONS**: Quick-launch buttons for Voice Command, Screenshot, Web HUD, Lock Screen, and Global Emergency Stop.
- **Center HUD**:
  - Large **Communication Log** displaying user instructions and ARA's responses.
  - Command input box with **Send** button and **Microphone** listening indicator.
- **Right Sidebar**:
  - **✦ FEATURES**: Truthful capability statuses (`Voice: ACTIVE`, `Gesture: AVAILABLE`, `Face ID: NOT CONFIGURED`, `Emotion: NOT CONFIGURED`, `AI Engine: ACTIVE`).
  - **✦ NEWS FEED**: Verified technology and science headlines streamed live from RSS feeds (BBC Tech, Hacker News, Ars Technica) with clickable links and timestamps.
- **Bottom Expandable Panel**:
  - **Live Timeline**: Current task, target application, step-by-step progress checklist, pause, resume, and stop controls.
  - **Terminal Output**: Real-time streaming system logs and tracebacks.
  - **Recent Tasks**: Persistent task history stored in SQLite.

---

## 🛠️ Software Architecture

```
ARA/
├── main.py                     # Main application entry point & lifecycle manager
├── requirements.txt             # Pinned, tested dependencies
├── README.md                   # Complete documentation & usage guide
├── .env.example                # Environment variables template
├── .env                        # Active local configuration
├── config/
│   ├── __init__.py
│   └── settings.py             # Paths, application binaries, security policies
├── ui/
│   ├── __init__.py
│   ├── dashboard.py            # Primary HUD dashboard layout and cards
│   ├── hologram.py             # Animated holographic reactor widget (QPainter)
│   ├── activity_panel.py       # Live execution timeline, terminal log, history tabs
│   ├── approval_dialog.py      # Modal security clearance dialog for sensitive tasks
│   └── styles.qss              # Dark sci-fi QSS stylesheet
├── core/
│   ├── __init__.py
│   ├── assistant.py            # Unified coordinator linking speech, UI, and tools
│   ├── speech_input.py         # Async voice recognition & microphone capture
│   ├── speech_output.py        # Windows SAPI5 offline female voice TTS engine
│   ├── intent_router.py        # Dual-engine intent parser (Ollama LLM + Rule router)
│   ├── task_planner.py         # Task step decomposition
│   ├── task_manager.py         # Asynchronous worker queue and live step streaming
│   ├── permissions.py          # Security policy manager & emergency stop switch
│   ├── memory.py               # Session context & persistent memory manager
│   └── logger.py               # Signaled thread-safe logger for terminal & UI
├── tools/
│   ├── __init__.py
│   ├── windows_control.py      # App launcher, process manager, screenshot, lock
│   ├── browser_control.py      # Visible Chrome/Edge automation & YouTube search
│   ├── email_assistant.py      # Gmail compose & email drafting with approval check
│   ├── research_agent.py       # Multi-source web research with real citations
│   ├── document_agent.py       # Professional Word (.docx) generation & live editing
│   ├── vscode_agent.py         # Autonomous VS Code project builder & self-healing debug
│   ├── installer_agent.py      # Software version inspection & winget verification
│   ├── weather_agent.py        # Live weather metrics from Open-Meteo API
│   ├── news_agent.py           # Real-time RSS technology news fetcher
│   └── system_monitor.py       # Live hardware monitoring (CPU, RAM, Disk, Battery)
├── storage/
│   ├── __init__.py
│   └── database.py             # SQLite persistence for tasks, audit logs, and memories
├── tests/
│   ├── __init__.py
│   ├── test_ara.py             # Automated test suite covering 15 key scenarios
│   └── test_gui.py             # GUI rendering and screenshot verification test
└── output/                     # Generated reports, screenshots, and projects
    ├── projects/               # Autonomous software workspaces (e.g. calculator)
    ├── test_report.docx        # Generated Word documents
    └── ara_gui_verification.png# Rendered dashboard verification screenshot
```

---

## ⚡ Quick Start Guide

### 1. Requirements
- **OS**: Windows 10 or Windows 11 (64-bit).
- **Python**: Python 3.11 or 3.12.
- **Audio**: Microphone and speakers/headphones for voice interaction.
- **Local AI (Optional but Recommended)**: [Ollama](https://ollama.com/) with `llama3.1:8b` (already installed and supported).

### 2. Launching ARA

#### Option A: Run in Browser (Web HUD)
To launch ARA in your browser (Chrome or Edge):
```powershell
cd "c:\Users\Darshan\Downloads\ara(jarvis)\ARA"
python web_app.py
```
*(or `python main.py --web`)*  
ARA will automatically start the local server and open `http://127.0.0.1:5000` in Google Chrome / Edge with HTML5 animated holographic HUD, browser speech recognition, and live Windows automation.

#### Option B: Run Native Desktop Application (PySide6)
To launch the native Windows desktop HUD:
```powershell
cd "c:\Users\Darshan\Downloads\ara(jarvis)\ARA"
python main.py
```

---

## 🎙️ Supported Commands & Voice Workflows

You can either click the **Microphone (🎤)** button / **Voice Command** button and speak, or type into the command box and click **SEND**:

| Command | Action Executed by ARA |
| :--- | :--- |
| `"ARA, open Chrome."` | Locates Google Chrome executable on disk, launches the visible browser, and confirms PID. |
| `"Open YouTube and search for Python tutorials."` | Launches browser, navigates to YouTube, and executes the search query live. |
| `"Open Gmail and help me send an email to prof@university.edu"` | Opens visible Gmail compose window with pre-filled fields and requests explicit human approval before sending. |
| `"Research artificial intelligence in healthcare and create a professional Word report."` | Performs multi-source research on Wikipedia and official sources, extracts citations, builds a styled `.docx` report with executive summary, tables, and references, and opens it. |
| `"Edit the document and change this heading to blue."` | Modifies heading #1 formatting in the active report to executive blue with increased font size and saves the file. |
| `"Create a calculator project in VS Code, write the code, debug it, and run it."` | Creates dedicated folder `output/projects/ara_calculator`, writes `app.py` (Tkinter GUI), `test_calculator.py`, `README.md`, executes unit tests, opens project in VS Code, and launches the live calculator window! |
| `"Install Python if it is not installed."` | Inspects system PATH, detects existing Python 3.12, confirms health, and prevents redundant reinstallation. |
| `"What is the weather?"` | Fetches real-time temperature, humidity, and condition for Bengaluru (or any requested city) and updates HUD. |
| `"Show me the latest news."` | Fetches real-time technology headlines from BBC Tech and Hacker News. |
| `"Take a screenshot."` | Captures full desktop screenshot and saves PNG file to `output/`. |
| `"Lock screen."` | Safely locks the Windows workstation using Win32 API. |
| `"Emergency Stop"` | Halts all automated background tasks and blocks computer control immediately. |

---

## 🛡️ Security, Safety & Human Approval Protocols

ARA operates under strict security boundaries:
1. **Human Clearance Required**: Any sensitive action (dispatching emails, deleting files, running elevated installers, or modifying system configurations) pauses execution and pops up the **ARA Security Clearance Modal** requiring explicit human approval.
2. **Emergency Stop Button**: The prominent red button on the HUD immediately disengages automation, terminates active background tasks, and cancels any pending actions.
3. **Restricted Workspace**: Automated file and project creation is sandboxed within the project's `output/` directory by default.
4. **Credential Privacy**: ARA never reads, exposes, or persists passwords, OAuth tokens, or secret keys.

---

## 🧪 Automated Verification & Test Results

Run the full automated test suite anytime:
```powershell
python -m unittest tests/test_ara.py
```
**Test Results:**
```
Ran 15 tests in 7.620s
OK
```
All 15 scenarios (database memory, intent routing, weather, news RSS, web research without fabricated citations, Word document generation & heading editing, autonomous VS Code project generation, self-healing syntax debugging, Python installation check, email drafting with preview, and emergency stop enforcement) pass with 100% reliability.

To verify GUI rendering and update the verification screenshot:
```powershell
python tests/test_gui.py
```
Outputs `output/ara_gui_verification.png`.
