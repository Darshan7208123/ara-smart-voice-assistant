"""
ARA Web HUD Server
Runs the futuristic ARA dashboard directly in Google Chrome / Microsoft Edge.
Provides REST endpoints for full Windows computer control from the browser,
automatic laptop webcam activation with real-time colored bounding boxes (Gold ADMIN / Green USER / Red GUEST),
MJPEG video streaming, continuous background voice listener, screen awareness,
multitasking task controls, and multi-user persistent memory.
"""

import os
import re
import sys
import threading
import time
import uuid
import webbrowser
from typing import Dict, Any, Optional, List, Tuple
from flask import Flask, render_template, jsonify, request, Response, send_from_directory

# Ensure ARA root in path
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
if CURRENT_DIR not in sys.path:
    sys.path.insert(0, CURRENT_DIR)

from config.settings import DEFAULT_CITY, OUTPUT_DIR, get_chrome_path, get_edge_path
from storage.database import Database
from core.permissions import security_manager
from core.memory import memory_manager
from core.intent_router import intent_router
from core.task_planner import task_planner
from core.task_manager import task_manager
from core.progress_bus import progress_bus
from core.background_voice_service import background_voice_service
from tools.camera_service import camera_service
from tools.face_recognizer import face_recognizer
from tools.screen_agent import screen_agent
from tools.system_monitor import system_monitor
from tools.weather_agent import weather_agent
from tools.news_agent import news_agent
from tools.browser_control import browser_control
from tools.gemini_agent import is_available as is_gemini_available
from tools.window_manager import activate_application_window
from tools.audio_engine import audio_engine
from tools.startup_manager import startup_manager
from tray_app import tray_app
from core.logger import ara_logger

app = Flask(__name__, template_folder=os.path.join(CURRENT_DIR, "web", "templates"))
db = Database()

COMM_EVENTS = []
_comm_lock = threading.Lock()
_cmd_dedup_lock = threading.Lock()
_recent_cmd_record = {"cmd": "", "words": set(), "time": 0.0, "source": ""}
_hud_state = {"visible": False, "mic_active": False, "ts": 0.0}


def _is_hud_visible() -> bool:
    return bool(_hud_state["visible"] and (time.time() - _hud_state["ts"]) < 7.0)


def _should_dedup_command(raw_cmd: str, source: str) -> bool:
    """Prevent Chrome Web Speech + BackgroundVoiceService from double-executing similar transcripts."""
    norm = re.sub(r'[^a-z0-9\s]', '', (raw_cmd or "").lower()).strip()
    if not norm:
        return False
    words = set(norm.split())
    now = time.time()
    with _cmd_dedup_lock:
        last_norm = _recent_cmd_record["cmd"]
        last_words = _recent_cmd_record["words"]
        last_t = _recent_cmd_record["time"]
        if (now - last_t) < 5.0 and last_norm:
            if norm == last_norm or norm in last_norm or last_norm in norm:
                return True
            if words and last_words:
                overlap = len(words & last_words) / max(1, len(words | last_words))
                if overlap >= 0.6:
                    return True
        _recent_cmd_record["cmd"] = norm
        _recent_cmd_record["words"] = words
        _recent_cmd_record["time"] = now
        _recent_cmd_record["source"] = source
        return False


def _speaker_label() -> str:
    cur_name = (security_manager.current_name or "Darshan").strip()
    cur_role = (security_manager.current_role or "ADMIN").upper()
    if cur_role == "ADMIN":
        return f"{cur_name}, Admin"
    if cur_role == "USER" and cur_name.lower() not in ("guest", "unknown person", "unknown"):
        return cur_name
    return ""


