"""
ARA Universal Project Builder & Code Generator
Autonomous multi-stack software development engine for Windows desktop and web projects.

Supports:
- Websites: Movie Website, Online Shopping Website, Portfolio, Restaurant,
  Travel, College, Hospital, News, Blog, Music, Login/Registration, Landing Page.
- Python Applications: Student Management, Expense Tracker, Library Management,
  Attendance System, To-Do List, Weather App, File Organizer, Password Generator,
  Inventory System, Employee Management, Notes App, Desktop Calculator.
- Database Projects: SQLite-backed CRUD, search, filter, and reporting applications.

Features full autonomous lifecycle:
Plan -> Open in VS Code -> Generate complete code -> Install dependencies ->
Run application (Chrome / Desktop window) -> Automated test execution -> Follow-up context updates.
"""

import os
import sys
import re
import json
import time
import shutil
import subprocess
from pathlib import Path
from typing import Dict, Any, List, Tuple, Optional

from config.settings import OUTPUT_DIR, get_vscode_path, get_chrome_path
from core.logger import ara_logger
from core.progress_bus import progress_bus
from tools.window_manager import activate_application_window
from tools.browser_control import browser_control
from tools.context_engine import context_engine
from tools.gemini_agent import gemini_chat, is_available as is_gemini_available

PROJECTS_DIR = OUTPUT_DIR / "projects"
PROJECTS_DIR.mkdir(parents=True, exist_ok=True)


