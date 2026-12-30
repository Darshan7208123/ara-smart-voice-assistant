import uuid
from typing import Dict, Any, List

class TaskPlanner:
    """Decomposes structured intents into sequential, transparent execution steps."""

    def plan_task(self, intent_data: Dict[str, Any], raw_command: str) -> Dict[str, Any]:
        task_id = str(uuid.uuid4())[:8]
        intent = intent_data.get("intent", "conversational")
        params = intent_data.get("parameters", {})
        explanation = intent_data.get("explanation", f"Execute {intent}")
        requires_approval = intent_data.get("requires_approval", False)

        steps: List[Dict[str, Any]] = []

        if intent == "greeting":
            steps = [
                {"name": "Greet User", "desc": "Respond warmly to user greeting", "action": "respond_greeting"}
            ]

        elif intent == "get_time_date":
            steps = [
                {"name": "Check System Clock", "desc": "Read system local time and date", "action": "read_clock"}
            ]

        elif intent == "set_user_name":
            name = params.get("name", "User")
            steps = [
                {"name": "Save User Name", "desc": f"Store '{name}' in SQLite persistent memory", "action": "save_name"}
            ]

        elif intent == "voice_register_user":
            name = params.get("name", "User")
            steps = [
                {"name": "Confirm & Capture Biometrics", "desc": f"Capture facial embeddings from camera for '{name}'", "action": "enroll_user_face"}
            ]

        elif intent == "change_user_name":
            new_name = params.get("new_name", "User")
            steps = [
                {"name": "Update User Identity", "desc": f"Update persistent profile to '{new_name}' in database", "action": "update_saved_name"}
            ]

        elif intent == "get_user_name":
            steps = [
                {"name": "Recall User Name", "desc": "Fetch stored name from persistent memory", "action": "recall_name"}
            ]

        elif intent == "open_command_mode":
            steps = [
                {"name": "Command Mode", "desc": "Switch voice listener to active command mode", "action": "set_command_mode"}
            ]

        elif intent == "close_command_mode":
            steps = [
                {"name": "Background Mode", "desc": "Return listener to standby background mode", "action": "unset_command_mode"}
            ]

        # Multi-Step Automation Planning
        elif intent == "play_nth_youtube":
            idx = params.get("index", 1)
            steps = [
                {"name": "Play Video Result", "desc": f"Open and play video #{idx} on YouTube", "action": "play_nth_yt"}
            ]

        elif intent == "media_playback":
            act = params.get("action", "toggle")
            steps = [
                {"name": "Media Playback", "desc": f"{act.title()} media playback", "action": "control_media"}
            ]

        elif intent == "scroll_page":
            direction = params.get("direction", "down")
            steps = [
                {"name": "Scroll Window", "desc": f"Scroll {direction} on current active window", "action": "scroll_page_action"}
            ]

        elif intent == "navigation_back":
            steps = [
                {"name": "Navigate Back", "desc": "Return to previous page in browser history", "action": "nav_back"}
            ]

        elif intent == "navigation_forward":
            steps = [
                {"name": "Navigate Forward", "desc": "Advance forward in browser history", "action": "nav_forward"}
            ]

        elif intent == "open_whatsapp":
            steps = [
                {"name": "Open WhatsApp", "desc": "Launch WhatsApp application or open WhatsApp Web", "action": "open_whatsapp_action"}
            ]

        elif intent == "search_whatsapp_web":
            steps = [
                {"name": "Search WhatsApp Web", "desc": "Open WhatsApp Web in visible browser", "action": "search_whatsapp_web_action"}
            ]

        elif intent == "open_whatsapp_chat":
            recip = params.get("recipient", "contact")
            steps = [
                {"name": "Locate Conversation", "desc": f"Search and open chat with {recip}", "action": "open_chat_action"}
            ]

        elif intent == "type_chat_message":
            msg = params.get("message", "")
            steps = [
                {"name": "Type Chat Message", "desc": f"Type '{msg}' visibly into chat input", "action": "type_message_action"}
            ]

        elif intent == "send_chat_message":
            steps = [
                {"name": "Verify & Send", "desc": "Confirm recipient and dispatch chat message", "action": "send_message_action"}
            ]

        elif intent == "open_croma":
            steps = [
                {"name": "Open Croma Store", "desc": "Open Croma website in visible browser", "action": "open_croma_action"}
            ]

        elif intent == "search_croma":
            q = params.get("query", "electronics")
            steps = [
                {"name": "Search Products", "desc": f"Search Croma for '{q}'", "action": "search_croma_action"}
            ]

        elif intent == "open_first_result":
            idx = params.get("index", 1)
            steps = [
                {"name": "Open Product Result", "desc": f"Open result #{idx} on page", "action": "open_first_result_action"}
            ]

        elif intent == "find_price":
            steps = [
                {"name": "Inspect Page Pricing", "desc": "Extract product price from current page", "action": "find_price_action"}
            ]

        elif intent == "open_settings":
            steps = [
                {"name": "Open Windows Settings", "desc": "Launch Windows system settings", "action": "open_settings_action"}
            ]

        elif intent == "open_bluetooth":
            steps = [
                {"name": "Open Bluetooth", "desc": "Navigate to Bluetooth settings", "action": "open_bluetooth_action"}
            ]

        elif intent == "open_display":
            steps = [
                {"name": "Open Display Settings", "desc": "Navigate to Display settings", "action": "open_display_action"}
            ]

        elif intent == "open_wifi":
            steps = [
                {"name": "Open Wi-Fi Settings", "desc": "Navigate to Wi-Fi settings", "action": "open_wifi_action"}
            ]

        elif intent == "minimize_window":
            steps = [
                {"name": "Minimize Window", "desc": "Minimize foreground window", "action": "minimize_window_action"}
            ]

        elif intent == "maximize_window":
            steps = [
                {"name": "Maximize Window", "desc": "Maximize foreground window", "action": "maximize_window_action"}
            ]

        elif intent == "restore_window":
            steps = [
                {"name": "Restore Window", "desc": "Restore foreground window size", "action": "restore_window_action"}
            ]

        elif intent == "switch_application":
            app = params.get("app_name", "app")
            steps = [
                {"name": "Switch Application", "desc": f"Bring '{app}' to foreground", "action": "switch_app_action"}
            ]

        elif intent == "volume_control":
            dirn = params.get("direction", "up")
            steps = [
                {"name": "Adjust Volume", "desc": f"Adjust system volume: {dirn}", "action": "volume_action"}
            ]

        elif intent == "document_action":
            act = params.get("action", "save")
            steps = [
                {"name": "Document Action", "desc": f"Perform {act} on active document", "action": "doc_action"}
            ]

        elif intent == "continue_previous_task":
            steps = [
                {"name": "Locate Previous Task", "desc": "Query active queue or last task in database", "action": "continue_task"}
            ]

        elif intent == "show_command_history":
            steps = [
                {"name": "Fetch Command History", "desc": "Query SQLite for latest 20 commands", "action": "fetch_history_20"}
            ]

        elif intent == "get_command_before":
            steps = [
                {"name": "Query Prior Command", "desc": f"Search history for command before '{params.get('marker', '')}'", "action": "fetch_command_before"}
            ]

        elif intent == "register_face_admin":
            steps = [
                {"name": "Biometric Face Enrollment", "desc": "Capture facial embeddings and register Admin role", "action": "enroll_admin_face"}
            ]

        elif intent == "face_recognition_status":
            steps = [
                {"name": "Biometric Authentication", "desc": "Verify facial identity against enrolled database", "action": "check_face_status"}
            ]

        elif intent == "screen_awareness":
            steps = [
                {"name": "Detect Foreground Window", "desc": "Identify active process and window title", "action": "detect_window"},
                {"name": "Analyze Screen Content", "desc": "Capture display and generate spoken summary", "action": "analyze_screen"}
            ]

        elif intent == "explain_terminal_error":
            steps = [
                {"name": "Inspect Terminal Workspace", "desc": "Capture error traceback from active window", "action": "diagnose_terminal_error"}
            ]

        elif intent == "explain_document":
            steps = [
                {"name": "Read Active Document", "desc": "Extract text from Word or PDF file and synthesize", "action": "read_and_explain_document"}
            ]

        elif intent == "get_last_command":
            steps = [
                {"name": "Query Task History", "desc": "Fetch last completed command from SQLite", "action": "fetch_last_task"}
            ]

        elif intent == "open_last_artifact":
            steps = [
                {"name": "Locate Artifact", "desc": "Identify active Word report or software project", "action": "locate_artifact"},
                {"name": "Display in Foreground", "desc": "Visibly open target in Microsoft Word, Chrome, or VS Code", "action": "display_artifact"}
            ]

        elif intent == "open_app":
            app = params.get("app_name", "app")
            steps = [
                {"name": "Verify Executable", "desc": f"Locate binary path for '{app}' on Windows", "action": "verify_path"},
                {"name": "Launch Process", "desc": f"Start '{app}' via Windows process manager", "action": "launch_app"},
                {"name": "Confirm Window", "desc": f"Verify window activation and foreground visibility", "action": "verify_window"}
            ]

        elif intent == "close_app":
            app = params.get("app_name", "app")
            steps = [
                {"name": "Scan Processes", "desc": f"Identify running instances of '{app}'", "action": "scan_proc"},
                {"name": "Terminate Process", "desc": f"Send clean termination signal to '{app}'", "action": "terminate_proc"}
            ]

        elif intent in ("search_youtube", "play_youtube_query"):
            q = params.get("query", "")
            steps = [
                {"name": "Prepare Search URL", "desc": f"Encode YouTube query: '{q}'", "action": "encode_url"},
                {"name": "Launch Browser", "desc": "Open visible Google Chrome / Edge window in foreground", "action": "open_browser"},
                {"name": "Render Results", "desc": "Navigate to YouTube and play video", "action": "render_yt"}
            ]

        elif intent == "press_nth_item":
            idx = params.get("index", 1)
            kind = params.get("kind", "auto")
            steps = [
                {"name": f"Open #{idx} {kind}", "desc": f"Open and activate #{idx} {kind} in Chrome", "action": "press_nth"}
            ]

        elif intent == "self_presentation":
            steps = [
                {"name": "Present ARA", "desc": "Introduce ARA capabilities and identity", "action": "present_self"}
            ]

        elif intent in ("observe_fingers", "observe_activity", "take_photo", "set_timer", "remember_fact", "recall_memories", "read_clipboard", "media_track", "network_status"):
            steps = [
                {"name": "Execute Action", "desc": intent_data.get("explanation", "Execute command"), "action": intent}
            ]

        elif intent == "open_website":
            url = params.get("url", "https://google.com")
            name = params.get("name", url)
            steps = [
                {"name": "Resolve Target", "desc": f"Prepare navigation to {name}", "action": "resolve_url"},
                {"name": "Open in Browser", "desc": f"Open {url} and bring browser to foreground", "action": "navigate_url"}
            ]

        elif intent == "search_web":
            sq = params.get("query", "")
            steps = [
                {"name": "Launch Search", "desc": f"Search Google for '{sq}' in visible browser", "action": "perform_search"}
            ]

        elif intent == "read_webpage":
            steps = [
                {"name": "Detect Active Tab", "desc": "Inspect foremost browser tab URL using UI Automation", "action": "inspect_tab"},
                {"name": "Extract Clean Article", "desc": "Fetch HTML and parse main content without ads or nav", "action": "extract_web"},
                {"name": "Synthesize AI Summary", "desc": "Generate concise spoken summary for voice playback", "action": "summarize_web"}
            ]

        elif intent == "research_and_report":
            topic = params.get("topic", "Technology")
            steps = [
                {"name": "Query Knowledge Sources", "desc": f"Search authoritative sources for '{topic}'", "action": "fetch_research"},
                {"name": "Synthesize Findings", "desc": "Extract statistics, key insights, and citations", "action": "synthesize"},
                {"name": "Format Word Document", "desc": "Construct styled .docx with headings and tables", "action": "generate_docx"},
                {"name": "Open Document", "desc": "Launch Microsoft Word or default editor to show report", "action": "open_docx"}
            ]

        elif intent == "edit_document":
            steps = [
                {"name": "Locate Target Document", "desc": "Inspect recently created Word file", "action": "find_doc"},
                {"name": "Modify Heading Style", "desc": f"Update heading #{params.get('heading_index', 1)} to {params.get('new_color', 'blue')}", "action": "apply_edit"},
                {"name": "Save & Re-open", "desc": "Persist changes and display updated document in Word", "action": "save_doc"}
            ]

        elif intent == "universal_build_project":
            prompt = params.get("prompt", "project")
            steps = [
                {"name": "Create Folder & Plan", "desc": f"Architect '{prompt}' and write PLAN.md blueprint", "action": "plan_structure"},
                {"name": "Generate Sub-Files & Code", "desc": "Create all source sub-files, tests, and requirements.txt", "action": "generate_code"},
                {"name": "Install Requirements", "desc": "Check and pip-install any needed third-party packages", "action": "install_deps"},
                {"name": "Debug & Syntax Check", "desc": "Compile, inspect, and auto-debug project code", "action": "verify_code"},
                {"name": "Run Test Suite", "desc": "Confirm automated unit and validation test results", "action": "run_tests"},
                {"name": "Open in VS Code", "desc": "Open generated project workspace visibly in Visual Studio Code", "action": "open_vscode"},
                {"name": "Launch Live Application", "desc": "Run application visibly in Chrome browser or desktop window", "action": "launch_app"}
            ]

        elif intent == "project_followup_action":
            act_cmd = params.get("action_command", "update project")
            steps = [
                {"name": "Locate Active Project", "desc": "Detect active software workspace from session context", "action": "locate_active_proj"},
                {"name": "Apply Modification", "desc": f"Execute follow-up change: '{act_cmd}'", "action": "apply_project_change"},
                {"name": "Verify & Refresh", "desc": "Re-verify source files and bring updated application to front", "action": "refresh_project_display"}
            ]

        elif intent == "create_word_report":
            topic = params.get("topic", "Technology")
            steps = [
                {"name": "Research Topic Structure", "desc": f"Synthesize 9-part executive report outline for '{topic}'", "action": "research_topic"},
                {"name": "Generate Word Document", "desc": "Author comprehensive DOCX with styled headings, callouts, and empirical tables", "action": "generate_docx"},
                {"name": "Launch Microsoft Word", "desc": "Open document visibly in Microsoft Word (WINWORD.EXE) on Windows desktop", "action": "open_word"}
            ]

        elif intent == "word_edit_action":
            subact = params.get("subaction", "edit")
            steps = [
                {"name": "Connect Word Document", "desc": "Attach to active Microsoft Word instance via Windows COM", "action": "attach_word"},
                {"name": "Execute Live Voice Edit", "desc": f"Apply live formatting/content operation: '{subact}'", "action": "execute_word_edit"},
                {"name": "Verify & Save Document", "desc": "Ensure Word document reflects changes in real time", "action": "confirm_word_edit"}
            ]

        elif intent == "vscode_build_project":
            pname = params.get("project_name", "calculator")
            steps = [
                {"name": "Architect Project", "desc": f"Define file layout and dependencies for '{pname}'", "action": "plan_structure"},
                {"name": "Generate Source Code", "desc": "Write app.py (Tkinter GUI) and unit test suite", "action": "write_code"},
                {"name": "Inspect & Lint", "desc": "Perform static syntax verification", "action": "lint_code"},
                {"name": "Run Test Suite", "desc": "Execute unit tests and capture terminal output", "action": "run_tests"},
                {"name": "Open VS Code", "desc": "Launch project directory in Visual Studio Code", "action": "open_vscode"},
                {"name": "Execute Application", "desc": "Start live calculator application process in foreground", "action": "launch_app_proc"}
            ]

        elif intent == "vscode_open_existing":
            steps = [
                {"name": "Locate Project", "desc": "Find existing project workspace directory", "action": "find_existing_proj"},
                {"name": "Open in VS Code", "desc": "Bring Visual Studio Code to foreground", "action": "open_existing_vscode"}
            ]

        elif intent == "debug_project":
            steps = [
                {"name": "Scan Files", "desc": "Locate source files in active project", "action": "scan_files"},
                {"name": "Analyze Traceback", "desc": "Identify line number and syntax error cause", "action": "analyze_error"},
                {"name": "Apply Patch", "desc": "Modify source file with corrected code", "action": "patch_file"},
                {"name": "Verify Fix", "desc": "Re-run syntax inspection and unit tests", "action": "verify_patch"}
            ]

        elif intent == "check_install_software":
            soft = params.get("software", "software")
            steps = [
                {"name": "Inspect System PATH", "desc": f"Check if '{soft}' is installed and functional", "action": "check_existing"},
                {"name": "Prepare Setup Plan", "desc": f"Formulate official winget installation workflow for '{soft}'", "action": "prepare_install"},
                {"name": "User Authorization", "desc": "Await human approval for system modification", "action": "await_auth"}
            ]

        elif intent == "draft_email":
            steps = [
                {"name": "Prepare Email Fields", "desc": f"Format recipient, subject, and body for {params.get('recipient')}", "action": "format_email"},
                {"name": "Open Web Compose", "desc": "Launch visible Gmail compose window", "action": "open_compose"},
                {"name": "Human Approval", "desc": "Require explicit confirmation before dispatching", "action": "await_approval"}
            ]

        elif intent == "get_weather":
            steps = [
                {"name": "Fetch Meteorological Data", "desc": "Query live temperature and humidity metrics", "action": "fetch_weather"},
                {"name": "Update HUD", "desc": "Refresh weather card on dashboard", "action": "update_hud"}
            ]

        elif intent == "get_news":
            steps = [
                {"name": "Fetch Live RSS Feeds", "desc": "Collect technology and world headlines", "action": "fetch_news"},
                {"name": "Update News Feed", "desc": "Refresh news card on dashboard", "action": "update_hud_news"}
            ]

        elif intent == "take_screenshot":
            steps = [
                {"name": "Capture Display", "desc": "Capture desktop screen via PyAutoGUI", "action": "capture_screen"},
                {"name": "Save File", "desc": "Save PNG image to ARA output directory", "action": "save_screenshot"}
            ]

        elif intent == "lock_screen":
            steps = [
                {"name": "Lock Workstation", "desc": "Call Windows user32 LockWorkStation API", "action": "call_lock"}
            ]

        else: # Conversational or system
            steps = [
                {"name": "Process Query", "desc": explanation, "action": "process_general"}
            ]

        return {
            "task_id": task_id,
            "raw_command": raw_command,
            "intent": intent,
            "parameters": params,
            "explanation": explanation,
            "requires_approval": requires_approval,
            "steps": steps
        }

task_planner = TaskPlanner()