def _personalize_and_shorten(raw_reply: str, intent: str = "", params: Optional[Dict[str, Any]] = None) -> Tuple[str, str]:
    """
    Returns (display_text, short_sweet_spoken_text).
    Keeps spoken responses short & sweet and addresses Admin/Users by name
    (e.g., 'Yes Darshan, Admin, I'll open it now.').
    """
    display = raw_reply or "Done."
    is_html = "<div" in display or "<button" in display
    params = params or {}

    who = _speaker_label()
    # Strip hud-card-title and action buttons when building clean natural speech
    plain_src = re.sub(r'<div class="hud-card-title">.*?</div>', ' ', display, flags=re.DOTALL)
    plain_src = re.sub(r'<div class="hud-card-actions">.*?</div>', ' ', plain_src, flags=re.DOTALL)
    plain = re.sub(r'<[^>]+>', ' ', plain_src)
    plain = re.sub(r'\s+', ' ', plain).strip()

    # Keep action confirmations ultra-short and natural ("Yes [Name], I'll open [X] now.")
    if intent in ("open_app", "open_website", "open_settings", "open_bluetooth", "open_display", "open_wifi", "open_whatsapp", "open_whatsapp_chat", "open_croma", "open_last_artifact"):
        tgt = (params.get("raw_target") or params.get("name") or params.get("app_name") or params.get("recipient") or "it").strip()
        if intent == "open_bluetooth":
            tgt = "Bluetooth settings"
        elif intent == "open_display":
            tgt = "Display settings"
        elif intent == "open_wifi":
            tgt = "Wi-Fi settings"
        elif intent == "open_settings":
            tgt = "Settings"
        elif intent == "open_whatsapp":
            tgt = "WhatsApp"
        elif intent == "open_last_artifact":
            tgt = "it"
        spoken = f"Yes {who}, I'll open {tgt} now." if who else f"Yes, I'll open {tgt} now."
        return display, spoken

    if intent in ("play_youtube_query", "play_nth_youtube"):
        spoken = f"Yes {who}, I'll play it now." if who else "Yes, playing it now."
        return display, spoken

    if intent in ("search_youtube", "search_web", "search_croma"):
        spoken = f"Yes {who}, I'll search that now." if who else "Yes, searching now."
        return display, spoken

    if intent in ("press_nth_item", "open_first_result"):
        idx = params.get("index", 1)
        spoken = f"Yes {who}, opening number {idx} now." if who else f"Yes, opening number {idx} now."
        return display, spoken

    if intent == "universal_build_project":
        spoken = f"Yes {who}, your project is ready." if who else "Yes, your project is ready."
        return display, spoken

    if intent in ("create_word_report", "research_and_report"):
        spoken = f"Yes {who}, your report is open in Word." if who else "Yes, your report is open in Word."
        return display, spoken

    if intent == "word_edit_action":
        sub = params.get("subaction", "")
        action_word = "graph added" if sub == "insert_graph" else "updated it"
        spoken = f"Yes {who}, {action_word}." if who else f"Yes, {action_word}."
        return display, spoken

    # Concise factual / observation / conversation replies (keep <= 145 chars except self_presentation)
    if intent != "self_presentation":
        sents = re.split(r'(?<=[.!?])\s+', plain)
        short = " ".join(sents[:2]).strip()
        if len(short) > 145:
            short = short[:142].rsplit(" ", 1)[0].rstrip(",;:") + "."
        spoken = short or plain
    else:
        spoken = plain

    if who:
        cur_first = (security_manager.current_name or "Darshan").strip().lower()
        if cur_first not in spoken.lower():
            spoken = f"Yes {who}, {spoken[0].lower() + spoken[1:] if len(spoken) > 1 else spoken}"
            if not is_html and cur_first not in display.lower():
                display = f"{who}: {display}"

    return display, spoken


def _speak_route(spoken_text: str, force_hud_visible: Optional[bool] = None) -> bool:
    """
    Speaks every short & sweet reply reliably via Windows COM SAPI.SpVoice
    (audible both when HUD is open and when running in background / minimized).
    Falls back to Chrome Web Speech only if SAPI is unavailable.
    """
    if not spoken_text or not spoken_text.strip():
        return False
    if background_voice_service.tts._engine is not None:
        background_voice_service.tts.speak(spoken_text.strip())
        return False
    return True