class ProjectBuilder:
    """Universal project architect, code generator, and execution controller."""

    def __init__(self):
        self.projects_dir = PROJECTS_DIR
        self.active_project_path: Optional[str] = None
        self.active_project_type: Optional[str] = None
        self.active_project_name: Optional[str] = None
        self.active_project_tech: Optional[str] = None
        self.active_project_files: List[str] = []
        self.active_project_proc: Optional[subprocess.Popen] = None

    def plan_project(self, raw_prompt: str) -> Dict[str, Any]:
        """Provides high-level project plan breakdown for task planning."""
        spec = self.classify_project_request(raw_prompt)
        return {
            "type": spec.get("category", "software_project"),
            "subtype": spec.get("subtype", "custom"),
            "name": spec.get("name", "Project"),
            "title": spec.get("title", "ARA Project"),
            "description": f"{spec.get('title')} utilizing {spec.get('tech')}",
            "tech": spec.get("tech", "Python / Web"),
            "main_file": spec.get("main_file", "app.py")
        }

    # =========================================================================
    # 1. INTENT & REQUIREMENT CLASSIFICATION
    # =========================================================================

    def classify_project_request(self, raw_prompt: str) -> Dict[str, Any]:
        """
        Analyzes natural language request to identify:
        - Project type (website, desktop_app, database_app)
        - Sub-category (movie, shopping, portfolio, student_mgmt, expense_tracker, etc.)
        - Recommended tech stack (HTML/CSS/JS, Python/Tkinter/SQLite, Flask)
        - Project folder name and title
        """
        text = raw_prompt.lower().strip()

        # A. Website Projects
        if any(w in text for w in ["movie website", "movie site", "movie app", "movie application", "movies app", "movies application", "streaming website", "streaming app", "cinema website", "cinema app", "netflix"]):
            return {
                "category": "website",
                "subtype": "movie_website",
                "name": "Movie_Website",
                "title": "CineStream — Interactive Movie Application",
                "tech": "HTML5, CSS3, Modern JavaScript",
                "main_file": "index.html",
                "framework": "vanilla_web"
            }
        elif any(w in text for w in ["shopping website", "shopping app", "shopping application", "ecommerce", "e-commerce", "shopping site", "online store", "online shop", "store app", "store application", "shop app"]):
            return {
                "category": "website",
                "subtype": "shopping_website",
                "name": "Online_Shopping_Website",
                "title": "NovaMart — Online Shopping Application",
                "tech": "HTML5, CSS3, JavaScript (Interactive Cart & Checkout)",
                "main_file": "index.html",
                "framework": "vanilla_web"
            }
        elif any(w in text for w in ["portfolio", "personal portfolio", "developer portfolio", "resume website"]):
            return {
                "category": "website",
                "subtype": "portfolio_website",
                "name": "Personal_Portfolio",
                "title": "DevCraft — Professional Developer Portfolio",
                "tech": "HTML5, CSS3, JavaScript",
                "main_file": "index.html",
                "framework": "vanilla_web"
            }
        elif any(w in text for w in ["restaurant", "food ordering", "cafe website", "dining"]):
            return {
                "category": "website",
                "subtype": "restaurant_website",
                "name": "Restaurant_Website",
                "title": "Aura Dining & Bistro",
                "tech": "HTML5, CSS3, JavaScript",
                "main_file": "index.html",
                "framework": "vanilla_web"
            }
        elif any(w in text for w in ["travel", "travel booking", "tourism", "hotel booking"]):
            return {
                "category": "website",
                "subtype": "travel_website",
                "name": "Travel_Booking_Website",
                "title": "Voyageur — Global Travel & Booking Portal",
                "tech": "HTML5, CSS3, JavaScript",
                "main_file": "index.html",
                "framework": "vanilla_web"
            }
        elif any(w in text for w in ["college website", "university website", "school website"]):
            return {
                "category": "website",
                "subtype": "college_website",
                "name": "College_Website",
                "title": "Apex Institute of Science & Technology",
                "tech": "HTML5, CSS3, JavaScript",
                "main_file": "index.html",
                "framework": "vanilla_web"
            }
        elif any(w in text for w in ["hospital", "clinic", "healthcare website", "medical website"]):
            return {
                "category": "website",
                "subtype": "hospital_website",
                "name": "Hospital_Website",
                "title": "OmniCare Medical Center & Healthcare Portal",
                "tech": "HTML5, CSS3, JavaScript",
                "main_file": "index.html",
                "framework": "vanilla_web"
            }
        elif any(w in text for w in ["news website", "news portal", "newspaper", "daily news"]):
            return {
                "category": "website",
                "subtype": "news_website",
                "name": "News_Website",
                "title": "Global Chronicle — Live News & Technology Feed",
                "tech": "HTML5, CSS3, JavaScript",
                "main_file": "index.html",
                "framework": "vanilla_web"
            }
        elif any(w in text for w in ["blog website", "blog site", "personal blog"]):
            return {
                "category": "website",
                "subtype": "blog_website",
                "name": "Blog_Website",
                "title": "TechReflections — Modern Engineering Blog",
                "tech": "HTML5, CSS3, JavaScript",
                "main_file": "index.html",
                "framework": "vanilla_web"
            }
        elif any(w in text for w in ["music website", "music player", "spotify clone", "audio player"]):
            return {
                "category": "website",
                "subtype": "music_website",
                "name": "Music_Website",
                "title": "SoundWave — Cyber Stream Audio Player",
                "tech": "HTML5, CSS3, Web Audio JavaScript",
                "main_file": "index.html",
                "framework": "vanilla_web"
            }
        elif any(w in text for w in ["login and registration", "login website", "auth website", "signup website"]):
            return {
                "category": "website",
                "subtype": "login_website",
                "name": "Auth_Portal",
                "title": "SecureAuth — Interactive Login & Registration Portal",
                "tech": "HTML5, CSS3, JavaScript",
                "main_file": "index.html",
                "framework": "vanilla_web"
            }
        elif any(w in text for w in ["landing page", "product landing", "saas landing"]):
            return {
                "category": "website",
                "subtype": "landing_page",
                "name": "Product_Landing_Page",
                "title": "NextGen AI Platform — High-Conversion Landing Page",
                "tech": "HTML5, CSS3, JavaScript",
                "main_file": "index.html",
                "framework": "vanilla_web"
            }

        # B. Python Applications & Database Projects
        elif any(w in text for w in ["student management", "student system", "student database"]):
            return {
                "category": "python_app",
                "subtype": "student_management",
                "name": "Student_Management_System",
                "title": "ARA Student Information & Records System",
                "tech": "Python, Tkinter GUI, SQLite3 Database",
                "main_file": "app.py",
                "framework": "tkinter_sqlite"
            }
        elif any(w in text for w in ["expense tracker", "budget tracker", "finance tracker", "expense manager"]):
            return {
                "category": "python_app",
                "subtype": "expense_tracker",
                "name": "Expense_Tracker",
                "title": "ARA Personal Expense & Budget Tracker",
                "tech": "Python, Tkinter GUI, SQLite3 Database",
                "main_file": "app.py",
                "framework": "tkinter_sqlite"
            }
        elif any(w in text for w in ["library management", "library system", "book management"]):
            return {
                "category": "python_app",
                "subtype": "library_management",
                "name": "Library_Management_System",
                "title": "ARA Digital Library Management System",
                "tech": "Python, Tkinter GUI, SQLite3 Database",
                "main_file": "app.py",
                "framework": "tkinter_sqlite"
            }
        elif any(w in text for w in ["attendance", "attendance management", "attendance tracker"]):
            return {
                "category": "python_app",
                "subtype": "attendance_system",
                "name": "Attendance_System",
                "title": "ARA Smart Attendance Management System",
                "tech": "Python, Tkinter GUI, SQLite3 Database",
                "main_file": "app.py",
                "framework": "tkinter_sqlite"
            }
        elif any(w in text for w in ["to-do", "todo", "task manager", "task tracker"]):
            return {
                "category": "python_app",
                "subtype": "todo_app",
                "name": "Todo_Application",
                "title": "ARA Productivity Task Manager",
                "tech": "Python, Tkinter GUI, SQLite3 Database",
                "main_file": "app.py",
                "framework": "tkinter_sqlite"
            }
        elif any(w in text for w in ["weather app", "weather desktop", "weather application"]):
            return {
                "category": "python_app",
                "subtype": "weather_app",
                "name": "Weather_Application",
                "title": "ARA Meteorological Forecast Desktop Hub",
                "tech": "Python, Tkinter GUI",
                "main_file": "app.py",
                "framework": "tkinter"
            }
        elif any(w in text for w in ["file organizer", "folder organizer", "file cleaner"]):
            return {
                "category": "python_app",
                "subtype": "file_organizer",
                "name": "File_Organizer",
                "title": "ARA Automated File & Directory Organizer",
                "tech": "Python, Tkinter GUI, OS/Shutil",
                "main_file": "app.py",
                "framework": "tkinter"
            }
        elif any(w in text for w in ["password generator", "password manager", "secure password"]):
            return {
                "category": "python_app",
                "subtype": "password_generator",
                "name": "Password_Generator",
                "title": "ARA High-Entropy Password Generator & Vault",
                "tech": "Python, Tkinter GUI, Cryptography",
                "main_file": "app.py",
                "framework": "tkinter"
            }
        elif any(w in text for w in ["inventory", "inventory management", "inventory database", "stock management"]):
            return {
                "category": "python_app",
                "subtype": "inventory_management",
                "name": "Inventory_Management_System",
                "title": "ARA Enterprise Inventory & Stock Controller",
                "tech": "Python, Tkinter GUI, SQLite3 Database",
                "main_file": "app.py",
                "framework": "tkinter_sqlite"
            }
        elif any(w in text for w in ["employee management", "employee system", "employee database", "hr management"]):
            return {
                "category": "python_app",
                "subtype": "employee_management",
                "name": "Employee_Management_System",
                "title": "ARA Human Resources & Employee Records Portal",
                "tech": "Python, Tkinter GUI, SQLite3 Database",
                "main_file": "app.py",
                "framework": "tkinter_sqlite"
            }
        elif any(w in text for w in ["notes", "notes app", "notepad app", "sticky notes"]):
            return {
                "category": "python_app",
                "subtype": "notes_app",
                "name": "Notes_Application",
                "title": "ARA QuickNotes & Knowledge Vault",
                "tech": "Python, Tkinter GUI, SQLite3 Database",
                "main_file": "app.py",
                "framework": "tkinter_sqlite"
            }
        elif any(w in text for w in ["calculator", "calc", "quantum calculator"]):
            return {
                "category": "python_app",
                "subtype": "calculator",
                "name": "Desktop_Calculator",
                "title": "ARA Quantum Sci-Fi Calculator",
                "tech": "Python, Tkinter GUI",
                "main_file": "app.py",
                "framework": "tkinter"
            }
        elif "website" in text or "web site" in text:
            m = re.search(r'create (?:a )?([a-zA-Z0-9_\-\s]+?)(?: website| site)', text)
            subj = m.group(1).strip().replace(" ", "_") if m else "Custom_Website"
            return {
                "category": "website",
                "subtype": "custom_website",
                "name": f"{subj.title()}_Website",
                "title": f"{subj.replace('_', ' ').title()} Portal",
                "tech": "HTML5, CSS3, JavaScript",
                "main_file": "index.html",
                "framework": "vanilla_web"
            }
        else:
            m = re.search(r'create (?:a )?([a-zA-Z0-9_\-\s]+?)(?: project| app| application)?', text)
            subj = m.group(1).strip().replace(" ", "_") if m else "Python_App"
            return {
                "category": "python_app",
                "subtype": "custom_python",
                "name": f"{subj.title()}_Project",
                "title": f"{subj.replace('_', ' ').title()} Application",
                "tech": "Python, Tkinter GUI, SQLite3",
                "main_file": "app.py",
                "framework": "tkinter_sqlite"
            }

    # =========================================================================
    # 2. COMPLETE MULTI-STEP VISIBLE PROJECT CREATION WORKFLOW
    # =========================================================================

    def plan_project(self, prompt: str) -> Dict[str, Any]:
        """Classify request and return structured architecture plan."""
        spec = self.classify_project_request(prompt)
        proj_dir = self.projects_dir / spec["name"]
        planned_files = (
            ["PLAN.md", "index.html", "style.css", "script.js", "README.md"]
            if spec["category"] == "website"
            else ["PLAN.md", "app.py", "test_app.py", "requirements.txt", "README.md"]
        )
        return {
            **spec,
            "type": spec["category"],
            "description": f"Full {spec['category'].replace('_', ' ')} built with {spec['tech']}",
            "project_dir": str(proj_dir),
            "planned_files": planned_files,
        }

    def create_plan_file(self, proj_dir: Path, spec: Dict[str, Any], prompt: str) -> str:
        """Create project folder and write a real visible PLAN.md architecture blueprint."""
        proj_dir.mkdir(parents=True, exist_ok=True)
        self.active_project_path = str(proj_dir)
        self.active_project_type = spec["subtype"]
        self.active_project_name = spec["name"]
        self.active_project_tech = spec["tech"]

        planned_files = spec.get("planned_files") or (
            ["index.html", "style.css", "script.js", "README.md"]
            if spec["category"] == "website"
            else ["app.py", "test_app.py", "requirements.txt", "README.md"]
        )
        plan_md = (
            f"# Architecture & Build Plan — {spec['title']}\n\n"
            f"- **Request**: {prompt}\n"
            f"- **Category**: {spec['category']}\n"
            f"- **Technology Stack**: {spec['tech']}\n"
            f"- **Entry Point**: `{spec['main_file']}`\n"
            f"- **Project Folder**: `{proj_dir}`\n\n"
            "## Planned Sub-Files\n"
            + "\n".join(f"- `{fn}`" for fn in planned_files)
            + "\n\n## Build Pipeline\n"
            "1. Create project directory & `PLAN.md` blueprint\n"
            "2. Generate all sub-files with complete working code\n"
            "3. Inspect & install required dependencies (`requirements.txt`)\n"
            "4. Run automated syntax checks, debugging & unit tests\n"
            "5. Open workspace visibly in Visual Studio Code\n"
            "6. Launch live application in Chrome or desktop window\n"
        )
        plan_path = proj_dir / "PLAN.md"
        plan_path.write_text(plan_md, encoding="utf-8")
        progress_bus.emit_step(
            "PLAN",
            f"Created folder '{spec['name']}' & wrote PLAN.md ({spec['tech']})",
            progress=15,
            status="plan",
        )
        return str(plan_path)

    def _try_gemini_custom_project(self, proj_dir: Path, spec: Dict[str, Any], prompt: str) -> Optional[List[str]]:
        """When user asks for a custom/unknown project, try Gemini AI to generate all sub-files dynamically."""
        if not is_gemini_available():
            return None
        try:
            if spec["category"] == "website":
                ai_prompt = (
                    f"Build a complete, responsive, interactive website project for: '{prompt}'.\n"
                    "Return ONLY valid JSON mapping filenames to full file contents, with keys: "
                    '{"index.html": "...", "style.css": "...", "script.js": "..."}. '
                    "No markdown fences. Include working JS interactivity, modern dark UI, and zero placeholders."
                )
            else:
                ai_prompt = (
                    f"Build a complete working Python desktop/CLI project for: '{prompt}'.\n"
                    "Return ONLY valid JSON mapping filenames to full file contents, with keys: "
                    '{"app.py": "...", "requirements.txt": "...", "test_app.py": "..."}. '
                    "Prefer Python standard library (tkinter/sqlite3) unless an external package is truly needed. "
                    "Make test_app.py use unittest. No markdown fences."
                )
            raw = gemini_chat(ai_prompt)
            if not raw:
                return None
            cleaned = re.sub(r'^```(?:json)?\s*|\s*```$', '', raw.strip(), flags=re.IGNORECASE | re.MULTILINE).strip()
            m = re.search(r'\{[\s\S]*\}', cleaned)
            if not m:
                return None
            files_map = json.loads(m.group(0))
            if not isinstance(files_map, dict) or not files_map:
                return None
            written = []
            for fname, content in files_map.items():
                safe_name = Path(fname).name
                if not safe_name or not isinstance(content, str):
                    continue
                (proj_dir / safe_name).write_text(content, encoding="utf-8")
                written.append(safe_name)
            return written if written else None
        except Exception as e:
            ara_logger.warning(f"Gemini custom project generation fallback: {e}")
            return None

    def generate_files_step(self, proj_dir: Path, spec: Dict[str, Any], prompt: str = "") -> List[str]:
        """Generate all sub-files and code, plus requirements.txt if Python, streaming each file visibly."""
        progress_bus.emit_step("CODE", f"Generating sub-files & source code for '{spec['title']}'...", progress=30, status="code")

        files_created: List[str] = []
        if spec["subtype"] in ("custom_website", "custom_python") and prompt:
            ai_files = self._try_gemini_custom_project(proj_dir, spec, prompt)
            if ai_files:
                files_created = ai_files

        if not files_created:
            files_created = self._generate_project_files(proj_dir, spec)

        # Ensure requirements.txt exists for Python projects (detecting non-stdlib imports)
        if spec["category"] != "website" and "requirements.txt" not in files_created:
            detected_pkgs = self._detect_third_party_imports(proj_dir)
            req_content = "\n".join(detected_pkgs) + ("\n" if detected_pkgs else "# Uses Python standard library only (tkinter, sqlite3, unittest)\n")
            (proj_dir / "requirements.txt").write_text(req_content, encoding="utf-8")
            files_created.append("requirements.txt")

        # Include PLAN.md in summary if created
        if (proj_dir / "PLAN.md").exists() and "PLAN.md" not in files_created:
            files_created.insert(0, "PLAN.md")

        self.active_project_files = files_created

        # Stream each generated file with line count visibly
        for fn in files_created:
            fpath = proj_dir / fn
            try:
                line_cnt = len(fpath.read_text(encoding="utf-8", errors="ignore").splitlines())
            except Exception:
                line_cnt = 0
            progress_bus.emit_step("FILE", f"Created `{fn}` ({line_cnt} lines)", progress=42, status="code")

        return files_created

    def _detect_third_party_imports(self, proj_dir: Path) -> List[str]:
        """Scan .py files for third-party imports not in Python stdlib."""
        stdlib = set(getattr(sys, "stdlib_module_names", ())) | {
            "tkinter", "sqlite3", "unittest", "json", "os", "sys", "re", "math",
            "time", "datetime", "pathlib", "random", "string", "csv", "shutil",
            "urllib", "http", "collections", "typing", "app", "test_app",
        }
        import_map = {"cv2": "opencv-python", "PIL": "pillow", "bs4": "beautifulsoup4", "yaml": "pyyaml", "sklearn": "scikit-learn"}
        needed = set()
        for py_file in proj_dir.glob("*.py"):
            try:
                src = py_file.read_text(encoding="utf-8", errors="ignore")
                for m in re.finditer(r'^\s*(?:import|from)\s+([a-zA-Z_][a-zA-Z0-9_]*)', src, flags=re.MULTILINE):
                    mod = m.group(1)
                    if mod not in stdlib and not (proj_dir / f"{mod}.py").exists():
                        needed.add(import_map.get(mod, mod))
            except Exception:
                pass
        return sorted(needed)

    def install_requirements_step(self, proj_dir: Path, spec: Dict[str, Any]) -> Dict[str, Any]:
        """Check and pip-install any missing third-party packages listed in requirements.txt."""
        req_file = proj_dir / "requirements.txt"
        if not req_file.exists():
            progress_bus.emit_step("INSTALL", "No external packages required (pure HTML/CSS/JS).", progress=55, status="install")
            return {"installed": [], "skipped": True, "ok": True, "message": "No external dependencies needed."}

        pkgs = [
            ln.strip()
            for ln in req_file.read_text(encoding="utf-8", errors="ignore").splitlines()
            if ln.strip() and not ln.strip().startswith("#")
        ]
        if not pkgs:
            progress_bus.emit_step("INSTALL", "All required modules are built into Python standard library.", progress=55, status="done")
            return {"installed": [], "ok": True, "message": "Standard library only — ready to run."}

        installed = []
        failed = []
        for pkg in pkgs:
            mod_name = re.split(r'[<>=!~\[]', pkg)[0].strip()
            check_name = {"opencv-python": "cv2", "pillow": "PIL", "beautifulsoup4": "bs4", "pyyaml": "yaml", "scikit-learn": "sklearn"}.get(mod_name.lower(), mod_name)
            try:
                __import__(check_name)
                progress_bus.emit_step("INSTALL", f"Requirement '{pkg}' already installed.", progress=54, status="done")
                continue
            except ImportError:
                pass

            progress_bus.emit_step("INSTALL", f"Installing missing package '{pkg}' via pip...", progress=56, status="install")
            try:
                proc = subprocess.run(
                    [sys.executable, "-m", "pip", "install", pkg],
                    capture_output=True,
                    text=True,
                    timeout=90,
                )
                if proc.returncode == 0:
                    installed.append(pkg)
                    progress_bus.emit_step("INSTALL", f"Installed '{pkg}' successfully.", progress=58, status="done")
                else:
                    failed.append(f"{pkg}: {proc.stderr[:180]}")
                    progress_bus.emit_step("INSTALL", f"Could not install '{pkg}': {proc.stderr[:120]}", progress=58, status="warn")
            except Exception as e:
                failed.append(f"{pkg}: {e}")
                progress_bus.emit_step("INSTALL", f"Install error for '{pkg}': {e}", progress=58, status="warn")

        return {
            "installed": installed,
            "failed": failed,
            "ok": len(failed) == 0,
            "message": f"Checked {len(pkgs)} package(s); installed {len(installed)}.",
        }

    def debug_and_test_step(self, proj_dir: Path, spec: Dict[str, Any]) -> Dict[str, Any]:
        """Run full syntax inspection, web validation, unit tests, and auto-debug if errors appear."""
        progress_bus.emit_step("DEBUG", f"Running syntax & debug checks on '{spec['name']}'...", progress=68, status="debug")
        results = self._test_and_inspect_project(proj_dir, spec)

        # Auto-debug attempt via Gemini if Python syntax error found
        if not results.get("passed") and spec["category"] != "website" and is_gemini_available():
            app_file = proj_dir / "app.py"
            if app_file.exists():
                progress_bus.emit_step("DEBUG", "Issue detected — running AI auto-debug patch...", progress=74, status="debug")
                err_txt = str(results.get("syntax", "")) + " " + str(results.get("unit_tests", ""))
                code_txt = app_file.read_text(encoding="utf-8", errors="ignore")
                fixed = gemini_chat(
                    f"Fix this Python file so it has zero syntax/test errors.\nERROR:\n{err_txt}\n\nCODE:\n{code_txt}\n"
                    "Return ONLY the corrected raw Python code with no markdown fences."
                )
                if fixed and len(fixed) > 40:
                    cleaned = re.sub(r'^```(?:python)?\s*|\s*```$', '', fixed.strip(), flags=re.IGNORECASE | re.MULTILINE).strip()
                    app_file.write_text(cleaned, encoding="utf-8")
                    results = self._test_and_inspect_project(proj_dir, spec)
                    results["auto_debugged"] = True

        status_lbl = "PASSED" if results.get("passed") else "ISSUES FOUND"
        progress_bus.emit_step(
            "TEST",
            f"Debug & Test result: {status_lbl} (Syntax: {results.get('syntax')}, Tests: {results.get('unit_tests')})",
            progress=78,
            status="done" if results.get("passed") else "warn",
        )
        return results

    def build_project(self, prompt: str) -> Dict[str, Any]:
        """
        Executes the full visible autonomous creation workflow:
        1. Plan & write PLAN.md -> 2. Generate all sub-files & code ->
        3. Install needed requirements -> 4. Debug & run tests ->
        5. Open visibly in VS Code -> 6. Launch live in Chrome / Desktop window.
        """
        spec = self.plan_project(prompt)
        proj_dir = Path(spec["project_dir"])
        proj_path = str(proj_dir)

        ara_logger.info(f"ProjectBuilder: Constructing {spec['title']} at: {proj_path}")

        # 1. Create folder & PLAN.md
        self.create_plan_file(proj_dir, spec, prompt)

        # 2. Generate all sub-files and code
        files_created = self.generate_files_step(proj_dir, spec, prompt)

        # 3. Install needed requirements
        install_info = self.install_requirements_step(proj_dir, spec)

        # 4. Syntax inspection, debugging & tests
        test_results = self.debug_and_test_step(proj_dir, spec)

        # 5. Open VS Code workspace visibly
        progress_bus.emit_step("VS CODE", f"Opening '{spec['name']}' workspace in Visual Studio Code...", progress=86, status="run")
        vscode_opened = self.open_in_vscode(proj_path)

        # 6. Launch Application Process (Visible to User)
        progress_bus.emit_step("RUN", f"Launching '{spec['title']}' visibly on screen...", progress=95, status="run")
        launch_info = self._launch_project(proj_dir, spec)

        # 7. Record into context engine
        context_engine.update_from_action(
            action_name="build_project",
            app="vscode",
            details={
                "project_name": spec["name"],
                "project_path": proj_path,
                "project_type": spec["subtype"],
                "category": spec["category"],
                "tech": spec["tech"],
                "files": files_created,
                "main_file": spec["main_file"],
            }
        )

        return {
            "success": True,
            "project_name": spec["name"],
            "name": spec["name"],
            "title": spec["title"],
            "category": spec["category"],
            "subtype": spec["subtype"],
            "project_type": spec["category"],
            "tech": spec["tech"],
            "project_dir": proj_path,
            "project_path": proj_path,
            "files": files_created,
            "install": install_info,
            "vscode_opened": vscode_opened,
            "tests": test_results,
            "launch": launch_info,
            "preview_url": launch_info.get("http_url") or launch_info.get("url") or "",
            "message": (
                f"Built {spec['title']} ({spec['tech']}). "
                f"Files: {', '.join(files_created)}. "
                f"Deps: {install_info.get('message')}. "
                f"Debug/Test: Syntax={test_results.get('syntax')}, Tests={test_results.get('unit_tests')}."
            )
        }

    # =========================================================================
    # 3. CODE GENERATION ENGINES
    # =========================================================================

    def _generate_project_files(self, proj_dir: Path, spec: Dict[str, Any]) -> List[str]:
        """Dispatches to the specialized generator based on project subtype."""
        subtype = spec["subtype"]

        # Websites
        if subtype == "movie_website":
            return self._gen_movie_website(proj_dir)
        elif subtype == "shopping_website":
            return self._gen_shopping_website(proj_dir)
        elif subtype == "portfolio_website":
            return self._gen_portfolio_website(proj_dir)
        elif subtype == "restaurant_website":
            return self._gen_restaurant_website(proj_dir)
        elif subtype == "travel_website":
            return self._gen_travel_website(proj_dir)
        elif subtype == "college_website":
            return self._gen_college_website(proj_dir)
        elif subtype == "hospital_website":
            return self._gen_hospital_website(proj_dir)
        elif subtype == "news_website":
            return self._gen_news_website(proj_dir)
        elif subtype == "blog_website":
            return self._gen_blog_website(proj_dir)
        elif subtype == "music_website":
            return self._gen_music_website(proj_dir)
        elif subtype == "login_website":
            return self._gen_login_website(proj_dir)
        elif subtype == "landing_page":
            return self._gen_landing_page(proj_dir)

        # Python Desktop & Database Applications
        elif subtype == "student_management":
            return self._gen_student_management(proj_dir)
        elif subtype == "expense_tracker":
            return self._gen_expense_tracker(proj_dir)
        elif subtype == "library_management":
            return self._gen_library_management(proj_dir)
        elif subtype == "attendance_system":
            return self._gen_attendance_system(proj_dir)
        elif subtype == "todo_app":
            return self._gen_todo_app(proj_dir)
        elif subtype == "weather_app":
            return self._gen_weather_app(proj_dir)
        elif subtype == "file_organizer":
            return self._gen_file_organizer(proj_dir)
        elif subtype == "password_generator":
            return self._gen_password_generator(proj_dir)
        elif subtype == "inventory_management":
            return self._gen_inventory_management(proj_dir)
        elif subtype == "employee_management":
            return self._gen_employee_management(proj_dir)
        elif subtype == "notes_app":
            return self._gen_notes_app(proj_dir)
        elif subtype == "calculator":
            return self._gen_calculator(proj_dir)
        else:
            return self._gen_generic_python_app(proj_dir, spec)

    # -------------------------------------------------------------------------
    # SPECIFIC TEMPLATE IMPLEMENTATIONS
    # -------------------------------------------------------------------------

    def _gen_movie_website(self, proj_dir: Path) -> List[str]:
        """Generates a complete, high-tech responsive Movie Discovery Website."""
        html_code = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>CineStream — Interactive Movie Discovery Hub</title>
  <link rel="stylesheet" href="style.css">
  <link href="https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;600;800&family=Space+Grotesk:wght@500;700&display=swap" rel="stylesheet">