def _speak_async(spoken_text: str):
    """Speak via SAPI5 immediately when running in background."""
    if spoken_text and spoken_text.strip():
        background_voice_service.tts.speak(spoken_text.strip())


def add_comm_event(sender: str, text: str, extra: Dict[str, Any] = None):
    """Stores communication messages for live real-time HUD synchronization."""
    with _comm_lock:
        payload_extra = dict(extra or {})
        payload_extra.setdefault("speak_in_browser", _is_hud_visible())
        evt = {
            "id": str(uuid.uuid4()),
            "sender": sender,
            "text": text,
            "time": time.time(),
            "extra": payload_extra
        }
        COMM_EVENTS.append(evt)
        if len(COMM_EVENTS) > 200:
            COMM_EVENTS.pop(0)
        return evt

# Subscribe live progress bus so every build/report/edit/graph step streams live to Chrome HUD
progress_bus.subscribe(lambda sender, text, extra: add_comm_event(sender, text, extra))

def handle_background_voice_command(raw_cmd: str, on_finish=None):
    """
    Dispatcher callback invoked by continuous background voice listener
    when a spoken command is detected, even when the browser is minimized
    or another application is full screen.
    """
    task_id = "voice_task"
    try:
        if _should_dedup_command(raw_cmd, "background_mic"):
            ara_logger.info(f"Deduped background voice echo: '{raw_cmd}'")
            if on_finish:
                on_finish(task_id, True, "")
            return

        ara_logger.info(f"Background voice dispatcher executing: '{raw_cmd}'")
        add_comm_event("USER", raw_cmd, {"source": "voice"})
        intent_data = intent_router.parse_command(raw_cmd)
        intent = intent_data.get("intent", "conversational")
        params = intent_data.get("parameters", {})
        explanation = intent_data.get("explanation", "")

        # Role & permission check
        allowed, req_app, reason = security_manager.check_permission(intent, {"command": raw_cmd, **params})
        if not allowed:
            msg, spoken = _personalize_and_shorten(f"Security restriction: {reason}", intent, params)
            ara_logger.warning(msg)
            spk_browser = _speak_route(spoken)
            add_comm_event("ARA", msg, {"status": "denied", "spoken": spoken, "speak_in_browser": spk_browser})
            if on_finish:
                on_finish(task_id, False, msg)
            return

        # Announce long background tasks immediately so ARA talks even while working
        if intent in ("universal_build_project", "create_word_report", "research_and_report"):
            who = _speaker_label()
            start_spk = f"Yes {who}, building it now." if (who and intent == "universal_build_project") else (f"Yes {who}, creating your report now." if who else "Yes, starting now.")
            _speak_async(start_spk)

        # Plan task
        plan = task_planner.plan_task(intent_data, raw_cmd)
        task_id = task_manager.register_task(plan)
        task_manager.current_task = plan

        cur_u = db.get_user_by_name(security_manager.current_name)
        cur_uid = cur_u["user_id"] if cur_u else "user_darshan"

        steps = plan.get("steps", [])
        final_msg = ""
        for idx, step in enumerate(steps):
            action = step["action"]
            ok, res_detail = task_manager._execute_step_action(intent, action, params, idx, len(steps))
            if not ok:
                db.record_task(task_id, raw_cmd, intent, "FAILED", user_id=cur_uid)
                fail_msg, fail_spoken = _personalize_and_shorten(f"Command failed: {res_detail}", intent, params)
                spk_browser = _speak_route(fail_spoken)
                add_comm_event("ARA", fail_msg, {"status": "failed", "spoken": fail_spoken, "speak_in_browser": spk_browser})
                if on_finish:
                    on_finish(task_id, False, res_detail)
                return
            final_msg = res_detail

        db.record_task(task_id, raw_cmd, intent, "COMPLETED", user_id=cur_uid)
        raw_reply = final_msg or explanation
        reply, spoken = _personalize_and_shorten(raw_reply, intent, params)
        spk_browser = _speak_route(spoken)
        add_comm_event("ARA", reply, {"status": "completed", "spoken": spoken, "speak_in_browser": spk_browser})

        if on_finish:
            on_finish(task_id, True, reply)

    except Exception as e:
        ara_logger.error(f"Error handling background voice command '{raw_cmd}': {e}", exc_info=True)
        err_msg, err_spoken = _personalize_and_shorten(f"Error executing command: {e}")
        add_comm_event("ARA", err_msg, {"status": "error", "spoken": err_spoken})
        _speak_async(err_spoken)
        if on_finish:
            on_finish(task_id, False, str(e))

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/api/user_info")
def api_user_info():
    """Returns stored user preferences, role, detected camera presence, and AI provider status."""
    name = security_manager.current_name or "Darshan"
    voice_st = background_voice_service.get_status()
    cam_st = camera_service.get_status()
    return jsonify({
        "name": name,
        "role": security_manager.current_role,
        "current_user": security_manager.current_user,
        "has_custom_name": bool(name),
        "ai_engine": "ACTIVE (GEMINI)" if is_gemini_available() else "ACTIVE (LOCAL)",
        "voice_state": voice_st.get("state", "BACKGROUND_LISTENING"),
        "camera_status": cam_st,
        "face_profiles": face_recognizer.get_enrolled_profiles(),
        "users_count": len(db.get_all_users())
    })

# ==========================================
# CAMERA & BIOMETRIC VIDEO STREAMING
# ==========================================

@app.route("/api/camera/stream")
def api_camera_stream():
    """Live MJPEG video stream with real-time colored bounding boxes."""
    return Response(
        camera_service.generate_mjpeg(),
        mimetype='multipart/x-mixed-replace; boundary=frame'
    )

@app.route("/api/camera/status")
def api_camera_status():
    """Returns real-time webcam telemetry, FPS, and detected people list."""
    return jsonify(camera_service.get_status())

@app.route("/api/camera/retry", methods=["POST"])
def api_camera_retry():
    """Retry opening camera device if disconnected."""
    ok = camera_service.retry()
    return jsonify({"success": ok, "status": camera_service.get_status()})

@app.route("/api/voice_status")
@app.route("/api/voice/status")
def api_voice_status():
    """Returns real-time background voice listener status and state."""
    return jsonify(background_voice_service.get_status())

@app.route("/api/voice/mode", methods=["POST"])
def api_voice_mode():
    """Controls the background voice listener lifecycle mode."""
    data = request.get_json(silent=True) or {}
    mode = data.get("mode", "").lower()
    if mode == "command":
        background_voice_service.enter_command_mode()
    elif mode == "sleep":
        background_voice_service.enter_sleep_mode()
    elif mode == "background":
        background_voice_service.exit_command_mode()
    return jsonify(background_voice_service.get_status())

@app.route("/api/context")
def api_context():
    """Returns real-time application context (foreground app, website, chat recipient, etc.)."""
    from tools.context_engine import context_engine
    return jsonify(context_engine.get_context_summary())

@app.route("/api/face/status")
def api_face_status():
    """Performs live camera face scan and updates active session permissions."""
    res = face_recognizer.recognize_current_face()
    if res.get("name") and res.get("role"):
        security_manager.set_current_user(res["name"], res["role"])
    return jsonify(res)

@app.route("/api/face/enroll", methods=["POST"])
def api_face_enroll():
    """Enrolls a face profile with role."""
    data = request.get_json(silent=True) or {}
    name = data.get("name", "User")
    role = data.get("role", "USER")
    ok, msg = face_recognizer.enroll_face(name=name, role=role)
    if ok:
        db.get_or_create_user(name=name, role=role)
    return jsonify({"success": ok, "message": msg})

@app.route("/api/face/verify_pin", methods=["POST"])
def api_face_verify_pin():
    """Fallback PIN authentication when camera is unavailable or face not recognized."""
    data = request.get_json(silent=True) or {}
    pin = data.get("pin", "")
    ok, msg = face_recognizer.verify_pin(pin)
    if ok:
        security_manager.set_current_user("Darshan", "ADMIN")
    return jsonify({"success": ok, "message": msg, "role": security_manager.current_role})