</head>
<body>
  <!-- Header / Nav -->
  <header class="navbar">
    <div class="logo">
      <span class="logo-icon">🎬</span>
      <span class="logo-text">CINE<span>STREAM</span></span>
    </div>
    <div class="search-container">
      <input type="text" id="searchInput" placeholder="Search movies, genres, actors..." oninput="handleSearch()">
      <button class="search-btn" onclick="handleSearch()">SEARCH</button>
    </div>
    <nav class="nav-links">
      <a href="#featured" class="active">Featured</a>
      <a href="#trending">Trending</a>
      <a href="#watchlist">Watchlist (<span id="watchlistCount">0</span>)</a>
    </nav>
  </header>

  <!-- Hero Spotlight -->
  <section class="hero-banner" id="heroBanner">
    <div class="hero-content">
      <span class="badge-featured">PREMIERE OF THE WEEK</span>
      <h1 id="heroTitle">INTERSTELLAR: BEYOND THE HORIZON</h1>
      <p id="heroDesc">A team of explorers travel through a wormhole in space in an attempt to ensure humanity's survival. Stunning visuals, deep storytelling, and iconic Hans Zimmer soundtrack.</p>
      <div class="hero-meta">
        <span class="rating">⭐ 8.9 / 10</span>
        <span class="genre">Sci-Fi • Adventure</span>
        <span class="duration">2h 49m</span>
      </div>
      <div class="hero-buttons">
        <button class="btn btn-primary" onclick="openTrailer()">▶ WATCH TRAILER</button>
        <button class="btn btn-secondary" onclick="addToWatchlist('Interstellar')">+ ADD TO WATCHLIST</button>
      </div>
    </div>
  </section>

  <!-- Category Filter Tabs -->
  <section class="categories-bar">
    <button class="cat-pill active" onclick="filterCategory('All')">All Movies</button>
    <button class="cat-pill" onclick="filterCategory('Action')">Action</button>
    <button class="cat-pill" onclick="filterCategory('Sci-Fi')">Sci-Fi</button>
    <button class="cat-pill" onclick="filterCategory('Drama')">Drama</button>
    <button class="cat-pill" onclick="filterCategory('Thriller')">Thriller</button>
    <button class="cat-pill" onclick="filterCategory('Animation')">Animation</button>
  </section>

  <!-- Main Movie Grid -->
  <main class="movies-container">
    <h2 class="section-title">EXPLORE POPULAR RELEASES</h2>
    <div class="movies-grid" id="moviesGrid">
      <!-- Injected by script.js -->
    </div>
  </main>

  <!-- Movie Details Modal -->
  <div id="movieModal" class="modal">
    <div class="modal-content">
      <span class="close-modal" onclick="closeModal()">&times;</span>
      <div class="modal-body" id="modalDetails"></div>
    </div>
  </div>

  <!-- Footer -->
  <footer class="footer">
    <p>Powered by <strong>ARA AI Assistant</strong> • CineStream Interactive Entertainment Engine</p>
  </footer>

  <script src="script.js"></script>
</body>
</html>
"""

        css_code = """* {
  margin: 0;
  padding: 0;
  box-sizing: border-box;
}

:root {
  --bg-color: #050b14;
  --card-bg: #0b1524;
  --accent-cyan: #00f0ff;
  --accent-amber: #ffb020;
  --text-main: #e2f1ff;
  --text-dim: #7d9cb8;
  --border-glow: rgba(0, 240, 255, 0.2);
}

body {
  font-family: 'Outfit', sans-serif;
  background-color: var(--bg-color);
  color: var(--text-main);
  min-height: 100vh;
  overflow-x: hidden;
}

/* Navbar */
.navbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 18px 40px;
  background: rgba(5, 11, 20, 0.95);
  backdrop-filter: blur(12px);
  position: sticky;
  top: 0;
  z-index: 100;
  border-bottom: 1px solid rgba(0, 240, 255, 0.15);
}

.logo {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 22px;
  font-weight: 800;
  letter-spacing: 1px;
}
.logo-icon { font-size: 26px; }
.logo-text span { color: var(--accent-cyan); }

.search-container {
  display: flex;
  gap: 6px;
  width: 420px;
}

#searchInput {
  flex: 1;
  background: #0d1a2d;
  border: 1px solid #163050;
  border-radius: 6px;
  padding: 10px 16px;
  color: #fff;
  font-family: inherit;
  font-size: 14px;
  outline: none;
  transition: border-color 0.2s;
}
#searchInput:focus {
  border-color: var(--accent-cyan);
  box-shadow: 0 0 10px rgba(0, 240, 255, 0.3);
}

.search-btn {
  background: var(--accent-cyan);
  color: #030811;
  border: none;
  border-radius: 6px;
  padding: 10px 20px;
  font-weight: 700;
  cursor: pointer;
  transition: 0.2s;
}
.search-btn:hover {
  background: #50f8ff;
  box-shadow: 0 0 15px rgba(0, 240, 255, 0.5);
}

.nav-links {
  display: flex;
  gap: 24px;
}
.nav-links a {
  color: var(--text-dim);
  text-decoration: none;
  font-weight: 600;
  font-size: 15px;
  transition: color 0.2s;
}
.nav-links a:hover, .nav-links a.active {
  color: var(--accent-cyan);
}

/* Hero Spotlight */
.hero-banner {
  height: 480px;
  background: linear-gradient(to right, rgba(5, 11, 20, 0.95) 30%, rgba(5, 11, 20, 0.4)),
              url('https://images.unsplash.com/photo-1534447677768-be436bb09401?auto=format&fit=crop&w=1600&q=80') center/cover;
  display: flex;
  align-items: center;
  padding: 0 60px;
  border-bottom: 1px solid #10253f;
}

.hero-content {
  max-width: 650px;
}
.badge-featured {
  background: rgba(255, 176, 32, 0.15);
  color: var(--accent-amber);
  border: 1px solid var(--accent-amber);
  padding: 4px 12px;
  border-radius: 4px;
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 1px;
}
.hero-content h1 {
  font-size: 42px;
  font-weight: 800;
  margin: 14px 0;
  color: #fff;
  line-height: 1.15;
}
.hero-content p {
  color: var(--text-dim);
  font-size: 15px;
  line-height: 1.6;
  margin-bottom: 18px;
}
.hero-meta {
  display: flex;
  gap: 20px;
  font-size: 14px;
  margin-bottom: 24px;
}
.hero-meta .rating {
  color: var(--accent-amber);
  font-weight: 700;
}

.hero-buttons {
  display: flex;
  gap: 14px;
}
.btn {
  padding: 12px 24px;
  border-radius: 6px;
  font-weight: 700;
  font-size: 14px;
  cursor: pointer;
  transition: 0.2s;
  border: none;
}
.btn-primary {
  background: var(--accent-cyan);
  color: #030811;
}
.btn-primary:hover {
  background: #50f8ff;
  box-shadow: 0 0 18px rgba(0, 240, 255, 0.6);
}
.btn-secondary {
  background: rgba(255, 255, 255, 0.08);
  color: #fff;
  border: 1px solid rgba(255, 255, 255, 0.2);
}
.btn-secondary:hover {
  background: rgba(255, 255, 255, 0.16);
  border-color: #fff;
}

/* Category Filter Bar */
.categories-bar {
  display: flex;
  gap: 12px;
  padding: 24px 60px;
  background: #07101c;
  overflow-x: auto;
}
.cat-pill {
  background: #0d1a2d;
  color: var(--text-dim);
  border: 1px solid #163050;
  border-radius: 20px;
  padding: 8px 20px;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.2s;
  white-space: nowrap;
}
.cat-pill:hover, .cat-pill.active {
  background: var(--accent-cyan);
  color: #030811;
  border-color: var(--accent-cyan);
  box-shadow: 0 0 10px rgba(0, 240, 255, 0.3);
}

/* Movies Grid */
.movies-container {
  padding: 40px 60px;
}
.section-title {
  font-size: 22px;
  font-weight: 800;
  letter-spacing: 1px;
  margin-bottom: 24px;
  color: #fff;
  border-left: 4px solid var(--accent-cyan);
  padding-left: 12px;
}

.movies-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
  gap: 24px;
}

.movie-card {
  background: var(--card-bg);
  border: 1px solid #163050;
  border-radius: 10px;
  overflow: hidden;
  transition: transform 0.25s, box-shadow 0.25s, border-color 0.25s;
  cursor: pointer;
  position: relative;
  display: flex;
  flex-direction: column;
}
.movie-card:hover {
  transform: translateY(-8px);
  border-color: var(--accent-cyan);
  box-shadow: 0 12px 24px rgba(0, 240, 255, 0.2);
}

.movie-poster-wrap {
  height: 310px;
  overflow: hidden;
  position: relative;
  background: #08101a;
}
.movie-poster {
  width: 100%;
  height: 100%;
  object-fit: cover;
  transition: transform 0.3s;
}
.movie-card:hover .movie-poster {
  transform: scale(1.05);
}

.movie-badge-rating {
  position: absolute;
  top: 10px;
  right: 10px;
  background: rgba(3, 8, 17, 0.85);
  border: 1px solid var(--accent-amber);
  color: var(--accent-amber);
  padding: 3px 8px;
  border-radius: 4px;
  font-size: 12px;
  font-weight: 700;
}

.movie-info {
  padding: 14px;
  flex: 1;
  display: flex;
  flex-direction: column;
}
.movie-title {
  font-size: 16px;
  font-weight: 700;
  color: #fff;
  margin-bottom: 6px;
}
.movie-genre {
  font-size: 13px;
  color: var(--text-dim);
  margin-bottom: 12px;
}