@app.route("/api/users")
def api_users():
    """List all registered users from database."""
    return jsonify(db.get_all_users())

@app.route("/api/users/register_photos", methods=["POST"])
def api_users_register_photos():
    """
    Register or log in a new USER (with 3 photos + name) OR update ADMIN (Darshan) with 3 photos.
    Accepts multipart/form-data: 'name', optional 'mode' ('user'|'admin_update'), and up to 3 image files ('photos').
    """
    try:
        name = (request.form.get("name") or "").strip()
        mode = (request.form.get("mode") or "user").strip().lower()
        files = request.files.getlist("photos")

        if mode == "admin_update":
            name = "Darshan"
            role = "ADMIN"
        else:
            if not name:
                return jsonify({"success": False, "message": "Please enter a user name."}), 400
            role = "ADMIN" if name.lower() == "darshan" else "USER"

        img_bytes = [f.read() for f in files if f and f.filename]
        if not img_bytes:
            return jsonify({"success": False, "message": "Please upload or capture 3 face photos."}), 400

        ok, msg = face_recognizer.enroll_from_images(name=name, image_bytes_list=img_bytes[:5], role=role)
        if ok:
            _, spoken = _personalize_and_shorten(msg)
            _speak_async(spoken)
        return jsonify({
            "success": ok,
            "message": msg,
            "name": name.title(),
            "role": role,
        }), (200 if ok else 400)
    except Exception as e:
        ara_logger.error(f"Photo registration error: {e}", exc_info=True)
        return jsonify({"success": False, "message": f"Registration error: {e}"}), 500

@app.route("/api/users/<user_id>", methods=["DELETE"])
def api_delete_user(user_id):
    """Remove a non-admin user profile."""
    ok = db.delete_user(user_id)
    try:
        camera_service.last_enrolled_profiles_check = 0.0
        camera_service.cached_profiles = []
    except Exception:
        pass
    return jsonify({"success": ok, "message": "User removed." if ok else "Cannot delete primary Admin user."})

@app.route("/api/users/change_name", methods=["POST"])
def api_user_change_name():
    """Correct or update saved user name."""
    data = request.get_json(silent=True) or {}
    old_name = data.get("old_name")
    new_name = data.get("new_name", "").strip()
    if not new_name:
        return jsonify({"success": False, "message": "No new name provided."}), 400
    
    target = old_name or security_manager.current_name
    u = db.get_user_by_name(target)
    if u:
        db.update_user_name(u["user_id"], new_name)
        security_manager.set_current_user(new_name, u["role"])
        return jsonify({"success": True, "message": f"Updated name to {new_name}."})
    return jsonify({"success": False, "message": f"User '{target}' not found."}), 404

@app.route("/api/screen/inspect")
def api_screen_inspect():
    """Performs screen awareness analysis using Gemini Vision."""
    ok, summary = screen_agent.read_screen_content()
    return jsonify({"success": ok, "summary": summary})

@app.route("/api/metrics")
def api_metrics():
    try:
        metrics = system_monitor.get_metrics()
        return jsonify(metrics)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/weather")
def api_weather():
    city = request.args.get("city", DEFAULT_CITY)
    ok, data = weather_agent.get_weather(city)
    return jsonify(data)

@app.route("/api/news")
def api_news():
    news = news_agent.fetch_latest_news(4)
    return jsonify(news)

@app.route("/api/tasks")
def api_tasks():
    """Returns recent commands filtered by user (defaulting to current user)."""
    uid = request.args.get("user_id")
    if not uid:
        cur_u = db.get_user_by_name(security_manager.current_name)
        uid = cur_u["user_id"] if cur_u else "user_darshan"
    tasks = db.get_user_commands(uid, limit=20)
    if not tasks:
        # Fallback to general history
        tasks = db.get_recent_tasks(20)
    return jsonify(tasks)

@app.route("/api/tasks/active")
def api_tasks_active():
    """Returns currently active multitasking tasks."""
    return jsonify(task_manager.get_active_tasks())

@app.route("/api/tasks/<task_id>/pause", methods=["POST"])
def api_task_pause(task_id):
    ok = task_manager.pause_task(task_id)
    return jsonify({"success": ok, "task_id": task_id, "status": "PAUSED" if ok else "NOT_FOUND"})

@app.route("/api/tasks/<task_id>/resume", methods=["POST"])
def api_task_resume(task_id):
    ok = task_manager.resume_task(task_id)
    return jsonify({"success": ok, "task_id": task_id, "status": "RUNNING" if ok else "NOT_FOUND"})

@app.route("/api/tasks/<task_id>/cancel", methods=["POST"])
def api_task_cancel(task_id):
    ok = task_manager.cancel_task(task_id)
    return jsonify({"success": ok, "task_id": task_id, "status": "CANCELLED" if ok else "NOT_FOUND"})

@app.route("/api/memory")
def api_memory():
    """Returns persistent personal memories and command count for active user."""
    cur_u = db.get_user_by_name(security_manager.current_name)
    uid = cur_u["user_id"] if cur_u else "user_darshan"
    return jsonify({
        "current_user": security_manager.current_name,
        "user_id": uid,
        "role": security_manager.current_role,
        "memories": db.get_user_memories(uid),
        "recent_commands": db.get_user_commands(uid, 20),
        "total_commands_retained": len(db.get_user_commands(uid, 20))
    })

@app.route("/api/hud_heartbeat", methods=["POST"])
def api_hud_heartbeat():
    """Tracks whether Chrome HUD is currently visible & microphone active."""
    data = request.get_json(silent=True) or {}
    vis = bool(data.get("visible", True))
    mic = bool(data.get("mic_active", False))
    _hud_state["visible"] = vis
    _hud_state["mic_active"] = mic
    _hud_state["ts"] = time.time()
    if vis and mic:
        background_voice_service.suppress_while_hud_mic_active(5.0)
    else:
        background_voice_service.suppress_while_hud_mic_active(0.0)
    return jsonify({"ok": True})