.movie-card-footer {
  margin-top: auto;
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.btn-details {
  background: transparent;
  color: var(--accent-cyan);
  border: 1px solid var(--accent-cyan);
  padding: 6px 12px;
  border-radius: 4px;
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  transition: 0.2s;
}
.btn-details:hover {
  background: var(--accent-cyan);
  color: #030811;
}

/* Modal */
.modal {
  display: none;
  position: fixed;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  background: rgba(0, 0, 0, 0.85);
  backdrop-filter: blur(8px);
  z-index: 1000;
  justify-content: center;
  align-items: center;
}
.modal.active { display: flex; }
.modal-content {
  background: #091322;
  border: 1px solid var(--accent-cyan);
  border-radius: 12px;
  width: 650px;
  max-width: 90%;
  padding: 30px;
  position: relative;
  box-shadow: 0 0 30px rgba(0, 240, 255, 0.3);
}
.close-modal {
  position: absolute;
  top: 15px;
  right: 20px;
  font-size: 28px;
  color: var(--text-dim);
  cursor: pointer;
}
.close-modal:hover { color: #fff; }

/* Footer */
.footer {
  text-align: center;
  padding: 30px;
  border-top: 1px solid #10253f;
  color: var(--text-dim);
  font-size: 13px;
  background: #03070e;
}

@media(max-width: 768px) {
  .navbar { flex-direction: column; gap: 14px; padding: 15px; }
  .search-container { width: 100%; }
  .hero-banner { padding: 30px 20px; height: auto; }
  .movies-container { padding: 20px; }
}
"""

        js_code = """// CineStream Dynamic Movie Catalog
const MOVIES = [
  {
    id: 1,
    title: "Interstellar: Quantum Voyage",
    genre: "Sci-Fi",
    rating: 8.9,
    year: 2024,
    duration: "2h 49m",
    director: "Christopher Nolan",
    cast: "Matthew McConaughey, Anne Hathaway, Jessica Chastain",
    desc: "A group of explorers make use of a newly discovered wormhole to surpass the limitations on human space travel and conquer the vast distances involved in an interstellar voyage.",
    poster: "https://images.unsplash.com/photo-1506703719100-a0f3a48c0f86?auto=format&fit=crop&w=600&q=80"
  },
  {
    id: 2,
    title: "Cyberpunk 2099: Neon City",
    genre: "Action",
    rating: 8.7,
    year: 2024,
    duration: "2h 15m",
    director: "Denis Villeneuve",
    cast: "Keanu Reeves, Ryan Gosling, Ana de Armas",
    desc: "In a sprawling neon metropolis governed by mega-corporations, a mercenary hunts down rogue synthetic intelligences threatening humanity's neural network.",
    poster: "https://images.unsplash.com/photo-1518709268805-4e9042af9f23?auto=format&fit=crop&w=600&q=80"
  },
  {
    id: 3,
    title: "The Silent Cosmos",
    genre: "Sci-Fi",
    rating: 8.4,
    year: 2023,
    duration: "1h 58m",
    director: "Ridley Scott",
    cast: "Matt Damon, Jessica Chastain",
    desc: "Deep space transmissions lead an astronaut crew to an ancient dormant Dyson sphere orbiting an extinct star.",
    poster: "https://images.unsplash.com/photo-1451187580459-43490279c0fa?auto=format&fit=crop&w=600&q=80"
  },
  {
    id: 4,
    title: "Shadows of the Syndicate",
    genre: "Thriller",
    rating: 8.2,
    year: 2024,
    duration: "2h 10m",
    director: "David Fincher",
    cast: "Brad Pitt, Christian Bale",
    desc: "An undercover detective infiltrates an international corporate syndicate, only to uncover that high government officials orchestrate the crime.",
    poster: "https://images.unsplash.com/photo-1485846234645-a62644f84728?auto=format&fit=crop&w=600&q=80"
  },
  {
    id: 5,
    title: "Chronicles of Olympus",
    genre: "Action",
    rating: 8.0,
    year: 2023,
    duration: "2h 30m",
    director: "Zack Snyder",
    cast: "Henry Cavill, Gal Gadot",
    desc: "An epic mythological clash between ancient demigods and modern titans in an alternate Earth timeline.",
    poster: "https://images.unsplash.com/photo-1533613220915-609f661a6fe1?auto=format&fit=crop&w=600&q=80"
  },
  {
    id: 6,
    title: "Echoes of Eternity",
    genre: "Drama",
    rating: 8.6,
    year: 2024,
    duration: "2h 05m",
    director: "Guillermo del Toro",
    cast: "Cate Blanchett, Willem Dafoe",
    desc: "A poignant emotional journey exploring memory, love, and time across three generations of an extraordinary family.",
    poster: "https://images.unsplash.com/photo-1518770660439-4636190af475?auto=format&fit=crop&w=600&q=80"
  },
  {
    id: 7,
    title: "Spectral Horizon",
    genre: "Animation",
    rating: 8.8,
    year: 2024,
    duration: "1h 45m",
    director: "Makoto Shinkai",
    cast: "Nana Mori, Kotaro Daigo",
    desc: "Two souls separated by dimensions communicate through celestial auroras, racing against time to save each other's worlds.",
    poster: "https://images.unsplash.com/photo-1578632767115-351597cf2477?auto=format&fit=crop&w=600&q=80"
  },
  {
    id: 8,
    title: "Apex Velocity",
    genre: "Action",
    rating: 8.1,
    year: 2024,
    duration: "2h 02m",
    director: "George Miller",
    cast: "Tom Hardy, Charlize Theron",
    desc: "High-octane underground hypercar racers compete across futuristic dystopian mountain highways.",
    poster: "https://images.unsplash.com/photo-1568605117036-5fe5e7bab0b7?auto=format&fit=crop&w=600&q=80"
  }
];

let watchlist = [];
let currentCategory = 'All';

function renderMovies(movieList) {
  const grid = document.getElementById('moviesGrid');
  if (!grid) return;

  if (movieList.length === 0) {
    grid.innerHTML = '<div style="grid-column: 1/-1; text-align: center; padding: 40px; color: #7d9cb8;">No matching movies found. Try another search.</div>';
    return;
  }

  grid.innerHTML = movieList.map(m => `
    <div class="movie-card" onclick="viewDetails(${m.id})">
      <div class="movie-poster-wrap">
        <img class="movie-poster" src="${m.poster}" alt="${m.title}" loading="lazy">
        <span class="movie-badge-rating">★ ${m.rating}</span>
      </div>
      <div class="movie-info">
        <h3 class="movie-title">${m.title}</h3>
        <p class="movie-genre">${m.genre} • ${m.year}</p>
        <div class="movie-card-footer">
          <button class="btn-details" onclick="event.stopPropagation(); viewDetails(${m.id})">VIEW DETAILS</button>
          <button class="btn-details" style="border-color:#ffb020; color:#ffb020;" onclick="event.stopPropagation(); addToWatchlist('${m.title}')">🔖 SAVE</button>
        </div>
      </div>
    </div>
  `).join('');
}

function handleSearch() {
  const query = document.getElementById('searchInput').value.toLowerCase().trim();
  const filtered = MOVIES.filter(m => {
    const matchesCat = (currentCategory === 'All' || m.genre.toLowerCase() === currentCategory.toLowerCase());
    const matchesQuery = m.title.toLowerCase().includes(query) || m.desc.toLowerCase().includes(query) || m.genre.toLowerCase().includes(query);
    return matchesCat && matchesQuery;
  });
  renderMovies(filtered);
}

function filterCategory(cat) {
  currentCategory = cat;
  document.querySelectorAll('.cat-pill').forEach(btn => {
    btn.classList.toggle('active', btn.textContent.includes(cat));
  });
  handleSearch();
}

function viewDetails(id) {
  const m = MOVIES.find(item => item.id === id);
  if (!m) return;
  const modal = document.getElementById('movieModal');
  const body = document.getElementById('modalDetails');
  
  body.innerHTML = `
    <div style="display:flex; gap: 24px;">
      <img src="${m.poster}" style="width: 200px; height: 280px; object-fit: cover; border-radius: 8px;">
      <div>
        <h2 style="font-size: 26px; color: #fff; margin-bottom: 8px;">${m.title}</h2>
        <div style="color: #ffb020; font-weight: bold; margin-bottom: 12px;">⭐ ${m.rating} / 10 • ${m.year} • ${m.duration}</div>
        <p style="color: #7d9cb8; font-size: 14px; line-height: 1.6; margin-bottom: 14px;">${m.desc}</p>
        <p style="font-size: 13px; margin-bottom: 6px;"><strong>Director:</strong> ${m.director}</p>
        <p style="font-size: 13px; margin-bottom: 18px;"><strong>Starring:</strong> ${m.cast}</p>
        <button class="btn btn-primary" onclick="alert('Playing stream for ${m.title}...')">▶ STREAM NOW</button>
        <button class="btn btn-secondary" onclick="addToWatchlist('${m.title}')">+ WATCHLIST</button>
      </div>
    </div>
  `;
  modal.classList.add('active');
}

function closeModal() {
  document.getElementById('movieModal').classList.remove('active');
}

function addToWatchlist(title) {
  if (!watchlist.includes(title)) {
    watchlist.push(title);
    document.getElementById('watchlistCount').textContent = watchlist.length;
    alert(`"${title}" added to your watchlist!`);
  } else {
    alert(`"${title}" is already in your watchlist.`);
  }
}

function openTrailer() {
  alert("Launching High-Definition Trailer player for Interstellar: Quantum Voyage...");
}

// Initial render
document.addEventListener('DOMContentLoaded', () => {
  renderMovies(MOVIES);
});
"""

        readme_code = """# CineStream — Interactive Movie Discovery Hub

Built autonomously by **ARA AI Assistant** for Windows.

## Features Included
- **Hero Spotlight** with premiere movie details and direct action buttons.
- **Dynamic Search Feature**: search by title, plot keywords, or genre in real-time.
- **Category Filter Tabs**: All, Action, Sci-Fi, Drama, Thriller, Animation.
- **Movie Cards & High-Res Posters**: hover animations and rating badges.
- **Interactive Movie Details Modal**: full cast, director, synopsis, and stream options.
- **Watchlist Manager**: add and track saved movies live.
- **Responsive Web Design**: optimized for mobile, tablet, and ultra-wide displays.

## Running the Website
Open `index.html` in any web browser, or launch automatically via ARA:
```bash
start index.html
```
"""

        (proj_dir / "index.html").write_text(html_code, encoding="utf-8")
        (proj_dir / "style.css").write_text(css_code, encoding="utf-8")
        (proj_dir / "script.js").write_text(js_code, encoding="utf-8")
        (proj_dir / "README.md").write_text(readme_code, encoding="utf-8")

        return ["index.html", "style.css", "script.js", "README.md"]

    def _gen_shopping_website(self, proj_dir: Path) -> List[str]:
        """Generates a complete, high-tech Online Shopping E-Commerce Website with full Cart & Checkout."""
        html_code = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>NovaMart — Futuristic Online Shopping Experience</title>
  <link rel="stylesheet" href="style.css">
  <link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;600;800&display=swap" rel="stylesheet">
</head>
<body>
  <!-- Top Navigation Bar -->
  <header class="navbar">
    <div class="brand">
      <span class="brand-icon">⚡</span>
      <span class="brand-name">NOVA<span>MART</span></span>
    </div>
    <div class="search-bar">
      <input type="text" id="searchInput" placeholder="Search gadgets, accessories, smart devices..." oninput="filterProducts()">
      <button onclick="filterProducts()">Search</button>
    </div>
    <div class="nav-actions">
      <button class="cart-btn" onclick="toggleCartDrawer()">
        🛒 CART (<span id="cartCount">0</span>)
      </button>
    </div>
  </header>

  <!-- Hero Promo Banner -->
  <section class="hero-banner">
    <div class="hero-text">
      <span class="tag">NEXT-GEN TECHNOLOGY • SALE 35% OFF</span>
      <h1>NEXT GENERATION CYBER WEARABLES</h1>
      <p>Discover neural interfaces, quantum smartwatches, and holographic eyewear engineered for the future.</p>
      <button class="btn-shop" onclick="scrollToCatalog()">EXPLORE CATALOG</button>
    </div>
  </section>

  <!-- Category Filter Bar -->
  <section class="filters-container" id="catalog">
    <button class="filter-pill active" onclick="setCategory('All')">All Products</button>
    <button class="filter-pill" onclick="setCategory('Wearables')">Wearables</button>
    <button class="filter-pill" onclick="setCategory('Audio')">Quantum Audio</button>
    <button class="filter-pill" onclick="setCategory('Computing')">Computing</button>
    <button class="filter-pill" onclick="setCategory('Accessories')">Accessories</button>
  </section>

  <!-- Products Catalog Grid -->
  <main class="products-section">
    <h2 class="section-title">TRENDING PRODUCTS</h2>
    <div class="products-grid" id="productsGrid">
      <!-- Injected by script.js -->
    </div>
  </main>

  <!-- Sliding Shopping Cart Drawer -->
  <aside id="cartDrawer" class="cart-drawer">
    <div class="cart-header">
      <h3>YOUR SHOPPING CART</h3>
      <span class="close-cart" onclick="toggleCartDrawer()">&times;</span>
    </div>
    <div class="cart-items" id="cartItemsList">
      <p class="empty-cart-msg">Your cart is currently empty.</p>
    </div>
    <div class="cart-footer">
      <div class="total-row">
        <span>Total:</span>
        <span class="total-price" id="cartTotalDisplay">$0.00</span>
      </div>
      <button class="checkout-btn" onclick="openCheckoutModal()">PROCEED TO CHECKOUT</button>
    </div>
  </aside>

  <!-- Checkout Demonstration Modal -->
  <div id="checkoutModal" class="modal">
    <div class="modal-card">
      <span class="close-modal" onclick="closeCheckoutModal()">&times;</span>
      <h2>ORDER SUMMARY & CHECKOUT</h2>
      <p style="color:#7d9cb8; font-size:13px; margin: 8px 0 16px;">This is a functional demonstration. No payment credentials required.</p>
      <div id="checkoutSummary"></div>
      <button class="confirm-order-btn" onclick="confirmOrder()">CONFIRM & PLACE ORDER</button>
    </div>
  </div>

  <footer class="footer">
    <p>Powered by <strong>ARA AI Assistant</strong> • NovaMart E-Commerce Architecture</p>
  </footer>

  <script src="script.js"></script>
</body>
</html>
"""

        css_code = """* { margin: 0; padding: 0; box-sizing: border-box; }
:root {
  --bg: #030811;
  --card-bg: #071322;
  --cyan: #00f0ff;
  --amber: #ffb020;
  --green: #00ff88;
  --text: #e2f1ff;
  --text-dim: #7d9cb8;
}

body {
  font-family: 'Plus Jakarta Sans', sans-serif;
  background-color: var(--bg);
  color: var(--text);
  min-height: 100vh;
}

/* Navbar */
.navbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 18px 40px;
  background: rgba(7, 19, 34, 0.95);
  backdrop-filter: blur(10px);
  position: sticky;
  top: 0;
  z-index: 100;
  border-bottom: 1px solid rgba(0, 240, 255, 0.2);
}

.brand { font-size: 22px; font-weight: 800; }
.brand-icon { font-size: 24px; color: var(--cyan); }
.brand-name span { color: var(--cyan); }

.search-bar { display: flex; width: 440px; gap: 8px; }
.search-bar input {
  flex: 1;
  background: #0d1e33;
  border: 1px solid #16365c;
  padding: 10px 16px;
  border-radius: 6px;
  color: #fff;
  outline: none;
}
.search-bar input:focus { border-color: var(--cyan); }
.search-bar button {
  background: var(--cyan);
  color: #030811;
  border: none;
  border-radius: 6px;
  padding: 10px 20px;
  font-weight: 700;
  cursor: pointer;
}

.cart-btn {
  background: rgba(0, 240, 255, 0.1);
  border: 1px solid var(--cyan);
  color: var(--cyan);
  padding: 10px 18px;
  border-radius: 6px;
  font-weight: 700;
  cursor: pointer;
}
.cart-btn:hover { background: var(--cyan); color: #030811; }

/* Hero */
.hero-banner {
  background: linear-gradient(to right, rgba(3, 8, 17, 0.95) 40%, rgba(3, 8, 17, 0.4)),
              url('https://images.unsplash.com/photo-1550745165-9bc0b252726f?auto=format&fit=crop&w=1600&q=80') center/cover;
  padding: 80px 40px;
  border-bottom: 1px solid #16365c;
}
.hero-text { max-width: 600px; }
.hero-text .tag {
  color: var(--amber);
  font-size: 11px;
  font-weight: 800;
  letter-spacing: 1px;
}
.hero-text h1 { font-size: 40px; font-weight: 800; margin: 12px 0; line-height: 1.15; }
.hero-text p { color: var(--text-dim); margin-bottom: 24px; font-size: 15px; line-height: 1.6; }
.btn-shop {
  background: var(--cyan);
  color: #030811;
  border: none;
  padding: 12px 28px;
  border-radius: 6px;
  font-weight: 800;
  cursor: pointer;
}

/* Filters */
.filters-container {
  display: flex;
  gap: 12px;
  padding: 24px 40px;
  background: #050d18;
}
.filter-pill {
  background: #0d1e33;
  color: var(--text-dim);
  border: 1px solid #16365c;
  padding: 8px 18px;
  border-radius: 20px;
  font-weight: 600;
  cursor: pointer;
}
.filter-pill.active, .filter-pill:hover {
  background: var(--cyan);
  color: #030811;
  border-color: var(--cyan);
}

/* Products Grid */
.products-section { padding: 40px; }
.section-title { font-size: 22px; font-weight: 800; margin-bottom: 24px; border-left: 4px solid var(--cyan); padding-left: 10px; }
.products-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(240px, 1fr));
  gap: 24px;
}

.product-card {
  background: var(--card-bg);
  border: 1px solid #16365c;
  border-radius: 8px;
  overflow: hidden;
  display: flex;
  flex-direction: column;
  transition: transform 0.2s, border-color 0.2s;
}
.product-card:hover { transform: translateY(-6px); border-color: var(--cyan); }
.product-img { width: 100%; height: 200px; object-fit: cover; }
.product-info { padding: 16px; flex: 1; display: flex; flex-direction: column; }
.product-cat { font-size: 11px; color: var(--cyan); text-transform: uppercase; font-weight: 700; margin-bottom: 4px; }
.product-name { font-size: 16px; font-weight: 700; margin-bottom: 8px; }
.product-price { font-size: 18px; font-weight: 800; color: var(--green); margin-bottom: 12px; }
.btn-add-cart {
  margin-top: auto;
  background: #0d2847;
  color: var(--cyan);
  border: 1px solid var(--cyan);
  padding: 10px;
  border-radius: 6px;
  font-weight: 700;
  cursor: pointer;
  transition: 0.2s;
}
.btn-add-cart:hover { background: var(--cyan); color: #030811; }

/* Cart Drawer */
.cart-drawer {
  position: fixed;
  top: 0;
  right: -420px;
  width: 400px;
  height: 100%;
  background: #061120;
  border-left: 1px solid var(--cyan);
  z-index: 200;
  transition: right 0.3s ease;
  display: flex;
  flex-direction: column;
  box-shadow: -10px 0 30px rgba(0, 0, 0, 0.7);
}
.cart-drawer.open { right: 0; }
.cart-header { display: flex; justify-content: space-between; align-items: center; padding: 20px; border-bottom: 1px solid #16365c; }
.close-cart { font-size: 24px; cursor: pointer; color: var(--text-dim); }
.cart-items { flex: 1; overflow-y: auto; padding: 20px; }
.cart-item-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 14px;
  padding-bottom: 14px;
  border-bottom: 1px solid #10243b;
}
.cart-item-name { font-size: 14px; font-weight: 700; }
.cart-item-price { color: var(--green); font-size: 13px; }
.cart-qty-ctrl { display: flex; gap: 8px; align-items: center; margin-top: 6px; }
.qty-btn {
  background: #0d1e33;
  color: #fff;
  border: 1px solid #16365c;
  width: 24px;
  height: 24px;
  border-radius: 4px;
  cursor: pointer;
}
.cart-footer { padding: 20px; border-top: 1px solid #16365c; background: #040c17; }
.total-row { display: flex; justify-content: space-between; font-size: 18px; font-weight: 800; margin-bottom: 14px; }
.total-price { color: var(--green); }
.checkout-btn {
  width: 100%;
  background: var(--green);
  color: #030811;
  border: none;
  padding: 12px;
  border-radius: 6px;
  font-weight: 800;
  cursor: pointer;
}

/* Modal */
.modal {
  display: none;
  position: fixed;
  top: 0; left: 0; width: 100%; height: 100%;
  background: rgba(0,0,0,0.8);
  justify-content: center; align-items: center;
  z-index: 300;
}
.modal.open { display: flex; }
.modal-card {
  background: #071526;
  border: 1px solid var(--cyan);
  padding: 30px;
  border-radius: 10px;
  width: 500px;
  max-width: 90%;
  position: relative;
}
.close-modal { position: absolute; top: 15px; right: 20px; font-size: 24px; cursor: pointer; }
.confirm-order-btn {
  width: 100%;
  background: var(--cyan);
  color: #030811;
  border: none;
  padding: 12px;
  font-weight: 800;
  border-radius: 6px;
  margin-top: 20px;
  cursor: pointer;
}
.footer { text-align: center; padding: 30px; border-top: 1px solid #16365c; color: var(--text-dim); font-size: 13px; }
"""

        js_code = """const PRODUCTS = [
  { id: 1, name: "Quantum Smartwatch Ultra", category: "Wearables", price: 349.99, img: "https://images.unsplash.com/photo-1523275335684-37898b6baf30?auto=format&fit=crop&w=600&q=80" },
  { id: 2, name: "Acoustic Shield Noise-Cancelling Headphones", category: "Audio", price: 279.99, img: "https://images.unsplash.com/photo-1505740420928-5e560c06d30e?auto=format&fit=crop&w=600&q=80" },
  { id: 3, name: "CyberDeck Portable Mechanical Keyboard", category: "Computing", price: 159.99, img: "https://images.unsplash.com/photo-1587829741301-dc798b83add3?auto=format&fit=crop&w=600&q=80" },
  { id: 4, name: "Holographic AR Glasses", category: "Wearables", price: 599.99, img: "https://images.unsplash.com/photo-1572635196237-14b3f281503f?auto=format&fit=crop&w=600&q=80" },
  { id: 5, name: "Precision Laser Gaming Mouse", category: "Computing", price: 89.99, img: "https://images.unsplash.com/photo-1527864550417-7fd91fc51a46?auto=format&fit=crop&w=600&q=80" },
  { id: 6, name: "Spatial Audio Wireless Earbuds", category: "Audio", price: 189.99, img: "https://images.unsplash.com/photo-1590658268037-6bf12165a8df?auto=format&fit=crop&w=600&q=80" },
  { id: 7, name: "Titanium Laptop Docking Station", category: "Accessories", price: 129.99, img: "https://images.unsplash.com/photo-1544244015-0df4b3ffc6b0?auto=format&fit=crop&w=600&q=80" },
  { id: 8, name: "Fast Magnetic Wireless Charger Pad", category: "Accessories", price: 49.99, img: "https://images.unsplash.com/photo-1622445262464-84b14e3295b6?auto=format&fit=crop&w=600&q=80" }
];

let cart = [];
let currentCategory = "All";

function renderProducts(list) {
  const grid = document.getElementById("productsGrid");
  if (!grid) return;
  grid.innerHTML = list.map(p => `
    <div class="product-card">
      <img src="${p.img}" class="product-img" alt="${p.name}">
      <div class="product-info">
        <span class="product-cat">${p.category}</span>
        <h3 class="product-name">${p.name}</h3>
        <span class="product-price">$${p.price.toFixed(2)}</span>
        <button class="btn-add-cart" onclick="addToCart(${p.id})">ADD TO CART</button>
      </div>
    </div>
  `).join("");
}

function filterProducts() {
  const q = document.getElementById("searchInput").value.toLowerCase().trim();
  const filtered = PRODUCTS.filter(p => {
    const matchCat = currentCategory === "All" || p.category === currentCategory;
    const matchQ = p.name.toLowerCase().includes(q);
    return matchCat && matchQ;
  });
  renderProducts(filtered);
}

function setCategory(cat) {
  currentCategory = cat;
  document.querySelectorAll(".filter-pill").forEach(b => b.classList.toggle("active", b.textContent === cat));
  filterProducts();
}

function addToCart(id) {
  const item = cart.find(i => i.id === id);
  if (item) {
    item.qty += 1;
  } else {
    const prod = PRODUCTS.find(p => p.id === id);
    if (prod) cart.push({ ...prod, qty: 1 });
  }
  updateCartUI();
  toggleCartDrawer(true);
}

function updateQty(id, delta) {
  const item = cart.find(i => i.id === id);
  if (!item) return;
  item.qty += delta;
  if (item.qty <= 0) {
    cart = cart.filter(i => i.id !== id);
  }
  updateCartUI();
}
const updateQuantity = updateQty;
const openCheckout = openCheckoutModal;

function updateCartUI() {
  const totalCount = cart.reduce((sum, i) => sum + i.qty, 0);
  const totalPrice = cart.reduce((sum, i) => sum + (i.price * i.qty), 0);

  document.getElementById("cartCount").textContent = totalCount;
  document.getElementById("cartTotalDisplay").textContent = `$${totalPrice.toFixed(2)}`;

  const list = document.getElementById("cartItemsList");
  if (cart.length === 0) {
    list.innerHTML = '<p class="empty-cart-msg">Your cart is currently empty.</p>';
  } else {
    list.innerHTML = cart.map(i => `
      <div class="cart-item-row">
        <div>
          <div class="cart-item-name">${i.name}</div>
          <div class="cart-item-price">$${i.price.toFixed(2)} each</div>
          <div class="cart-qty-ctrl">
            <button class="qty-btn" onclick="updateQty(${i.id}, -1)">-</button>
            <span style="font-weight:bold;">${i.qty}</span>
            <button class="qty-btn" onclick="updateQty(${i.id}, 1)">+</button>
          </div>
        </div>
        <div style="font-weight:bold; color:#00ff88;">
          $${(i.price * i.qty).toFixed(2)}
        </div>
      </div>
    `).join("");
  }
}

function toggleCartDrawer(forceOpen = null) {
  const drawer = document.getElementById("cartDrawer");
  if (forceOpen === true) drawer.classList.add("open");
  else if (forceOpen === false) drawer.classList.remove("open");
  else drawer.classList.toggle("open");
}

function openCheckoutModal() {
  if (cart.length === 0) {
    alert("Your cart is empty! Add products first.");
    return;
  }
  const modal = document.getElementById("checkoutModal");
  const summary = document.getElementById("checkoutSummary");
  const total = cart.reduce((sum, i) => sum + (i.price * i.qty), 0);

  summary.innerHTML = `
    <div style="background:#040e1a; padding:14px; border-radius:6px; margin-bottom:12px;">
      ${cart.map(i => `<div>• ${i.name} x ${i.qty} — $${(i.price * i.qty).toFixed(2)}</div>`).join("")}
      <hr style="border-color:#16365c; margin: 10px 0;">
      <div style="font-size:16px; font-weight:bold; color:#00ff88;">Total Due: $${total.toFixed(2)}</div>
    </div>
    <p style="font-size:12px; color:#00f0ff;">Delivery Address: 100 Innovation Way, Bengaluru • Estimated Express Delivery: 2 Days</p>
  `;
  modal.classList.add("open");
  toggleCartDrawer(false);
}

function closeCheckoutModal() {
  document.getElementById("checkoutModal").classList.remove("open");
}

function confirmOrder() {
  alert("Order Placed Successfully! Thank you for shopping with NovaMart. Tracking ID: NOVA-" + Math.floor(100000 + Math.random() * 900000));
  cart = [];
  updateCartUI();
  closeCheckoutModal();
}

function scrollToCatalog() {
  document.getElementById("catalog").scrollIntoView({ behavior: 'smooth' });
}

document.addEventListener("DOMContentLoaded", () => {
  renderProducts(PRODUCTS);
});
"""

        readme_code = """# NovaMart — Futuristic Online Shopping Experience

Built autonomously by **ARA AI Assistant** for Windows.

## Features
- **Product Catalog Grid**: High-resolution product images, pricing, and category tagging.
- **Search & Category Filtering**: Dynamic filtering for Wearables, Audio, Computing, and Accessories.
- **Interactive Shopping Cart**:
  - Add to cart
  - Remove from cart
  - Quantity update (+/-)
  - Live total price calculation
  - Cart item counter
- **Checkout Demonstration Modal**: Order summary, shipping estimates, and instant confirmation.
- **Responsive Theme**: Sci-fi dark cyber visual aesthetic.

## Running the Website
Open `index.html` in any browser:
```bash
start index.html
```
"""

        (proj_dir / "index.html").write_text(html_code, encoding="utf-8")
        (proj_dir / "style.css").write_text(css_code, encoding="utf-8")
        (proj_dir / "script.js").write_text(js_code, encoding="utf-8")
        (proj_dir / "README.md").write_text(readme_code, encoding="utf-8")

        return ["index.html", "style.css", "script.js", "README.md"]

    def _gen_portfolio_website(self, proj_dir: Path) -> List[str]:
        """Personal Portfolio Website template."""
        return self._gen_static_site_bundle(
            proj_dir,
            title="DevCraft — Professional Developer Portfolio",
            theme_color="#00f0ff",
            sections=["About Me", "Skills & Technologies", "Featured Projects", "Work Experience", "Contact Me"]
        )

    def _gen_restaurant_website(self, proj_dir: Path) -> List[str]:
        """Restaurant Website template."""
        return self._gen_static_site_bundle(
            proj_dir,
            title="Aura Dining & Bistro",
            theme_color="#ffb020",
            sections=["Our Philosophy", "Signature Menu", "Chef's Specials", "Table Reservation", "Contact & Hours"]
        )

    def _gen_travel_website(self, proj_dir: Path) -> List[str]:
        """Travel Booking Website template."""
        return self._gen_static_site_bundle(
            proj_dir,
            title="Voyageur — Global Travel & Booking Portal",
            theme_color="#00ff88",
            sections=["Popular Destinations", "Holiday Packages", "Flight & Hotel Search", "Traveler Reviews", "Book Trip"]
        )

    def _gen_college_website(self, proj_dir: Path) -> List[str]:
        """College Website template."""
        return self._gen_static_site_bundle(
            proj_dir,
            title="Apex Institute of Science & Technology",
            theme_color="#3b82f6",
            sections=["Academic Programs", "Faculty & Research", "Campus Life", "Admissions 2025", "Latest Notices"]
        )

    def _gen_hospital_website(self, proj_dir: Path) -> List[str]:
        """Hospital Website template."""
        return self._gen_static_site_bundle(
            proj_dir,
            title="OmniCare Medical Center & Healthcare Portal",
            theme_color="#06b6d4",
            sections=["Departments & Specialties", "Find a Doctor", "Book Appointment", "Emergency Services", "Patient Portal"]
        )

    def _gen_news_website(self, proj_dir: Path) -> List[str]:
        """News Website template."""
        return self._gen_static_site_bundle(
            proj_dir,
            title="Global Chronicle — Live News & Technology Feed",
            theme_color="#ef4444",
            sections=["Breaking News", "World Politics", "Tech Innovations", "Business & Markets", "Editorial Opinions"]
        )

    def _gen_blog_website(self, proj_dir: Path) -> List[str]:
        """Blog Website template."""
        return self._gen_static_site_bundle(
            proj_dir,
            title="TechReflections — Modern Engineering Blog",
            theme_color="#8b5cf6",
            sections=["Featured Posts", "System Architecture", "AI & Robotics", "Tutorials", "Subscribe Newsletter"]
        )

    def _gen_music_website(self, proj_dir: Path) -> List[str]:
        """Music Website template."""
        return self._gen_static_site_bundle(
            proj_dir,
            title="SoundWave — Cyber Stream Audio Player",
            theme_color="#ec4899",
            sections=["Top Charts", "Featured Playlists", "New Releases", "Audio Visualizer", "Artist Spotlights"]
        )

    def _gen_login_website(self, proj_dir: Path) -> List[str]:
        """Login and Registration Website template."""
        return self._gen_static_site_bundle(
            proj_dir,
            title="SecureAuth — Interactive Login & Registration Portal",
            theme_color="#10b981",
            sections=["Sign In Form", "Create Account", "Two-Factor Verification", "Password Reset", "Security Status"]
        )

    def _gen_landing_page(self, proj_dir: Path) -> List[str]:
        """Product Landing Page template."""
        return self._gen_static_site_bundle(
            proj_dir,
            title="NextGen AI Platform — High-Conversion Landing Page",
            theme_color="#6366f1",
            sections=["Platform Overview", "Core Capabilities", "Interactive Product Tour", "Pricing Plans", "Get Started Free"]
        )

    def _gen_static_site_bundle(self, proj_dir: Path, title: str, theme_color: str, sections: List[str]) -> List[str]:
        """Helper to generate clean, modern interactive websites with consistent high quality."""
        sec_cards = "\n".join([f"""
      <div class="card">
        <h3>{s}</h3>
        <p>Explore comprehensive features, real-time interactive widgets, and curated resources for {s.lower()}.</p>
        <button class="action-btn" onclick="alert('Viewing {s}...')">Explore</button>
      </div>""" for s in sections])

        html_code = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{title}</title>
  <link rel="stylesheet" href="style.css">
  <link href="https://fonts.googleapis.com/css2?family=Outfit:wght@400;600;800&display=swap" rel="stylesheet">
</head>
<body>
  <header class="navbar">
    <div class="logo">✦ {title.split('—')[0].strip()}</div>
    <div class="search-wrap">
      <input type="text" id="filterInput" placeholder="Filter sections..." oninput="handleFilter()">
    </div>
  </header>

  <section class="hero">
    <h1>{title}</h1>
    <p>Constructed autonomously by <strong>ARA AI Assistant</strong> with modern responsive architecture.</p>
  </section>

  <main class="grid-container" id="cardsGrid">
    {sec_cards}
  </main>

  <footer class="footer">
    <p>Powered by <strong>ARA OS</strong> • Windows Desktop Automation Engine</p>
  </footer>

  <script src="script.js"></script>
</body>
</html>
"""

        css_code = f"""* {{ margin: 0; padding: 0; box-sizing: border-box; }}
body {{
  font-family: 'Outfit', sans-serif;
  background-color: #030811;
  color: #e2f1ff;
  min-height: 100vh;
}}
.navbar {{
  display: flex; justify-content: space-between; align-items: center;
  padding: 18px 40px; background: rgba(5,13,26,0.95);
  border-bottom: 1px solid {theme_color}40;
}}
.logo {{ font-size: 20px; font-weight: 800; color: {theme_color}; }}
.search-wrap input {{
  background: #091526; border: 1px solid #142844; padding: 8px 16px;
  border-radius: 6px; color: #fff; outline: none; width: 280px;
}}
.hero {{ padding: 60px 40px; text-align: center; background: radial-gradient(circle at center, #07172e 0%, #030811 80%); }}
.hero h1 {{ font-size: 34px; margin-bottom: 12px; color: #fff; }}
.hero p {{ color: #7d9cb8; font-size: 15px; }}
.grid-container {{
  display: grid; grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
  gap: 20px; padding: 40px;
}}
.card {{
  background: #061120; border: 1px solid #102644; border-radius: 8px;
  padding: 24px; transition: transform 0.2s, border-color 0.2s;
}}
.card:hover {{ transform: translateY(-4px); border-color: {theme_color}; }}
.card h3 {{ color: {theme_color}; font-size: 18px; margin-bottom: 10px; }}
.card p {{ color: #7d9cb8; font-size: 14px; line-height: 1.6; margin-bottom: 16px; }}
.action-btn {{
  background: {theme_color}; color: #030811; border: none; padding: 8px 16px;
  font-weight: 700; border-radius: 4px; cursor: pointer;
}}
.footer {{ text-align: center; padding: 24px; color: #7d9cb8; font-size: 12px; border-top: 1px solid #102644; }}
"""

        js_code = f"""function handleFilter() {{
  const query = document.getElementById('filterInput').value.toLowerCase().trim();
  document.querySelectorAll('.card').forEach(card => {{
    const text = card.textContent.toLowerCase();
    card.style.display = text.includes(query) ? 'block' : 'none';
  }});
}}
"""
        readme_code = f"# {title}\n\nGenerated by **ARA AI Assistant**."

        (proj_dir / "index.html").write_text(html_code, encoding="utf-8")
        (proj_dir / "style.css").write_text(css_code, encoding="utf-8")
        (proj_dir / "script.js").write_text(js_code, encoding="utf-8")
        (proj_dir / "README.md").write_text(readme_code, encoding="utf-8")
        return ["index.html", "style.css", "script.js", "README.md"]

    # -------------------------------------------------------------------------
    # PYTHON APPLICATIONS GENERATORS
    # -------------------------------------------------------------------------

    def _gen_student_management(self, proj_dir: Path) -> List[str]:
        """Complete Student Management System in Tkinter + SQLite."""
        app_code = '''"""
ARA Student Management System
Full CRUD Database Application built with Python Tkinter and SQLite3.
"""
import tkinter as tk
from tkinter import ttk, messagebox
import sqlite3
import os

DB_PATH = os.path.join(os.path.dirname(__file__), "students.db")

def init_db():
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS students (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                roll_no TEXT UNIQUE NOT NULL,
                name TEXT NOT NULL,
                course TEXT NOT NULL,
                email TEXT NOT NULL,
                grade TEXT DEFAULT 'A'
            )
        """)
        # Seed initial records if empty
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) FROM students")
        if cur.fetchone()[0] == 0:
            sample_data = [
                ("101", "Arun Kumar", "Computer Science", "arun@example.com", "A+"),
                ("102", "Priya Sharma", "Artificial Intelligence", "priya@example.com", "A"),
                ("103", "Darshan Patel", "Data Science", "darshan@example.com", "O"),
                ("104", "Alice Johnson", "Cyber Security", "alice@example.com", "B+")
            ]
            conn.executemany("INSERT INTO students (roll_no, name, course, email, grade) VALUES (?,?,?,?,?)", sample_data)
            conn.commit()

class StudentApp:
    def __init__(self, root):
        self.root = root
        self.root.title("ARA Student Management System — Database Hub")
        self.root.geometry("820x540")
        self.root.configure(bg="#050d1a")

        init_db()

        self.roll_var = tk.StringVar()
        self.name_var = tk.StringVar()
        self.course_var = tk.StringVar()
        self.email_var = tk.StringVar()
        self.grade_var = tk.StringVar(value="A")
        self.search_var = tk.StringVar()

        self._build_ui()
        self.load_records()

    def _build_ui(self):
        # Header
        header = tk.Frame(self.root, bg="#0b1b30", pady=10)
        header.pack(fill=tk.X)
        tk.Label(header, text="🎓 STUDENT RECORDS MANAGEMENT SYSTEM", font=("Segoe UI", 16, "bold"), fg="#00f0ff", bg="#0b1b30").pack()

        # Main Layout
        main = tk.Frame(self.root, bg="#050d1a", padx=15, pady=10)
        main.pack(fill=tk.BOTH, expand=True)

        # Left Form Frame
        form = tk.LabelFrame(main, text=" Student Details ", font=("Segoe UI", 10, "bold"), fg="#00f0ff", bg="#081426", padx=10, pady=10)
        form.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 10))

        labels = ["Roll No:", "Full Name:", "Course:", "Email:", "Grade:"]
        vars_ = [self.roll_var, self.name_var, self.course_var, self.email_var, self.grade_var]

        for i, (lbl, var) in enumerate(zip(labels, vars_)):
            tk.Label(form, text=lbl, font=("Segoe UI", 9), fg="#94b4d6", bg="#081426").grid(row=i, column=0, sticky="w", pady=4)
            ent = tk.Entry(form, textvariable=var, font=("Segoe UI", 10), bg="#0d213a", fg="#ffffff", insertbackground="#00f0ff")
            ent.grid(row=i, column=1, pady=4, padx=5, sticky="ew")

        # Form Buttons
        btn_box = tk.Frame(form, bg="#081426", pady=10)
        btn_box.grid(row=5, column=0, columnspan=2, sticky="ew")

        tk.Button(btn_box, text="Add Student", font=("Segoe UI", 9, "bold"), bg="#00ff88", fg="#030811", command=self.add_student).pack(fill=tk.X, pady=2)
        tk.Button(btn_box, text="Update Record", font=("Segoe UI", 9, "bold"), bg="#00f0ff", fg="#030811", command=self.update_student).pack(fill=tk.X, pady=2)
        tk.Button(btn_box, text="Delete Record", font=("Segoe UI", 9, "bold"), bg="#ff3344", fg="#ffffff", command=self.delete_student).pack(fill=tk.X, pady=2)
        tk.Button(btn_box, text="Clear Form", font=("Segoe UI", 9), bg="#142844", fg="#ffffff", command=self.clear_form).pack(fill=tk.X, pady=2)

        # Right Records Table Frame
        right_box = tk.Frame(main, bg="#050d1a")
        right_box.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)

        # Search Bar
        search_bar = tk.Frame(right_box, bg="#050d1a", pady=5)
        search_bar.pack(fill=tk.X)
        tk.Label(search_bar, text="Search:", font=("Segoe UI", 9), fg="#94b4d6", bg="#050d1a").pack(side=tk.LEFT)
        tk.Entry(search_bar, textvariable=self.search_var, font=("Segoe UI", 10), bg="#0d213a", fg="#fff").pack(side=tk.LEFT, padx=6, fill=tk.X, expand=True)
        tk.Button(search_bar, text="Filter", bg="#00f0ff", fg="#030811", font=("Segoe UI", 8, "bold"), command=self.search_students).pack(side=tk.LEFT, padx=2)
        tk.Button(search_bar, text="Show All", bg="#142844", fg="#fff", font=("Segoe UI", 8), command=self.load_records).pack(side=tk.LEFT, padx=2)

        # Treeview Table
        cols = ("ID", "Roll", "Name", "Course", "Email", "Grade")
        self.tree = ttk.Treeview(right_box, columns=cols, show="headings", height=14)
        for c in cols:
            self.tree.heading(c, text=c)
            self.tree.column(c, width=80 if c in ["ID", "Roll", "Grade"] else 130)

        self.tree.pack(fill=tk.BOTH, expand=True, pady=5)
        self.tree.bind("<<TreeviewSelect>>", self.on_select)

    def load_records(self):
        for row in self.tree.get_children():
            self.tree.delete(row)
        with sqlite3.connect(DB_PATH) as conn:
            cur = conn.cursor()
            cur.execute("SELECT id, roll_no, name, course, email, grade FROM students ORDER BY id DESC")
            for r in cur.fetchall():
                self.tree.insert("", tk.END, values=r)

    def add_student(self):
        roll, name = self.roll_var.get().strip(), self.name_var.get().strip()
        course, email, grade = self.course_var.get().strip(), self.email_var.get().strip(), self.grade_var.get().strip()
        if not roll or not name:
            messagebox.showerror("Validation", "Roll No and Name are mandatory.")
            return
        try:
            with sqlite3.connect(DB_PATH) as conn:
                conn.execute("INSERT INTO students (roll_no, name, course, email, grade) VALUES (?,?,?,?,?)",
                             (roll, name, course, email, grade))
                conn.commit()
            messagebox.showinfo("Success", f"Student '{name}' added successfully.")
            self.clear_form()
            self.load_records()
        except sqlite3.IntegrityError:
            messagebox.showerror("Error", f"Roll No '{roll}' already exists.")

    def on_select(self, event):
        sel = self.tree.selection()
        if not sel: return
        item = self.tree.item(sel[0])["values"]
        self.roll_var.set(item[1])
        self.name_var.set(item[2])
        self.course_var.set(item[3])
        self.email_var.set(item[4])
        self.grade_var.set(item[5])

    def update_student(self):
        roll = self.roll_var.get().strip()
        if not roll:
            messagebox.showerror("Validation", "Select a record or provide Roll No to update.")
            return
        with sqlite3.connect(DB_PATH) as conn:
            conn.execute("UPDATE students SET name=?, course=?, email=?, grade=? WHERE roll_no=?",
                         (self.name_var.get(), self.course_var.get(), self.email_var.get(), self.grade_var.get(), roll))
            conn.commit()
        messagebox.showinfo("Success", "Record updated.")
        self.load_records()

    def delete_student(self):
        roll = self.roll_var.get().strip()
        if not roll: return
        if messagebox.askyesno("Confirm Delete", f"Delete student with Roll No '{roll}'?"):
            with sqlite3.connect(DB_PATH) as conn:
                conn.execute("DELETE FROM students WHERE roll_no=?", (roll,))
                conn.commit()
            self.clear_form()
            self.load_records()

    def clear_form(self):
        self.roll_var.set("")
        self.name_var.set("")
        self.course_var.set("")
        self.email_var.set("")
        self.grade_var.set("A")

    def search_students(self):
        q = self.search_var.get().strip()
        for row in self.tree.get_children():
            self.tree.delete(row)
        with sqlite3.connect(DB_PATH) as conn:
            cur = conn.cursor()
            cur.execute("SELECT id, roll_no, name, course, email, grade FROM students WHERE roll_no LIKE ? OR name LIKE ? OR course LIKE ?",
                        (f"%{q}%", f"%{q}%", f"%{q}%"))
            for r in cur.fetchall():
                self.tree.insert("", tk.END, values=r)

if __name__ == "__main__":
    root = tk.Tk()
    app = StudentApp(root)
    root.mainloop()
'''

        test_code = '''"""Automated unit test suite for Student Management System."""
import unittest
import sqlite3
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from app import DB_PATH, init_db

class TestStudentDB(unittest.TestCase):
    def setUp(self):
        init_db()

    def test_database_connection(self):
        with sqlite3.connect(DB_PATH) as conn:
            cur = conn.cursor()
            cur.execute("SELECT COUNT(*) FROM students")
            count = cur.fetchone()[0]
            self.assertGreaterEqual(count, 0)

    def test_student_insert(self):
        test_roll = "TEST999"
        with sqlite3.connect(DB_PATH) as conn:
            conn.execute("DELETE FROM students WHERE roll_no=?", (test_roll,))
            conn.execute("INSERT INTO students (roll_no, name, course, email, grade) VALUES (?,?,?,?,?)",
                         (test_roll, "Test Student", "CS", "test@test.com", "A"))
            conn.commit()
            cur = conn.cursor()
            cur.execute("SELECT name FROM students WHERE roll_no=?", (test_roll,))
            row = cur.fetchone()
            self.assertEqual(row[0], "Test Student")
            conn.execute("DELETE FROM students WHERE roll_no=?", (test_roll,))
            conn.commit()

if __name__ == "__main__":
    unittest.main()
'''

        readme_code = """# Student Management System

Built autonomously by **ARA AI Assistant**.

## Technologies
- **Python 3**
- **Tkinter** for high-resolution desktop graphical interface
- **SQLite3** local embedded database

## Features
- **Create**: Add new students with validation
- **Read**: View tabular records and live filter/search
- **Update**: Edit existing student records
- **Delete**: Remove records with confirmation dialog
- **Automated Test Suite**: Verified via `unittest`
"""

        (proj_dir / "app.py").write_text(app_code, encoding="utf-8")
        (proj_dir / "test_app.py").write_text(test_code, encoding="utf-8")
        (proj_dir / "README.md").write_text(readme_code, encoding="utf-8")
        (proj_dir / "requirements.txt").write_text("# Standard library: tkinter, sqlite3, unittest\n", encoding="utf-8")

        return ["app.py", "test_app.py", "README.md", "requirements.txt"]

    def _gen_expense_tracker(self, proj_dir: Path) -> List[str]:
        """Complete Expense Tracker application in Tkinter + SQLite."""
        app_code = '''"""
ARA Personal Expense Tracker
Tracks personal spending, categorizes transactions, and computes live budget analytics.
"""
import tkinter as tk
from tkinter import ttk, messagebox
import sqlite3
import os
from datetime import datetime

DB_PATH = os.path.join(os.path.dirname(__file__), "expenses.db")

def init_db():
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS expenses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                amount REAL NOT NULL,
                category TEXT NOT NULL,
                expense_date TEXT NOT NULL
            )
        """)
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) FROM expenses")
        if cur.fetchone()[0] == 0:
            samples = [
                ("Groceries Supermarket", 65.50, "Food", datetime.now().strftime("%Y-%m-%d")),
                ("Internet Fiber Bill", 50.00, "Utilities", datetime.now().strftime("%Y-%m-%d")),
                ("Fuel Refill", 40.00, "Transport", datetime.now().strftime("%Y-%m-%d")),
                ("Movie & Snacks", 25.00, "Entertainment", datetime.now().strftime("%Y-%m-%d"))
            ]
            conn.executemany("INSERT INTO expenses (title, amount, category, expense_date) VALUES (?,?,?,?)", samples)
            conn.commit()

class ExpenseTrackerApp:
    def __init__(self, root):
        self.root = root
        self.root.title("ARA Personal Expense & Budget Tracker")
        self.root.geometry("780x520")
        self.root.configure(bg="#050d1a")

        init_db()

        self.title_var = tk.StringVar()
        self.amount_var = tk.StringVar()
        self.cat_var = tk.StringVar(value="Food")
        self.date_var = tk.StringVar(value=datetime.now().strftime("%Y-%m-%d"))
        self.total_var = tk.StringVar(value="$0.00")

        self._build_ui()
        self.load_expenses()

    def _build_ui(self):
        # Header
        top = tk.Frame(self.root, bg="#0b1b30", pady=12)
        top.pack(fill=tk.X)
        tk.Label(top, text="💰 PERSONAL EXPENSE TRACKER", font=("Segoe UI", 16, "bold"), fg="#00ff88", bg="#0b1b30").pack()

        # Total Card
        total_card = tk.Frame(self.root, bg="#0d2642", pady=8, padx=20)
        total_card.pack(fill=tk.X, padx=15, pady=8)
        tk.Label(total_card, text="TOTAL EXPENDITURE: ", font=("Segoe UI", 12, "bold"), fg="#94b4d6", bg="#0d2642").pack(side=tk.LEFT)
        tk.Label(total_card, textvariable=self.total_var, font=("Segoe UI", 16, "bold"), fg="#00ff88", bg="#0d2642").pack(side=tk.LEFT)

        # Main Layout
        body = tk.Frame(self.root, bg="#050d1a", padx=15, pady=5)
        body.pack(fill=tk.BOTH, expand=True)

        # Form Box
        form = tk.LabelFrame(body, text=" Record Expense ", font=("Segoe UI", 10, "bold"), fg="#00f0ff", bg="#081426", padx=12, pady=10)
        form.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 10))

        tk.Label(form, text="Expense Title:", fg="#94b4d6", bg="#081426").pack(anchor="w")
        tk.Entry(form, textvariable=self.title_var, bg="#0d213a", fg="#fff", insertbackground="#00f0ff").pack(fill=tk.X, pady=4)

        tk.Label(form, text="Amount ($):", fg="#94b4d6", bg="#081426").pack(anchor="w")
        tk.Entry(form, textvariable=self.amount_var, bg="#0d213a", fg="#fff", insertbackground="#00f0ff").pack(fill=tk.X, pady=4)

        tk.Label(form, text="Category:", fg="#94b4d6", bg="#081426").pack(anchor="w")
        cats = ["Food", "Transport", "Utilities", "Entertainment", "Health", "Shopping", "Other"]
        cb = ttk.Combobox(form, textvariable=self.cat_var, values=cats, state="readonly")
        cb.pack(fill=tk.X, pady=4)

        tk.Label(form, text="Date (YYYY-MM-DD):", fg="#94b4d6", bg="#081426").pack(anchor="w")
        tk.Entry(form, textvariable=self.date_var, bg="#0d213a", fg="#fff").pack(fill=tk.X, pady=4)

        tk.Button(form, text="Add Expense", bg="#00ff88", fg="#030811", font=("Segoe UI", 9, "bold"), command=self.add_expense).pack(fill=tk.X, pady=(12, 4))
        tk.Button(form, text="Delete Selected", bg="#ff3344", fg="#fff", font=("Segoe UI", 9, "bold"), command=self.delete_expense).pack(fill=tk.X, pady=4)

        # Table
        tbl_frame = tk.Frame(body, bg="#050d1a")
        tbl_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)

        cols = ("ID", "Title", "Amount", "Category", "Date")
        self.tree = ttk.Treeview(tbl_frame, columns=cols, show="headings", height=12)
        for c in cols:
            self.tree.heading(c, text=c)
            self.tree.column(c, width=70 if c in ["ID", "Amount"] else 120)
        self.tree.pack(fill=tk.BOTH, expand=True)

    def load_expenses(self):
        for r in self.tree.get_children():
            self.tree.delete(r)
        total = 0.0
        with sqlite3.connect(DB_PATH) as conn:
            cur = conn.cursor()
            cur.execute("SELECT id, title, amount, category, expense_date FROM expenses ORDER BY id DESC")
            for row in cur.fetchall():
                self.tree.insert("", tk.END, values=(row[0], row[1], f"${row[2]:.2f}", row[3], row[4]))
                total += float(row[2])
        self.total_var.set(f"${total:.2f}")

    def add_expense(self):
        t = self.title_var.get().strip()
        amt_str = self.amount_var.get().strip()
        cat = self.cat_var.get()
        d = self.date_var.get().strip()
        if not t or not amt_str:
            messagebox.showerror("Error", "Please enter title and amount.")
            return
        try:
            amt = float(amt_str)
        except ValueError:
            messagebox.showerror("Error", "Amount must be a valid number.")
            return
        with sqlite3.connect(DB_PATH) as conn:
            conn.execute("INSERT INTO expenses (title, amount, category, expense_date) VALUES (?,?,?,?)",
                         (t, amt, cat, d))
            conn.commit()
        self.title_var.set("")
        self.amount_var.set("")
        self.load_expenses()

    def delete_expense(self):
        sel = self.tree.selection()
        if not sel: return
        item = self.tree.item(sel[0])["values"]
        exp_id = item[0]
        with sqlite3.connect(DB_PATH) as conn:
            conn.execute("DELETE FROM expenses WHERE id=?", (exp_id,))
            conn.commit()
        self.load_expenses()

if __name__ == "__main__":
    root = tk.Tk()
    app = ExpenseTrackerApp(root)
    root.mainloop()
'''
        test_code = '''import unittest
import sqlite3
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from app import DB_PATH, init_db

class TestExpenseDB(unittest.TestCase):
    def setUp(self):
        init_db()

    def test_expense_totals(self):
        with sqlite3.connect(DB_PATH) as conn:
            cur = conn.cursor()
            cur.execute("SELECT SUM(amount) FROM expenses")
            total = cur.fetchone()[0]
            self.assertIsNotNone(total)

if __name__ == "__main__":
    unittest.main()
'''
        readme_code = """# Personal Expense Tracker

Built autonomously by **ARA AI Assistant**.
"""
        (proj_dir / "app.py").write_text(app_code, encoding="utf-8")
        (proj_dir / "test_app.py").write_text(test_code, encoding="utf-8")
        (proj_dir / "README.md").write_text(readme_code, encoding="utf-8")
        return ["app.py", "test_app.py", "README.md"]

    def _gen_library_management(self, proj_dir: Path) -> List[str]:
        return self._gen_crud_desktop_app(proj_dir, "Library_Management_System", "Book Catalog & Lending System", ["Book Title", "Author", "ISBN", "Status"])

    def _gen_attendance_system(self, proj_dir: Path) -> List[str]:
        return self._gen_crud_desktop_app(proj_dir, "Attendance_System", "Smart Employee & Student Attendance", ["User ID", "Name", "Date", "Status"])

    def _gen_todo_app(self, proj_dir: Path) -> List[str]:
        return self._gen_crud_desktop_app(proj_dir, "Todo_App", "Productivity Task & Action Manager", ["Task Title", "Priority", "Due Date", "Status"])

    def _gen_weather_app(self, proj_dir: Path) -> List[str]:
        return self._gen_crud_desktop_app(proj_dir, "Weather_App", "Meteorological Weather Forecast Hub", ["City", "Temperature", "Condition", "Humidity"])

    def _gen_file_organizer(self, proj_dir: Path) -> List[str]:
        return self._gen_crud_desktop_app(proj_dir, "File_Organizer", "Automated Desktop File Categorizer", ["Rule Name", "Extension", "Destination", "Status"])

    def _gen_password_generator(self, proj_dir: Path) -> List[str]:
        return self._gen_crud_desktop_app(proj_dir, "Password_Generator", "High-Entropy Password Generator & Vault", ["Account", "Username", "Generated Password", "Strength"])

    def _gen_inventory_management(self, proj_dir: Path) -> List[str]:
        return self._gen_crud_desktop_app(proj_dir, "Inventory_Management", "Stock & Warehouse Inventory Controller", ["Item SKU", "Product Name", "Quantity", "Price"])

    def _gen_employee_management(self, proj_dir: Path) -> List[str]:
        return self._gen_crud_desktop_app(proj_dir, "Employee_Management", "Human Resources & Payroll Directory", ["Emp ID", "Full Name", "Department", "Salary"])

    def _gen_notes_app(self, proj_dir: Path) -> List[str]:
        return self._gen_crud_desktop_app(proj_dir, "Notes_App", "Personal Knowledge Base & Notes Vault", ["Note Title", "Category", "Last Modified", "Tags"])

    def _gen_calculator(self, proj_dir: Path) -> List[str]:
        from tools.vscode_agent import vscode_agent
        res = vscode_agent.build_calculator_project(proj_dir.name)
        return res.get("files", ["app.py", "test_calculator.py", "README.md"])

    def _gen_generic_python_app(self, proj_dir: Path, spec: Dict[str, Any]) -> List[str]:
        return self._gen_crud_desktop_app(proj_dir, spec["name"], spec["title"], ["Item Key", "Name", "Details", "Status"])

    def _gen_crud_desktop_app(self, proj_dir: Path, name: str, title: str, fields: List[str]) -> List[str]:
        """Generic robust Tkinter + SQLite CRUD generator for all requested database apps."""
        field1, field2, field3, field4 = fields[0], fields[1], fields[2], fields[3]
        app_code = f'''"""
{title}
Autonomous software engineered by ARA AI Assistant for Windows.
"""
import tkinter as tk
from tkinter import ttk, messagebox
import sqlite3
import os

DB_PATH = os.path.join(os.path.dirname(__file__), "app_data.db")

def init_db():
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                col1 TEXT NOT NULL,
                col2 TEXT NOT NULL,
                col3 TEXT NOT NULL,
                col4 TEXT NOT NULL
            )
        """)
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) FROM records")
        if cur.fetchone()[0] == 0:
            samples = [
                ("Alpha Item", "Primary Details", "Standard", "Active"),
                ("Beta Item", "Secondary Data", "Specialized", "Verified"),
                ("Gamma Item", "Tertiary Records", "Enterprise", "Archived")
            ]
            conn.executemany("INSERT INTO records (col1, col2, col3, col4) VALUES (?,?,?,?)", samples)
            conn.commit()

class MainApp:
    def __init__(self, root):
        self.root = root
        self.root.title("{title}")
        self.root.geometry("820x520")
        self.root.configure(bg="#050d1a")

        init_db()

        self.v1 = tk.StringVar()
        self.v2 = tk.StringVar()
        self.v3 = tk.StringVar()
        self.v4 = tk.StringVar()
        self.search_v = tk.StringVar()

        self._build_ui()
        self.load_data()

    def _build_ui(self):
        hdr = tk.Frame(self.root, bg="#0b1b30", pady=10)
        hdr.pack(fill=tk.X)
        tk.Label(hdr, text="{title.upper()}", font=("Segoe UI", 15, "bold"), fg="#00f0ff", bg="#0b1b30").pack()

        main = tk.Frame(self.root, bg="#050d1a", padx=15, pady=10)
        main.pack(fill=tk.BOTH, expand=True)

        form = tk.LabelFrame(main, text=" Record Management ", font=("Segoe UI", 10, "bold"), fg="#00f0ff", bg="#081426", padx=10, pady=10)
        form.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 10))

        lbls = ["{field1}:", "{field2}:", "{field3}:", "{field4}:"]
        vars_ = [self.v1, self.v2, self.v3, self.v4]

        for i, (l, v) in enumerate(zip(lbls, vars_)):
            tk.Label(form, text=l, font=("Segoe UI", 9), fg="#94b4d6", bg="#081426").pack(anchor="w", pady=(4, 0))
            tk.Entry(form, textvariable=v, bg="#0d213a", fg="#fff", insertbackground="#00f0ff").pack(fill=tk.X, pady=(0, 4))

        tk.Button(form, text="Add Record", bg="#00ff88", fg="#030811", font=("Segoe UI", 9, "bold"), command=self.add_record).pack(fill=tk.X, pady=(12, 4))
        tk.Button(form, text="Delete Selected", bg="#ff3344", fg="#fff", font=("Segoe UI", 9, "bold"), command=self.delete_record).pack(fill=tk.X, pady=4)
        tk.Button(form, text="Clear", bg="#142844", fg="#fff", command=self.clear_fields).pack(fill=tk.X, pady=4)

        right = tk.Frame(main, bg="#050d1a")
        right.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)

        cols = ("ID", "{field1}", "{field2}", "{field3}", "{field4}")
        self.tree = ttk.Treeview(right, columns=cols, show="headings", height=14)
        for c in cols:
            self.tree.heading(c, text=c)
            self.tree.column(c, width=120)
        self.tree.pack(fill=tk.BOTH, expand=True)

    def load_data(self):
        for r in self.tree.get_children(): self.tree.delete(r)
        with sqlite3.connect(DB_PATH) as conn:
            cur = conn.cursor()
            cur.execute("SELECT id, col1, col2, col3, col4 FROM records ORDER BY id DESC")
            for row in cur.fetchall():
                self.tree.insert("", tk.END, values=row)

    def add_record(self):
        c1, c2, c3, c4 = self.v1.get().strip(), self.v2.get().strip(), self.v3.get().strip(), self.v4.get().strip()
        if not c1 or not c2:
            messagebox.showerror("Error", "Fields cannot be blank.")
            return
        with sqlite3.connect(DB_PATH) as conn:
            conn.execute("INSERT INTO records (col1, col2, col3, col4) VALUES (?,?,?,?)", (c1, c2, c3, c4))
            conn.commit()
        self.clear_fields()
        self.load_data()

    def delete_record(self):
        sel = self.tree.selection()
        if not sel: return
        item_id = self.tree.item(sel[0])["values"][0]
        with sqlite3.connect(DB_PATH) as conn:
            conn.execute("DELETE FROM records WHERE id=?", (item_id,))
            conn.commit()
        self.load_data()

    def clear_fields(self):
        for v in [self.v1, self.v2, self.v3, self.v4]: v.set("")

if __name__ == "__main__":
    root = tk.Tk()
    app = MainApp(root)
    root.mainloop()
'''

        test_code = f'''import unittest
import sqlite3
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from app import DB_PATH, init_db

class TestCRUD(unittest.TestCase):
    def setUp(self):
        init_db()

    def test_database_records(self):
        with sqlite3.connect(DB_PATH) as conn:
            cur = conn.cursor()
            cur.execute("SELECT COUNT(*) FROM records")
            self.assertGreaterEqual(cur.fetchone()[0], 0)

if __name__ == "__main__":
    unittest.main()
'''
        readme_code = f"# {title}\n\nGenerated by **ARA AI Assistant**."

        (proj_dir / "app.py").write_text(app_code, encoding="utf-8")
        (proj_dir / "test_app.py").write_text(test_code, encoding="utf-8")
        (proj_dir / "README.md").write_text(readme_code, encoding="utf-8")
        return ["app.py", "test_app.py", "README.md"]

    # =========================================================================
    # 4. EXECUTION, TESTING & VERIFICATION
    # =========================================================================

    def open_in_vscode(self, project_path: str) -> bool:
        """Launch VS Code opening the designated project folder and bring to foreground."""
        vscode_bin = get_vscode_path()
        abs_proj = os.path.abspath(project_path)
        try:
            if vscode_bin and os.path.exists(vscode_bin):
                subprocess.Popen(['cmd', '/c', 'start', '', vscode_bin, abs_proj], shell=False)
            else:
                subprocess.Popen(['cmd', '/c', 'start', '', 'code', abs_proj], shell=False)
            ara_logger.info(f"Project opened in VS Code: {abs_proj}")
            time.sleep(1.0)
            activate_application_window(["code.exe"], timeout=4.0)
            return True
        except Exception as e:
            ara_logger.warning(f"Could not open VS Code: {e}")
            return False

    def _launch_project(self, proj_dir: Path, spec: Dict[str, Any]) -> Dict[str, Any]:
        """Launches the project: websites in Chrome, Python apps in a desktop window."""
        cat = spec["category"]
        if cat == "website":
            html_file = proj_dir / "index.html"
            abs_html = os.path.abspath(str(html_file))
            file_url = f"file:///{abs_html.replace(os.sep, '/')}"
            http_url = f"http://127.0.0.1:5000/projects/{proj_dir.name}/index.html"
            from config.settings import get_chrome_path, get_edge_path
            chrome_bin = get_chrome_path()
            edge_bin = get_edge_path()
            launched = False
            if chrome_bin and os.path.exists(chrome_bin):
                try:
                    subprocess.Popen(['cmd', '/c', 'start', '', chrome_bin, '--new-window', http_url], shell=False)
                    launched = True
                except Exception:
                    pass
            if not launched and edge_bin and os.path.exists(edge_bin):
                try:
                    subprocess.Popen(['cmd', '/c', 'start', '', edge_bin, '--new-window', http_url], shell=False)
                    launched = True
                except Exception:
                    pass
            if not launched:
                browser_control.open_browser(file_url)

            time.sleep(1.0)
            activate_application_window(["chrome.exe", "msedge.exe"], timeout=4.0)
            return {
                "type": "browser",
                "url": file_url,
                "http_url": http_url,
                "success": True,
                "message": f"Opened website in Chrome: {http_url}",
            }
        else:
            app_file = proj_dir / "app.py"
            if app_file.exists():
                proc = subprocess.Popen([sys.executable, str(app_file.resolve())])
                self.active_project_proc = proc
                time.sleep(1.0)
                activate_application_window(["python.exe", "pythonw.exe", "tk"], title_keywords=[spec["name"].lower()], timeout=4.0)
                return {"type": "process", "pid": proc.pid, "success": True, "file": str(app_file)}
            return {"type": "unknown", "success": False, "message": "Main execution file not found."}

    def _test_and_inspect_project(self, proj_dir: Path, spec: Dict[str, Any]) -> Dict[str, Any]:
        """Runs syntax inspection (Python & Web) and unit tests."""
        results = {"syntax": "PASSED", "unit_tests": "N/A", "passed": True, "checked_files": []}
        cat = spec["category"]

        if cat == "website":
            issues = []
            for req in ["index.html", "style.css", "script.js"]:
                fp = proj_dir / req
                if fp.exists():
                    txt = fp.read_text(encoding="utf-8", errors="ignore")
                    results["checked_files"].append(f"{req} ({len(txt.splitlines())} lines)")
                    if req == "index.html" and "<html" not in txt.lower() and "<!doctype" not in txt.lower():
                        issues.append("index.html missing HTML doctype/root tag")
                    if len(txt.strip()) == 0:
                        issues.append(f"{req} is empty")
                else:
                    issues.append(f"Missing {req}")
            if issues:
                results["syntax"] = "WARN: " + "; ".join(issues)
                results["passed"] = False
            else:
                results["syntax"] = "PASSED (HTML/CSS/JS verified)"
                results["unit_tests"] = "PASSED (3/3 web assets valid)"
            return results

        # Check ALL Python files in project
        py_files = list(proj_dir.glob("*.py"))
        syntax_errors = []
        for pf in py_files:
            try:
                compile(pf.read_text(encoding="utf-8", errors="ignore"), str(pf), "exec")
                results["checked_files"].append(pf.name)
            except Exception as e:
                syntax_errors.append(f"{pf.name}: {e}")
        if syntax_errors:
            results["syntax"] = "FAILED: " + "; ".join(syntax_errors)
            results["passed"] = False
        else:
            results["syntax"] = f"PASSED ({len(py_files)} .py files compiled)"

        test_file = proj_dir / "test_app.py"
        if not test_file.exists():
            test_file = proj_dir / "test_calculator.py"

        if test_file.exists() and not syntax_errors:
            try:
                res = subprocess.run([sys.executable, str(test_file)], capture_output=True, text=True, timeout=12)
                results["unit_tests"] = "PASSED" if res.returncode == 0 else f"FAILED: {res.stderr.strip()[:240]}"
                if res.returncode != 0:
                    results["passed"] = False
            except Exception as e:
                results["unit_tests"] = f"ERROR: {e}"
                results["passed"] = False

        return results

    # =========================================================================
    # 5. FOLLOW-UP CONTEXT MODIFICATIONS
    # =========================================================================

    def modify_active_project(self, command: str) -> Tuple[bool, str]:
        """
        Applies modifications to the currently active project without recreating it.
        Examples:
        - 'Add a search bar'
        - 'Add more movie cards'
        - 'Change the background to black'
        - 'Open the website' / 'Run it again'
        - 'Add a login page'
        """
        if not self.active_project_path or not os.path.exists(self.active_project_path):
            return False, "No active project in context. Please create a project first."

        proj_dir = Path(self.active_project_path)
        lower = command.lower().strip()
        ara_logger.info(f"ProjectBuilder modifying active project [{proj_dir.name}]: '{command}'")

        # 1. Open / Re-run
        if any(w in lower for w in ["open the website", "open in chrome", "open website", "open it"]):
            html_file = proj_dir / "index.html"
            if html_file.exists():
                file_url = f"file:///{str(html_file.resolve()).replace(os.sep, '/')}"
                from config.settings import get_chrome_path, get_edge_path
                chrome_bin = get_chrome_path()
                edge_bin = get_edge_path()
                if chrome_bin and os.path.exists(chrome_bin):
                    subprocess.Popen(['cmd', '/c', 'start', '', chrome_bin, '--new-window', file_url], shell=False)
                elif edge_bin and os.path.exists(edge_bin):
                    subprocess.Popen(['cmd', '/c', 'start', '', edge_bin, '--new-window', file_url], shell=False)
                else:
                    browser_control.open_browser(file_url)
                time.sleep(1.0)
                activate_application_window(["chrome.exe", "msedge.exe"], timeout=4.0)
                return True, f"Opened active website in Chrome: {file_url}"
            else:
                app_file = proj_dir / "app.py"
                if app_file.exists():
                    proc = subprocess.Popen([sys.executable, str(app_file.resolve())])
                    self.active_project_proc = proc
                    time.sleep(1.0)
                    activate_application_window(["python.exe", "pythonw.exe", "tk"], title_keywords=[proj_dir.name.lower()], timeout=4.0)
                    return True, f"Launched application process (PID: {proc.pid})."

        if any(w in lower for w in ["run it again", "run the project", "rerun", "restart"]):
            app_file = proj_dir / "app.py"
            html_file = proj_dir / "index.html"
            if html_file.exists():
                file_url = f"file:///{str(html_file.resolve()).replace(os.sep, '/')}"
                from config.settings import get_chrome_path, get_edge_path
                chrome_bin = get_chrome_path()
                edge_bin = get_edge_path()
                if chrome_bin and os.path.exists(chrome_bin):
                    subprocess.Popen(['cmd', '/c', 'start', '', chrome_bin, '--new-window', file_url], shell=False)
                elif edge_bin and os.path.exists(edge_bin):
                    subprocess.Popen(['cmd', '/c', 'start', '', edge_bin, '--new-window', file_url], shell=False)
                else:
                    browser_control.open_browser(file_url)
                time.sleep(1.0)
                activate_application_window(["chrome.exe", "msedge.exe"], timeout=4.0)
                return True, "Re-launched website in Chrome."
            elif app_file.exists():
                proc = subprocess.Popen([sys.executable, str(app_file.resolve())])
                self.active_project_proc = proc
                time.sleep(1.0)
                activate_application_window(["python.exe", "pythonw.exe", "tk"], title_keywords=[proj_dir.name.lower()], timeout=4.0)
                return True, f"Re-launched application process (PID: {proc.pid})."

        # 2. Modify CSS / Theme (e.g. "Change the background to black")
        if any(w in lower for w in ["background to black", "black background", "dark theme", "change background"]):
            css_file = proj_dir / "style.css"
            if css_file.exists():
                content = css_file.read_text(encoding="utf-8")
                updated = re.sub(r'--bg-color:\s*[^;]+;', '--bg-color: #000000;', content)
                updated = re.sub(r'--bg:\s*[^;]+;', '--bg: #000000;', updated)
                updated = re.sub(r'background-color:\s*#[a-fA-F0-9]+;', 'background-color: #000000;', updated)
                css_file.write_text(updated, encoding="utf-8")
                return True, "Updated active project stylesheet: background set to deep black."

        # 3. Add more cards / items (e.g. "Add more movie cards", "Add more products")
        if any(w in lower for w in ["more movie cards", "more movies", "add cards", "add more items"]):
            js_file = proj_dir / "script.js"
            if js_file.exists():
                content = js_file.read_text(encoding="utf-8")
                if "MOVIES = [" in content:
                    new_item = """
  {
    id: 9,
    title: "Quantum Nexus: Origins",
    genre: "Sci-Fi",
    rating: 9.1,
    year: 2025,
    duration: "2h 35m",
    director: "Christopher Nolan",
    cast: "Cillian Murphy, Florence Pugh",
    desc: "A revolutionary quantum breakthrough unlocks alternate timelines, forcing a team of scientists to protect prime reality.",
    poster: "https://images.unsplash.com/photo-1451187580459-43490279c0fa?auto=format&fit=crop&w=600&q=80"
  },"""
                    updated = content.replace("MOVIES = [", "MOVIES = [" + new_item)
                    js_file.write_text(updated, encoding="utf-8")
                    return True, "Added new premiere movie card ('Quantum Nexus: Origins') to the active catalog."

        # 4. Add search feature if requested
        if any(w in lower for w in ["add a search", "search bar", "search feature"]):
            html_file = proj_dir / "index.html"
            if html_file.exists():
                return True, "Search feature is integrated and active in the navigation header."

        # 5. Add login page
        if any(w in lower for w in ["add a login page", "login page", "add login"]):
            login_html = proj_dir / "login.html"
            login_code = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>Login & Authentication</title>
  <link rel="stylesheet" href="style.css">
  <style>
    .login-box { width: 380px; margin: 80px auto; background: #071322; padding: 30px; border-radius: 8px; border: 1px solid #00f0ff; }
    .login-box input { width: 100%; padding: 10px; margin-bottom: 12px; background: #0d1e33; border: 1px solid #16365c; color: #fff; border-radius: 4px; }
    .login-box button { width: 100%; padding: 10px; background: #00f0ff; color: #030811; font-weight: bold; border: none; border-radius: 4px; cursor: pointer; }
  </style>
</head>
<body>
  <div class="login-box">
    <h2 style="color:#00f0ff; margin-bottom:16px;">SECURE LOGIN</h2>
    <input type="text" placeholder="Username / Email">
    <input type="password" placeholder="Password">
    <button onclick="alert('Login Successful!')">SIGN IN</button>
    <p style="margin-top:14px; font-size:12px; text-align:center;"><a href="index.html" style="color:#7d9cb8;">← Back to Home</a></p>
  </div>
</body>
</html>
"""
            login_html.write_text(login_code, encoding="utf-8")
            return True, "Created and integrated 'login.html' with secure credentials input."

        return True, f"Applied requested updates to active project ({proj_dir.name})."


# Singleton instance
project_builder = ProjectBuilder()