@app.route("/api/execute", methods=["POST"])
def api_execute():
    try:
        data = request.get_json(silent=True) or {}
        raw_cmd = data.get("command", "").strip()
        if not raw_cmd:
            return jsonify({
                "success": False,
                "status": "failed",
                "message": "No command provided.",
                "error_code": "EMPTY_COMMAND"
            }), 400

        hud_vis_flag = data.get("hud_visible")
        if hud_vis_flag is not None:
            _hud_state["visible"] = bool(hud_vis_flag)
            _hud_state["ts"] = time.time()

        ara_logger.info(f"Web HUD received command: '{raw_cmd}'")
        is_voice = bool(data.get("from_voice", False))
        if is_voice:
            background_voice_service.suppress_while_hud_mic_active(5.0)
        if _should_dedup_command(raw_cmd, "hud_voice" if is_voice else "hud_text"):
            return jsonify({
                "success": True,
                "status": "deduped",
                "message": "",
                "spoken_text": "",
                "speak_in_browser": False,
                "deduped": True,
            }), 200

        # Parse intent
        intent_data = intent_router.parse_command(raw_cmd)
        intent = intent_data.get("intent", "conversational")
        params = intent_data.get("parameters", {})
        explanation = intent_data.get("explanation", "Processing request.")

        # Security check
        allowed, req_app, reason = security_manager.check_permission(intent, {"command": raw_cmd, **params})
        if not allowed:
            disp, spk = _personalize_and_shorten(f"Security Alert: {reason}", intent, params)
            spk_browser = _speak_route(spk, force_hud_visible=hud_vis_flag)
            return jsonify({
                "success": False,
                "status": "failed",
                "message": disp,
                "spoken_text": spk,
                "speak_in_browser": spk_browser,
                "error_code": "PERMISSION_DENIED"
            }), 200

        # Announce start immediately for long build/report tasks (via SAPI5 async so user hears while it works)
        if intent in ("universal_build_project", "create_word_report", "research_and_report"):
            who = _speaker_label()
            start_spk = f"Yes {who}, building it now." if (who and intent == "universal_build_project") else (f"Yes {who}, creating your report now." if who else "Yes, starting now.")
            _speak_async(start_spk)

        # Plan task
        plan = task_planner.plan_task(intent_data, raw_cmd)
        steps = plan.get("steps", [])

        # Register in task_manager for multitasking tracking
        task_id = task_manager.register_task(plan)
        task_manager.current_task = plan

        cur_u = db.get_user_by_name(security_manager.current_name)
        cur_uid = cur_u["user_id"] if cur_u else "user_darshan"

        results = []
        final_msg = ""
        for idx, step in enumerate(steps):
            action = step["action"]
            ok, res_detail = task_manager._execute_step_action(intent, action, params, idx, len(steps))
            results.append({"step": step["name"], "success": ok, "detail": res_detail})
            if not ok:
                db.record_task(task_id, raw_cmd, intent, "FAILED", user_id=cur_uid)
                with task_manager._lock:
                    if task_id in task_manager.active_tasks:
                        task_manager.active_tasks[task_id]["status"] = "FAILED"
                        task_manager.active_tasks[task_id]["error"] = res_detail
                disp_f, spk_f = _personalize_and_shorten(f"Failed: {res_detail}", intent, params)
                spk_browser = _speak_route(spk_f, force_hud_visible=hud_vis_flag)
                return jsonify({
                    "success": False,
                    "status": "failed",
                    "task_id": task_id,
                    "message": disp_f,
                    "spoken_text": spk_f,
                    "speak_in_browser": spk_browser,
                    "error_code": "STEP_EXECUTION_FAILED",
                    "steps": results
                }), 200
            final_msg = res_detail

        # Record completed task under current user_id
        db.record_task(task_id, raw_cmd, intent, "COMPLETED", user_id=cur_uid)
        with task_manager._lock:
            if task_id in task_manager.active_tasks:
                task_manager.active_tasks[task_id]["status"] = "COMPLETED"
                task_manager.active_tasks[task_id]["progress"] = 100
                task_manager.active_tasks[task_id]["result"] = final_msg

        # Personalized, short & sweet response + dual-path guaranteed speech output
        display_msg, spoken_response = _personalize_and_shorten(final_msg or explanation, intent, params)
        spk_browser = _speak_route(spoken_response, force_hud_visible=hud_vis_flag)

        return jsonify({
            "success": True,
            "status": "completed",
            "task_id": task_id,
            "intent": intent,
            "explanation": explanation,
            "message": display_msg,
            "spoken_text": spoken_response,
            "speak_in_browser": spk_browser,
            "steps": results
        }), 200

    except Exception as e:
        ara_logger.error(f"Internal error processing command '{request.data}': {e}")
        return jsonify({
            "success": False,
            "status": "failed",
            "message": f"Backend execution error: {str(e)}",
            "error_code": "INTERNAL_SERVER_ERROR"
        }), 500

@app.route("/api/comm_events")
def api_comm_events():
    """Returns live communication stream for real-time HUD synchronization."""
    since = float(request.args.get("since", 0))
    with _comm_lock:
        recent = [e for e in COMM_EVENTS if e["time"] > since]
    return jsonify(recent)

@app.route("/projects/<path:subpath>")
def serve_generated_project(subpath):
    """Serve any generated web project directly in Chrome via http://127.0.0.1:5000/projects/<Name>/index.html."""
    projects_root = os.path.join(str(OUTPUT_DIR), "projects")
    return send_from_directory(projects_root, subpath)

@app.route("/charts/<path:filename>")
def serve_generated_chart(filename):
    """Serve generated matplotlib graph PNGs for live HUD preview."""
    charts_root = os.path.join(str(OUTPUT_DIR), "charts")
    return send_from_directory(charts_root, filename)

@app.route("/photos/<path:filename>")
def serve_captured_photo(filename):
    """Serve captured webcam photos and on-demand observation snapshots."""
    photos_root = os.path.join(str(OUTPUT_DIR), "photos")
    return send_from_directory(photos_root, filename)

@app.route("/api/emergency_stop", methods=["POST"])
def api_emergency_stop():
    security_manager.trigger_emergency_stop()
    task_manager.cancel()
    return jsonify({"success": True, "status": "stopped", "message": "Emergency Stop Engaged."})

@app.route("/api/voice/diagnose", methods=["GET", "POST"])
def api_voice_diagnose():
    """Run real microphone hardware signal and speech diagnostic."""
    diag = audio_engine.run_diagnostic(duration_sec=1.5)
    return jsonify(diag)

@app.route("/api/system/startup", methods=["GET", "POST"])
def api_system_startup():
    """Get or toggle Windows auto-startup persistence."""
    if request.method == "POST":
        data = request.get_json(silent=True) or {}
        enable = data.get("enable", True)
        if enable:
            ok, msg = startup_manager.enable_startup()
        else:
            ok, msg = startup_manager.disable_startup()
        status = startup_manager.get_startup_status()
        return jsonify({"success": ok, "message": msg, "status": status})
    return jsonify(startup_manager.get_startup_status())

def open_browser_delayed(url: str):
    time.sleep(1.2)
    chrome_bin = get_chrome_path()
    edge_bin = get_edge_path()
    try:
        if chrome_bin and os.path.exists(chrome_bin):
            import subprocess
            subprocess.Popen(['cmd', '/c', 'start', '', chrome_bin, url], shell=False)
            time.sleep(1.0)
            activate_application_window(["chrome.exe"], timeout=4.0)
        elif edge_bin and os.path.exists(edge_bin):
            import subprocess
            subprocess.Popen(['cmd', '/c', 'start', '', edge_bin, url], shell=False)
            time.sleep(1.0)
            activate_application_window(["msedge.exe"], timeout=4.0)
        else:
            import subprocess
            subprocess.Popen(['cmd', '/c', 'start', '', url], shell=False)
    except Exception:
        webbrowser.open(url)

def _ensure_single_ara_instance(port: int = 5000):
    """Stop any stale earlier web_app.py instance so it cannot hold the webcam/port 5000."""
    try:
        import psutil
        my_pid = os.getpid()
        killed_any = False
        for conn in psutil.net_connections(kind="inet"):
            if conn.laddr and conn.laddr.port == port and conn.pid and conn.pid != my_pid:
                try:
                    proc = psutil.Process(conn.pid)
                    cmd = " ".join(proc.cmdline()).lower()
                    if "web_app.py" in cmd or "python" in proc.name().lower():
                        ara_logger.info(f"Stopping previous ARA instance (PID {conn.pid}) holding port {port}/webcam...")
                        proc.kill()
                        killed_any = True
                except Exception:
                    pass
        if killed_any:
            time.sleep(1.5)
    except Exception as e:
        ara_logger.debug(f"Single-instance check note: {e}")

def run_server(port: int = 5000, launch_browser: bool = True):
    url = f"http://127.0.0.1:{port}"
    _ensure_single_ara_instance(port)
    ara_logger.info(f"Starting ARA Web HUD server at: {url}")
    
    # 1. Automatically start camera service
    camera_service.start()

    # 2. Automatically start continuous background voice listener
    background_voice_service.set_dispatcher(handle_background_voice_command)
    background_voice_service.start_service()

    # 3. Automatically start system tray in background
    try:
        tray_app.run_in_background()
    except Exception as e:
        ara_logger.warning(f"Could not start system tray: {e}")

    if launch_browser:
        threading.Thread(target=open_browser_delayed, args=(url,), daemon=True).start()
    app.run(host="127.0.0.1", port=port, debug=False, use_reloader=False)

if __name__ == "__main__":
    run_server(port=5000, launch_browser=True)
