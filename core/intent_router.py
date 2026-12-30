import re
import json
import requests
from typing import Dict, Any, Optional
from config.settings import (
    AI_PROVIDER, OLLAMA_BASE_URL, OLLAMA_MODEL,
    REQUIRE_APPROVAL_ACTIONS
)
from core.logger import ara_logger
from tools.gemini_agent import gemini_chat, is_available as is_gemini_available
from tools.context_engine import context_engine

ORDINALS = {
    "first": 1, "1st": 1, "one": 1,
    "second": 2, "2nd": 2, "two": 2,
    "third": 3, "3rd": 3, "three": 3,
    "fourth": 4, "4th": 4, "four": 4,
    "fifth": 5, "5th": 5, "five": 5,
    "sixth": 6, "6th": 6, "six": 6,
    "seventh": 7, "7th": 7, "seven": 7,
    "eighth": 8, "8th": 8, "eight": 8,
    "ninth": 9, "9th": 9, "nine": 9,
    "tenth": 10, "10th": 10, "ten": 10
}

class IntentRouter:
    """Routes voice and natural language text commands into structured execution intents."""

    def __init__(self):
        self.ai_provider = AI_PROVIDER
        self.ollama_url = OLLAMA_BASE_URL
        self.ollama_model = OLLAMA_MODEL

    def parse_command(self, raw_text: str) -> Dict[str, Any]:
        """Parse natural language command into structured intent and parameters."""
        text = raw_text.strip()
        # Clean wake word prefixes if present
        text_clean = re.sub(r'^(ara|jarvis)[,\s]+', '', text, flags=re.IGNORECASE).strip()

        # 1. Deterministic rule-based parser for fast, reliable local computer control
        rule_intent = self._rule_based_parse(text_clean)
        if rule_intent and rule_intent.get("confidence", 0) >= 0.85:
            return rule_intent

        # 2. Try Gemini if configured or active
        if is_gemini_available():
            gemini_intent = self._gemini_parse(text_clean)
            if gemini_intent:
                return gemini_intent

        # 3. Try Ollama local LLM if configured
        if self.ai_provider == "ollama":
            ollama_intent = self._ollama_parse(text_clean)
            if ollama_intent:
                return ollama_intent

        # 4. Fallback to conversational response
        return rule_intent or {
            "intent": "conversational",
            "parameters": {"query": text_clean},
            "explanation": f"Responding to '{text_clean}'",
            "requires_approval": False,
            "confidence": 0.5
        }

    def _rule_based_parse(self, text: str) -> Optional[Dict[str, Any]]:
        lower = text.lower().strip()
        # Strip trailing punctuation
        lower = re.sub(r'[?!.]+$', '', lower).strip()

        # 1. Emergency Stop / Cancel
        if any(w in lower for w in ["emergency stop", "abort", "kill switch", "halt all"]):
            return {
                "intent": "emergency_stop",
                "parameters": {},
                "explanation": "Emergency Stop requested: halting all automation.",
                "requires_approval": False,
                "confidence": 1.0
            }

        # 1b. Command Mode Activation / Deactivation
        if lower in [
            "open command", "ara open command", "hey ara open command", "hello ara open command",
            "command mode", "start command mode", "enter command mode", "activate command mode",
            "ara command mode", "wake up", "ara wake up"
        ]:
            return {
                "intent": "open_command_mode",
                "parameters": {},
                "explanation": "Command mode activated. I'm listening.",
                "requires_approval": False,
                "confidence": 1.0
            }

        if any(w in lower for w in [
            "close command", "stop command mode", "stop command", "exit command mode",
            "close command mode", "ara go to sleep", "go to sleep", "sleep mode",
            "stop listening", "ara stop", "cancel command"
        ]):
            return {
                "intent": "close_command_mode",
                "parameters": {"command": text},
                "explanation": "ARA entering sleep mode." if "sleep" in lower else "Command mode closed. Returned to background listening.",
                "requires_approval": False,
                "confidence": 1.0
            }

        # ----------------------------------------------------
        # PRIORITY 3 & 5: CONTEXTUAL MULTI-STEP ACTIONS
        # ----------------------------------------------------

        # A. WhatsApp Multi-Step Actions
        if lower in ["search whatsapp web", "search whatsappweb"]:
            return {
                "intent": "search_whatsapp_web",
                "parameters": {},
                "explanation": "Searching for and opening WhatsApp Web in browser.",
                "requires_approval": False,
                "confidence": 0.98
            }

        if lower in ["open whatsapp", "whatsapp"]:
            return {
                "intent": "open_whatsapp",
                "parameters": {},
                "explanation": "Opening WhatsApp.",
                "requires_approval": False,
                "confidence": 0.98
            }

        m_chat = re.search(r'(?:open\s+(?:my\s+)?chat\s+(?:with\s+)?|chat\s+with\s+)([a-zA-Z0-9_\s]+)', lower)
        if m_chat:
            recipient = m_chat.group(1).strip()
            return {
                "intent": "open_whatsapp_chat",
                "parameters": {"recipient": recipient},
                "explanation": f"Opening chat with {recipient.title()} in WhatsApp.",
                "requires_approval": False,
                "confidence": 0.98
            }

        m_type = re.search(r'^(?:type|write|draft)\s+(.+)$', lower)
        if m_type:
            msg_to_type = m_type.group(1).strip()
            return {
                "intent": "type_chat_message",
                "parameters": {"message": msg_to_type},
                "explanation": f"Typing: '{msg_to_type}'. Say 'Send' to confirm.",
                "requires_approval": False,
                "confidence": 0.95
            }

        if lower in ["send", "send it", "send message", "send the message", "confirm and send", "yes send"]:
            return {
                "intent": "send_chat_message",
                "parameters": {},
                "explanation": "Verifying recipient and message content, then sending chat message.",
                "requires_approval": False,
                "confidence": 0.98
            }

        # B. Media Playback Controls (Pause / Play / Resume)
        if lower in [
            "pause", "pause video", "pause the video", "pause playback", "pause song",
            "stop video", "stop the video", "stop playback"
        ]:
            return {
                "intent": "media_playback",
                "parameters": {"action": "pause"},
                "explanation": "Pausing media playback.",
                "requires_approval": False,
                "confidence": 0.98
            }

        if lower in [
            "play", "resume", "resume video", "resume the video", "play video", "play the video",
            "resume playback", "start playback"
        ]:
            return {
                "intent": "media_playback",
                "parameters": {"action": "play"},
                "explanation": "Resuming media playback.",
                "requires_approval": False,
                "confidence": 0.98
            }

        # C. Navigation & Scrolling (Go down, Go up, Come back, Go back)
        if lower in ["go down", "scroll down", "down"]:
            return {
                "intent": "scroll_page",
                "parameters": {"direction": "down"},
                "explanation": "Scrolling down page.",
                "requires_approval": False,
                "confidence": 0.98
            }

        if lower in ["go up", "scroll up", "up"]:
            return {
                "intent": "scroll_page",
                "parameters": {"direction": "up"},
                "explanation": "Scrolling up page.",
                "requires_approval": False,
                "confidence": 0.98
            }

        if lower in ["come back", "go back", "back"]:
            return {
                "intent": "navigation_back",
                "parameters": {},
                "explanation": "Navigating back to previous page.",
                "requires_approval": False,
                "confidence": 0.98
            }

        if lower in ["go forward", "forward"]:
            return {
                "intent": "navigation_forward",
                "parameters": {},
                "explanation": "Navigating forward.",
                "requires_approval": False,
                "confidence": 0.98
            }

        # D. Press / Click / Open / Play Nth Link, Video, or Result
        # e.g., "press on second link", "click the 2nd video", "open third result", "play 4th song"
        m_press_nth = re.search(
            r'(?:press|click|tap|hit|open|select|choose|play)\s+(?:on\s+)?(?:the\s+)?'
            r'(first|1st|second|2nd|third|3rd|fourth|4th|fifth|5th|sixth|6th|seventh|7th|eighth|8th|ninth|9th|tenth|10th|\d+)'
            r'(?:\s+(link|video|song|result|item|one|card|tab))?',
            lower,
        )
        m_press_after = re.search(
            r'(?:press|click|tap|hit|open|play)\s+(?:on\s+)?(?:the\s+)?(link|video|song|result|number)\s+(?:number\s+)?'
            r'(one|first|1st|two|second|2nd|three|third|3rd|four|fourth|4th|five|fifth|5th|\d+)',
            lower,
        )
        if m_press_nth:
            ord_word = m_press_nth.group(1).strip()
            kind_word = (m_press_nth.group(2) or "auto").strip()
            idx = ORDINALS.get(ord_word, int(ord_word) if ord_word.isdigit() else 1)
            if kind_word in ("video", "song"):
                return {
                    "intent": "play_nth_youtube",
                    "parameters": {"index": idx, "kind": kind_word},
                    "explanation": f"Playing #{idx} on YouTube.",
                    "requires_approval": False,
                    "confidence": 0.99
                }
            return {
                "intent": "press_nth_item",
                "parameters": {"index": idx, "kind": kind_word},
                "explanation": f"Opening #{idx} {kind_word if kind_word != 'auto' else 'result'}.",
                "requires_approval": False,
                "confidence": 0.99
            }
        elif m_press_after:
            kind_word = m_press_after.group(1).strip()
            ord_word = m_press_after.group(2).strip()
            idx = ORDINALS.get(ord_word, int(ord_word) if ord_word.isdigit() else 1)
            return {
                "intent": "press_nth_item",
                "parameters": {"index": idx, "kind": "video" if kind_word in ("video", "song") else "link"},
                "explanation": f"Opening #{idx} {kind_word}.",
                "requires_approval": False,
                "confidence": 0.99
            }

        # D2. Direct Video / Song / Tutorial Playback ("play python tutorial", "open and play jazz music", "watch python tutorial")
        m_play_query = re.search(
            r'^(?:open\s+and\s+)?(?:play|watch)(?:\s+(?:video|song|music|tutorial))?\s+(?:of\s+|about\s+|for\s+|on\s+)?(.+)$',
            lower,
        )
        if m_play_query:
            pq = m_play_query.group(1).strip()
            if pq and pq not in ["video", "the video", "playback", "music", "song", "it"]:
                return {
                    "intent": "play_youtube_query",
                    "parameters": {"query": pq},
                    "explanation": f"Playing '{pq}' on YouTube.",
                    "requires_approval": False,
                    "confidence": 0.98
                }

        # E. General Website Selection & Pricing (Croma, etc.)
        if "open croma" in lower or lower == "croma":
            return {
                "intent": "open_croma",
                "parameters": {},
                "explanation": "Opening Croma website in browser.",
                "requires_approval": False,
                "confidence": 0.98
            }

        m_open_nth = re.search(r'open\s+(?:the\s+)?([a-z0-9]+)\s+result', lower)
        if m_open_nth or lower in ["open the first result", "open first result", "open first"]:
            ord_word = m_open_nth.group(1).strip() if m_open_nth else "first"
            idx = ORDINALS.get(ord_word, 1)
            if ord_word.isdigit():
                idx = int(ord_word)
            return {
                "intent": "open_first_result",
                "parameters": {"index": idx},
                "explanation": f"Opening product result #{idx}.",
                "requires_approval": False,
                "confidence": 0.98
            }

        if any(w in lower for w in ["find the price", "what is the price", "find price", "check price", "get price", "read price"]):
            return {
                "intent": "find_price",
                "parameters": {},
                "explanation": "Extracting and reading product price from current page.",
                "requires_approval": False,
                "confidence": 0.98
            }

        # F. Windows Settings Contextual Controls
        if lower in ["open windows settings", "open settings", "windows settings"]:
            return {
                "intent": "open_settings",
                "parameters": {},
                "explanation": "Opening Windows Settings.",
                "requires_approval": False,
                "confidence": 0.98
            }

        if "bluetooth" in lower and ("open" in lower or "settings" in lower or context_engine.current_app == "settings"):
            return {
                "intent": "open_bluetooth",
                "parameters": {},
                "explanation": "Opening Windows Bluetooth Settings.",
                "requires_approval": False,
                "confidence": 0.98
            }

        if "display" in lower and ("open" in lower or "settings" in lower or context_engine.current_app == "settings"):
            return {
                "intent": "open_display",
                "parameters": {},
                "explanation": "Opening Windows Display Settings.",
                "requires_approval": False,
                "confidence": 0.98
            }

        if "wifi" in lower or "wi-fi" in lower:
            if "open" in lower or "settings" in lower or context_engine.current_app == "settings":
                return {
                    "intent": "open_wifi",
                    "parameters": {},
                    "explanation": "Opening Windows Wi-Fi Settings.",
                    "requires_approval": False,
                    "confidence": 0.98
                }

        # G. Window & System Controls
        if lower in ["minimize", "minimize window"]:
            return {
                "intent": "minimize_window",
                "parameters": {},
                "explanation": "Minimizing active window.",
                "requires_approval": False,
                "confidence": 0.95
            }
        if lower in ["maximize", "maximize window"]:
            return {
                "intent": "maximize_window",
                "parameters": {},
                "explanation": "Maximizing active window.",
                "requires_approval": False,
                "confidence": 0.95
            }
        if lower in ["restore", "restore window"]:
            return {
                "intent": "restore_window",
                "parameters": {},
                "explanation": "Restoring active window.",
                "requires_approval": False,
                "confidence": 0.95
            }
        m_switch = re.search(r'switch\s+to\s+([a-zA-Z0-9_\s]+)', lower)
        if m_switch:
            tgt = m_switch.group(1).strip()
            return {
                "intent": "switch_application",
                "parameters": {"app_name": tgt},
                "explanation": f"Switching to {tgt.title()}.",
                "requires_approval": False,
                "confidence": 0.95
            }
        if any(w in lower for w in ["increase volume", "volume up", "turn up volume"]):
            return {
                "intent": "volume_control",
                "parameters": {"direction": "up"},
                "explanation": "Increasing system audio volume.",
                "requires_approval": False,
                "confidence": 0.95
            }
        if any(w in lower for w in ["decrease volume", "volume down", "turn down volume"]):
            return {
                "intent": "volume_control",
                "parameters": {"direction": "down"},
                "explanation": "Decreasing system audio volume.",
                "requires_approval": False,
                "confidence": 0.95
            }

        # H. Document Formatting & Controls (Word Live Controller)
        if "make" in lower and "bold" in lower:
            return {
                "intent": "word_edit_action",
                "parameters": {"subaction": "set_style", "style": "bold"},
                "explanation": "Applying bold formatting to active Word document.",
                "requires_approval": False,
                "confidence": 0.98
            }
        if "increase" in lower and ("font" in lower or "size" in lower):
            return {
                "intent": "word_edit_action",
                "parameters": {"subaction": "set_font_size", "size": 14.0, "target": "all"},
                "explanation": "Increasing font size in active Word document.",
                "requires_approval": False,
                "confidence": 0.98
            }
        if any(w in lower for w in ["save the document", "save document", "save file"]):
            return {
                "intent": "word_edit_action",
                "parameters": {"subaction": "save"},
                "explanation": "Saving active Word document.",
                "requires_approval": False,
                "confidence": 0.99
            }

        # I. Contextual Search: YouTube vs Croma vs Web
        m_search_ctx = re.search(r'^(?:search|find)\s+(.+)$', lower)
        if m_search_ctx:
            sq = m_search_ctx.group(1).strip()
            # "search another song"
            if "another song" in sq:
                return {
                    "intent": "search_youtube",
                    "parameters": {"query": "trending songs"},
                    "explanation": "Searching YouTube for another song.",
                    "requires_approval": False,
                    "confidence": 0.95
                }
            # If in YouTube context or query is clearly songs/music
            if context_engine.current_app == "youtube" or "youtube" in context_engine.current_website or "song" in sq or "music" in sq:
                return {
                    "intent": "search_youtube",
                    "parameters": {"query": sq},
                    "explanation": f"Searching YouTube for '{sq}'.",
                    "requires_approval": False,
                    "confidence": 0.95
                }
            # If in Croma context or electronics shopping
            elif context_engine.current_app == "croma" or "croma" in context_engine.current_website:
                return {
                    "intent": "search_croma",
                    "parameters": {"query": sq},
                    "explanation": f"Searching Croma for '{sq}'.",
                    "requires_approval": False,
                    "confidence": 0.95
                }

        # 1c. Task Continuation
        if any(w in lower for w in [
            "continue my previous task", "continue previous task",
            "continue task", "resume previous task", "continue the task"
        ]):
            return {
                "intent": "continue_previous_task",
                "parameters": {},
                "explanation": "Continuing your previous task and executing the next phase.",
                "requires_approval": False,
                "confidence": 1.0
            }

        # 1d. Command History: Last 20 commands & targeted queries
        if any(w in lower for w in [
            "show my last 20 commands", "last 20 commands", "show 20 commands",
            "command history", "show command history", "list recent commands"
        ]):
            return {
                "intent": "show_command_history",
                "parameters": {"limit": 20},
                "explanation": "Retrieving your latest 20 commands from persistent history.",
                "requires_approval": False,
                "confidence": 1.0
            }

        # What did I ask you to do before [X]
        m_before = re.search(r'what did i ask (?:you )?(?:to do )?before\s+(.+)', lower)
        if m_before:
            marker = m_before.group(1).strip()
            return {
                "intent": "get_command_before",
                "parameters": {"marker": marker},
                "explanation": f"Recalling command issued prior to '{marker}'.",
                "requires_approval": False,
                "confidence": 1.0
            }

        # 2. Name Change: "change my saved name from Arun to Arun Kumar"
        m_change = re.search(r'(?:change|update)\s+(?:my\s+)?(?:saved\s+)?name\s+(?:from\s+([a-zA-Z\s]+)\s+)?to\s+([a-zA-Z\s]+)', lower)
        if m_change:
            old_name = m_change.group(1).strip().title() if m_change.group(1) else None
            new_name = m_change.group(2).strip().title()
            return {
                "intent": "change_user_name",
                "parameters": {"old_name": old_name, "new_name": new_name},
                "explanation": f"Updating registered identity name to '{new_name}'.",
                "requires_approval": False,
                "confidence": 1.0
            }

        # 2b. Voice-Based User Registration & Admin Identity
        # e.g., "My name is Arun", "My name is Priya", "My name is Darshan"
        m_name = re.search(r'^(?:my name is|call me|i am)\s+([a-zA-Z\s]+)$', lower)
        if m_name and not any(w in lower for w in ["what", "who", "tell"]):
            name = m_name.group(1).strip().title()
            if name.lower() == "darshan":
                return {
                    "intent": "set_user_name",
                    "parameters": {"name": "Darshan", "role": "ADMIN"},
                    "explanation": "Remembering administrator profile for Darshan.",
                    "requires_approval": False,
                    "confidence": 1.0
                }
            else:
                return {
                    "intent": "voice_register_user",
                    "parameters": {"name": name, "role": "USER"},
                    "explanation": f"Registering new user identity for '{name}' with camera face enrollment.",
                    "requires_approval": False,
                    "confidence": 1.0
                }

        # 3. Personal Memory / Multi-User Same-Screen Identity: "Who am I?", "Who is giving command?"
        if any(w in lower for w in [
            "what is my name", "what's my name", "who am i", "do you know my name",
            "who is giving command", "who is giving the command", "who is speaking",
            "who is talking", "who is on screen", "who are visible", "identify everyone"
        ]):
            return {
                "intent": "get_user_name",
                "parameters": {"query": lower},
                "explanation": "Checking visible camera identities and active speaker.",
                "requires_approval": False,
                "confidence": 1.0
            }

        # 3b. Self-Presentation: "present yourself", "introduce yourself", "who are you", "what can you do"
        if any(w in lower for w in [
            "present yourself", "introduce yourself", "tell me about yourself",
            "who are you", "what are you", "what can you do",
            "your capabilities", "show your capabilities", "present ara"
        ]):
            return {
                "intent": "self_presentation",
                "parameters": {},
                "explanation": "Introducing ARA and core capabilities.",
                "requires_approval": False,
                "confidence": 1.0
            }

        # 4. Command History: Last command
        # e.g., "What did I ask you to do last?", "What was my last command?", "repeat last"
        if any(w in lower for w in ["what did i ask you to do last", "last command", "what was my last command", "repeat last"]):
            return {
                "intent": "get_last_command",
                "parameters": {},
                "explanation": "Recalling the most recently executed command from SQLite task history.",
                "requires_approval": False,
                "confidence": 1.0
            }

        # 4b. Facial Recognition & Biometric Enrollment
        if any(w in lower for w in [
            "register my face as administrator", "register face as administrator",
            "register my face as admin", "enroll my face as admin",
            "register face admin", "enroll face admin", "register my face"
        ]):
            return {
                "intent": "register_face_admin",
                "parameters": {"name": "Darshan", "role": "ADMIN"},
                "explanation": "Activating camera to enroll your face profile as Administrator.",
                "requires_approval": False,
                "confidence": 1.0
            }

        if any(w in lower for w in [
            "who is in front of the camera", "who am i according to camera",
            "facial recognition status", "scan my face", "identify my face", "who am i on camera"
        ]):
            return {
                "intent": "face_recognition_status",
                "parameters": {},
                "explanation": "Scanning camera feed to verify biometric face profile and role.",
                "requires_approval": False,
                "confidence": 1.0
            }

        # 4b2. On-Demand Camera Vision Observation (ONLY when explicitly asked)
        if any(w in lower for w in [
            "how many finger", "count my finger", "count finger",
            "fingers am i showing", "fingers i am showing", "fingers showing",
            "fingers do i", "fingers are up", "see my hand", "how many hands"
        ]):
            return {
                "intent": "observe_fingers",
                "parameters": {"query": text},
                "explanation": "Counting fingers in camera view.",
                "requires_approval": False,
                "confidence": 1.0
            }

        if any(w in lower for w in [
            "what am i doing", "what i am doing", "what am i holding", "what i am holding",
            "see what i am holding", "see what am i holding", "see what i am doing", "see what am i doing",
            "tell me what i am holding", "tell me what am i holding",
            "tell me what i am doing", "tell me what am i doing",
            "what is in my hand", "what's in my hand", "whats in my hand",
            "which object", "what object am i holding", "look at what i am holding",
            "check what i am holding", "observe me", "can you see me", "look at me"
        ]):
            return {
                "intent": "observe_activity",
                "parameters": {"query": text},
                "explanation": "Observing camera view.",
                "requires_approval": False,
                "confidence": 1.0
            }

        # 4c. Extra AI Voice Assistant Features: Photo, Timer, Memory, Clipboard, Media/Net
        if any(w in lower for w in ["take a photo", "take photo", "take a selfie", "take selfie", "click my photo", "capture photo", "take a picture"]):
            return {
                "intent": "take_photo",
                "parameters": {},
                "explanation": "Capturing camera photo.",
                "requires_approval": False,
                "confidence": 0.99
            }

        m_timer = re.search(r'(?:set\s+(?:a\s+)?timer(?:\s+for)?|remind\s+me\s+in)\s+(\d+)\s*(second|seconds|sec|secs|minute|minutes|min|mins|hour|hours|hr)(?:\s+(?:to|for)\s+(.+))?', lower)
        if m_timer:
            qty = int(m_timer.group(1))
            unit = m_timer.group(2)
            label = (m_timer.group(3) or "Time is up").strip()
            secs = qty * (3600 if unit.startswith("h") else (60 if unit.startswith("m") else 1))
            return {
                "intent": "set_timer",
                "parameters": {"seconds": secs, "display": f"{qty} {unit}", "label": label},
                "explanation": f"Setting timer for {qty} {unit}.",
                "requires_approval": False,
                "confidence": 0.99
            }

        m_rem = re.search(r'^(?:remember\s+(?:that\s+)?|save\s+memory\s+)(.+)$', lower)
        if m_rem:
            fact = m_rem.group(1).strip()
            return {
                "intent": "remember_fact",
                "parameters": {"fact": fact},
                "explanation": "Saving personal memory.",
                "requires_approval": False,
                "confidence": 0.98
            }

        if any(w in lower for w in ["what do you remember", "show my memories", "my memories", "recall memories", "what did i tell you to remember"]):
            return {
                "intent": "recall_memories",
                "parameters": {},
                "explanation": "Reading saved memories.",
                "requires_approval": False,
                "confidence": 0.98
            }

        if any(w in lower for w in ["read clipboard", "read my clipboard", "what is in my clipboard", "what did i copy", "check clipboard"]):
            return {
                "intent": "read_clipboard",
                "parameters": {},
                "explanation": "Reading clipboard text.",
                "requires_approval": False,
                "confidence": 0.98
            }

        if lower in ["mute", "mute volume", "mute audio", "silence"]:
            return {
                "intent": "volume_control",
                "parameters": {"direction": "mute"},
                "explanation": "Muting audio.",
                "requires_approval": False,
                "confidence": 0.98
            }

        if any(w in lower for w in ["next song", "next video", "next track"]):
            return {
                "intent": "media_track",
                "parameters": {"direction": "next"},
                "explanation": "Playing next track.",
                "requires_approval": False,
                "confidence": 0.98
            }

        if any(w in lower for w in ["previous song", "previous video", "prev song", "previous track"]):
            return {
                "intent": "media_track",
                "parameters": {"direction": "prev"},
                "explanation": "Playing previous track.",
                "requires_approval": False,
                "confidence": 0.98
            }

        if any(w in lower for w in ["network status", "wifi status", "am i online", "internet status", "ip address"]):
            return {
                "intent": "network_status",
                "parameters": {},
                "explanation": "Checking network connection.",
                "requires_approval": False,
                "confidence": 0.98
            }

        # 5. Greetings
        if lower in ["hi", "hello", "hey", "hello ara", "hi ara", "hey ara", "good morning", "good afternoon", "good evening"]:
            return {
                "intent": "greeting",
                "parameters": {"raw": text},
                "explanation": "Greeting the user.",
                "requires_approval": False,
                "confidence": 1.0
            }

        # 6. Current Time and Date
        if any(w in lower for w in ["what is the time", "what's the time", "what time is it", "tell me the time", "current time", "the time"]) or lower == "time":
            return {
                "intent": "get_time_date",
                "parameters": {"type": "time"},
                "explanation": "Checking current local system time.",
                "requires_approval": False,
                "confidence": 1.0
            }

        if any(w in lower for w in ["what is today's date", "what's today's date", "what is the date", "today's date", "what date is it", "current date"]) or lower == "date":
            return {
                "intent": "get_time_date",
                "parameters": {"type": "date"},
                "explanation": "Checking current system date.",
                "requires_approval": False,
                "confidence": 1.0
            }

        # 7. Lock Screen
        if "lock screen" in lower or "lock computer" in lower or "lock my pc" in lower or "lock workstation" in lower:
            return {
                "intent": "lock_screen",
                "parameters": {},
                "explanation": "Locking the Windows workstation.",
                "requires_approval": False,
                "confidence": 0.95
            }

        # 8. Take Screenshot
        if "screenshot" in lower or "screen capture" in lower:
            return {
                "intent": "take_screenshot",
                "parameters": {},
                "explanation": "Capturing full desktop screenshot.",
                "requires_approval": False,
                "confidence": 0.95
            }

        # 9. Weather query
        m_weather = re.search(r'weather(?:\s+in\s+([a-zA-Z\s]+))?', lower)
        if m_weather or "temperature" in lower:
            city = m_weather.group(1).strip() if (m_weather and m_weather.group(1)) else None
            return {
                "intent": "get_weather",
                "parameters": {"city": city},
                "explanation": f"Retrieving current weather conditions{f' for {city}' if city else ''}.",
                "requires_approval": False,
                "confidence": 0.95
            }

        # 10. News query
        if "news" in lower or "headline" in lower:
            return {
                "intent": "get_news",
                "parameters": {"category": "tech"},
                "explanation": "Fetching latest technology and world headlines.",
                "requires_approval": False,
                "confidence": 0.95
            }

        # 11. System Status
        if any(w in lower for w in ["system status", "cpu usage", "ram usage", "battery level", "hardware status"]):
            return {
                "intent": "system_status",
                "parameters": {},
                "explanation": "Checking live Windows hardware and system metrics.",
                "requires_approval": False,
                "confidence": 0.95
            }

        # 12. YouTube Navigation & Search / Play
        # e.g., "open youtube and search for Python tutorials", "open youtube and play music", "open youtube"
        m_yt = re.search(r'(?:open\s+)?youtube(?:\s+(?:and\s+)?(?:search(?:\s+for)?|play)\s+(.+))?', lower)
        if m_yt:
            query = m_yt.group(1).strip() if m_yt.group(1) else ""
            if "play" in lower and query:
                return {
                    "intent": "play_youtube_query",
                    "parameters": {"query": query},
                    "explanation": f"Playing '{query}' on YouTube.",
                    "requires_approval": False,
                    "confidence": 0.96
                }
            return {
                "intent": "search_youtube",
                "parameters": {"query": query},
                "explanation": f"Opening YouTube for '{query}'." if query else "Opening YouTube in Chrome.",
                "requires_approval": False,
                "confidence": 0.95
            }

        # 13. Direct Popular Websites
        if "open gmail" in lower or "launch gmail" in lower:
            return {
                "intent": "open_website",
                "parameters": {"url": "https://mail.google.com", "name": "Gmail"},
                "explanation": "Opening Gmail in visible browser window.",
                "requires_approval": False,
                "confidence": 0.95
            }
        if "open google" in lower or "launch google" in lower:
            return {
                "intent": "open_website",
                "parameters": {"url": "https://www.google.com", "name": "Google"},
                "explanation": "Opening Google in visible browser window.",
                "requires_approval": False,
                "confidence": 0.95
            }
        if "open github" in lower or "launch github" in lower:
            return {
                "intent": "open_website",
                "parameters": {"url": "https://github.com", "name": "GitHub"},
                "explanation": "Opening GitHub in visible browser window.",
                "requires_approval": False,
                "confidence": 0.95
            }
        if "open chatgpt" in lower or "launch chatgpt" in lower:
            return {
                "intent": "open_website",
                "parameters": {"url": "https://chatgpt.com", "name": "ChatGPT"},
                "explanation": "Opening ChatGPT in visible browser window.",
                "requires_approval": False,
                "confidence": 0.95
            }

        # Generic website opening (e.g., "open website reddit.com" or "open https://...")
        m_url = re.search(r'open\s+(?:website|site|url)?\s*(https?://[^\s]+|[a-zA-Z0-9\-]+\.(?:com|org|net|io|edu|gov)[^\s]*)', lower)
        if m_url:
            raw_url = m_url.group(1).strip()
            final_url = raw_url if raw_url.startswith("http") else f"https://{raw_url}"
            return {
                "intent": "open_website",
                "parameters": {"url": final_url, "name": raw_url},
                "explanation": f"Opening {final_url} in visible browser.",
                "requires_approval": False,
                "confidence": 0.95
            }

        # Web search
        m_search = re.search(r'^(?:search|google|search for)\s+(.+)$', lower)
        if m_search and not lower.startswith("search youtube"):
            sq = m_search.group(1).strip()
            return {
                "intent": "search_web",
                "parameters": {"query": sq},
                "explanation": f"Searching Google for '{sq}' in visible browser.",
                "requires_approval": False,
                "confidence": 0.9
            }

        # 13b. Read and Summarize Current Webpage
        # e.g., "Hi ARA, read this page", "read this page", "summarize this page", "read current page"
        if any(k in lower for k in [
            "read this page", "read the page", "read current page", "read page",
            "summarize this page", "summarize page", "read article", "read this article",
            "read webpage", "what is on this page", "what's on this page", "read content"
        ]):
            return {
                "intent": "read_webpage",
                "parameters": {},
                "explanation": "Inspecting active browser tab, extracting semantic article content, and summarizing.",
                "requires_approval": False,
                "confidence": 0.98
            }

        # 13c. Live Screen Understanding & Awareness
        # e.g., "Tell me what is currently displayed on my screen", "What is on my screen"
        if any(k in lower for k in [
            "tell me what is currently displayed on my screen",
            "what is currently displayed on my screen",
            "tell me what is on my screen",
            "what is on my screen",
            "what's on my screen",
            "read my screen",
            "read screen",
            "describe my screen",
            "explain my screen"
        ]):
            return {
                "intent": "screen_awareness",
                "parameters": {},
                "explanation": "Inspecting your screen display, active window, and visual content.",
                "requires_approval": False,
                "confidence": 0.99
            }

        # 13d. Terminal & Screen Error Diagnostics
        # e.g., "Tell me what error is displayed in the terminal", "Read the error on the screen"
        if any(k in lower for k in [
            "tell me what error is displayed in the terminal",
            "what error is displayed in the terminal",
            "read the error on the screen",
            "read the error on screen",
            "read terminal error",
            "explain the error on the screen",
            "explain the error on screen",
            "explain terminal error",
            "what error is displayed",
            "find the error on my screen",
            "explain this error"
        ]):
            return {
                "intent": "explain_terminal_error",
                "parameters": {},
                "explanation": "Analyzing active terminal / code window to diagnose visible error messages.",
                "requires_approval": False,
                "confidence": 0.98
            }

        # 13e. Document Explanation (Word & PDF)
        # e.g., "ARA, explain this document", "Explain this document", "Read this document"
        if any(k in lower for k in [
            "explain this document",
            "explain document",
            "read this document",
            "summarize this document",
            "summarize document"
        ]):
            return {
                "intent": "explain_document",
                "parameters": {},
                "explanation": "Reading and summarizing active Word or PDF document.",
                "requires_approval": False,
                "confidence": 0.98
            }

        # 14. Universal Project Builder & Follow-Up Context Engine
        # e.g., "ARA, create a movie website in VS Code.", "Build an online shopping website",
        # "Create a student management system", "Make a Python expense tracker", "Create a calculator project in VS Code"
        
        # A. Follow-Up Project Commands (Contextual Updates to Existing Project)
        if any(lower.startswith(p) or p in lower for p in [
            "add a search bar", "add search bar", "add a search feature", "add search feature",
            "add more movie cards", "add more movies", "add more products", "add more items",
            "change the background to black", "change background to black", "make the background black",
            "open the website", "open in chrome", "open website", "add a login page",
            "run it again", "run the project", "rerun the project", "restart the project"
        ]):
            return {
                "intent": "project_followup_action",
                "parameters": {"action_command": text, "raw_command": text},
                "explanation": f"Updating active software project: '{text}'.",
                "requires_approval": False,
                "confidence": 0.98
            }

        # B. Project Creation Commands (flexible synonyms for make/build/create/develop/code)
        project_triggers = [
            "movie website", "movie application", "movie app", "movies app",
            "online shopping", "shopping website", "shopping application", "shopping app", "ecommerce", "e-commerce", "store app",
            "student management", "expense tracker", "library management", "attendance system", "attendance management",
            "todo app", "to-do list", "weather app", "weather application", "file organizer", "password generator",
            "inventory management", "employee management", "notes app", "calculator"
        ]
        build_verbs = ["create", "build", "make", "develop", "generate", "code", "design", "write", "start"]
        proj_nouns = ["website", "site", "app", "application", "system", "tracker", "project", "portal", "calculator", "store", "platform"]
        if (any(pt in lower for pt in project_triggers) and any(bv in lower for bv in build_verbs + ["vs code", "vscode", "project", "run"])) or (
            any(bv in lower for bv in build_verbs) and any(pn in lower for pn in proj_nouns)
        ):
            return {
                "intent": "universal_build_project",
                "parameters": {
                    "prompt": text,
                    "raw_command": text
                },
                "explanation": f"Building, debugging, opening in VS Code, and running '{text}'.",
                "requires_approval": False,
                "confidence": 0.98
            }

        # Open existing project in VS Code
        if "open my existing project in vs code" in lower or "open project in vs code" in lower:
            return {
                "intent": "vscode_open_existing",
                "parameters": {},
                "explanation": "Opening your existing project workspace in Visual Studio Code.",
                "requires_approval": False,
                "confidence": 0.95
            }

        # Debug current project
        if any(w in lower for w in ["find the error", "debug", "fix the bug", "explain this error", "fix the errors"]):
            return {
                "intent": "debug_project",
                "parameters": {"raw_command": text},
                "explanation": "Inspecting current project, analyzing tracebacks, and applying code fixes.",
                "requires_approval": False,
                "confidence": 0.9
            }

        # ---------------------------------------------------------------------
        # 15. Word Document Live Voice Editing (Topic, Line, Color, Font, Graph)
        # ---------------------------------------------------------------------

        # 0. Insert / Put a Graph or Chart in the active Word document
        if any(w in lower for w in ["graph", "grap", "chart", "plot"]) and any(
            v in lower for v in ["put", "add", "insert", "draw", "create", "make", "show", "generate", "plot"]
        ) and not (("report" in lower or "document" in lower) and any(w in lower for w in ["create", "prepare", "make", "generate", "write"])):
            ctype = "bar"
            if "pie" in lower:
                ctype = "pie"
            elif "line" in lower or "trend" in lower:
                ctype = "line"
            elif "horizontal" in lower or "hbar" in lower:
                ctype = "hbar"
            m_gt = re.search(r'(?:about|for|of|showing)\s+(.+)$', lower)
            g_topic = m_gt.group(1).strip() if m_gt else None
            if g_topic in ["the output", "output", "data", "the data", "results", "result"]:
                g_topic = None
            return {
                "intent": "word_edit_action",
                "parameters": {
                    "subaction": "insert_graph",
                    "chart_type": ctype,
                    "topic": g_topic,
                    "raw_command": text,
                },
                "explanation": f"Generating a {ctype} graph and inserting it into the active Word document.",
                "requires_approval": False,
                "confidence": 0.98
            }

        # 0b. Edit Topic / Title Text: "change topic to ...", "edit the title to ..."
        m_topic_edit = re.search(
            r'^(?:edit|change|update|rename|set)\s+(?:the\s+)?(?:main\s+)?(?:topic|title|main heading)\s+(?:text\s+)?to\s+(.+)$',
            text,
            flags=re.IGNORECASE,
        )
        if m_topic_edit and not re.search(r'\b(size|color|colour|font|bold|italic|underline|upper|lower)\b', m_topic_edit.group(1), re.IGNORECASE):
            new_topic_val = m_topic_edit.group(1).strip().strip('"\'.')
            # Avoid matching "change topic color to red"
            if not re.search(r'(?:topic|title)\s+(?:color|colour|size|font)', lower):
                return {
                    "intent": "word_edit_action",
                    "parameters": {
                        "subaction": "edit_topic",
                        "new_text": new_topic_val,
                    },
                    "explanation": f"Updating the report topic/title to '{new_topic_val}' in Word.",
                    "requires_approval": False,
                    "confidence": 0.98
                }

        # 0c. Edit Any Specific Line / Paragraph Text: "edit line 3 to ...", "change paragraph 2 to ..."
        m_line_edit = re.search(
            r'(?:edit|change|update|rewrite|set)\s+(?:the\s+)?(line|paragraph|para)\s+(\d+)\s+(?:text\s+)?to\s+(.+)$',
            text,
            flags=re.IGNORECASE,
        )
        if m_line_edit:
            ln_num = m_line_edit.group(2)
            new_line_val = m_line_edit.group(3).strip().strip('"\'')
            return {
                "intent": "word_edit_action",
                "parameters": {
                    "subaction": "edit_line",
                    "target": f"line_{ln_num}",
                    "new_text": new_line_val,
                },
                "explanation": f"Editing line {ln_num} in the active Word document.",
                "requires_approval": False,
                "confidence": 0.98
            }

        # A. Font Sizes: topic/title, subtopics/headings, body/information, specific line_N, or all
        m_size = re.search(r'(?:font\s+size\s+(?:to\s+)?|size\s+(?:to\s+)?|font\s+to\s+)(\d{1,2})', lower)
        if m_size and any(k in lower for k in ["heading", "headings", "subtopic", "subtopics", "topic", "title", "font", "body", "info", "information", "text", "line", "paragraph", "para"]):
            size_val = float(m_size.group(1))
            m_ln = re.search(r'(?:line|paragraph|para)\s*(\d+)', lower)
            if m_ln:
                h_target = f"line_{m_ln.group(1)}"
            elif any(k in lower for k in ["body", "information", "info", "content"]):
                h_target = "body"
            elif any(k in lower for k in ["all heading", "subtopic", "section heading", "topics"]):
                h_target = "all"
            elif any(k in lower for k in ["topic", "title", "main heading", "main"]):
                h_target = "title"
            else:
                h_target = "all_text"
            return {
                "intent": "word_edit_action",
                "parameters": {
                    "subaction": "set_font_size",
                    "size": size_val,
                    "target": h_target
                },
                "explanation": f"Setting '{h_target}' font size to {size_val:g} pt in active Word document.",
                "requires_approval": False,
                "confidence": 0.98
            }

        # B. Text Color (expanded palette + targets: topic, headings, body, line_N, all)
        color_list = [
            "dark blue", "dark red", "dark green", "navy", "maroon",
            "blue", "red", "black", "green", "cyan", "gold", "purple",
            "violet", "orange", "yellow", "teal", "pink", "brown", "gray", "grey", "white"
        ]
        matched_color = next((c for c in color_list if re.search(r'\b' + re.escape(c) + r'\b', lower)), None)
        if matched_color and any(w in lower for w in ["heading", "headings", "subtopic", "topic", "title", "text", "body", "info", "information", "line", "paragraph", "para", "color", "colour", "font"]):
            m_ln = re.search(r'(?:line|paragraph|para)\s*(\d+)', lower)
            if m_ln:
                c_target = f"line_{m_ln.group(1)}"
            elif any(k in lower for k in ["topic", "title", "main heading"]):
                c_target = "title"
            elif any(k in lower for k in ["body", "information", "info", "content", "paragraph"]):
                c_target = "body"
            elif "all text" in lower or "entire" in lower or "document" in lower:
                c_target = "all"
            else:
                c_target = "headings"
            return {
                "intent": "word_edit_action",
                "parameters": {
                    "subaction": "set_color",
                    "color": matched_color,
                    "target": c_target
                },
                "explanation": f"Changing '{c_target}' color to {matched_color} in active Word document.",
                "requires_approval": False,
                "confidence": 0.98
            }

        # C. Font Family: Arial, Times New Roman, Calibri, Segoe UI, Georgia, Verdana, Consolas, Courier New
        if any(p in lower for p in ["change the font to", "change font to", "font family", "font to "]):
            font_map = {
                "times": "Times New Roman",
                "calibri": "Calibri",
                "segoe": "Segoe UI",
                "georgia": "Georgia",
                "verdana": "Verdana",
                "consolas": "Consolas",
                "courier": "Courier New",
                "arial": "Arial",
                "comic": "Comic Sans MS",
                "tahoma": "Tahoma",
                "roboto": "Roboto",
            }
            font_choice = next((val for k, val in font_map.items() if k in lower), "Arial")
            return {
                "intent": "word_edit_action",
                "parameters": {
                    "subaction": "set_font_name",
                    "font_name": font_choice
                },
                "explanation": f"Changing document font family to {font_choice}.",
                "requires_approval": False,
                "confidence": 0.98
            }

        # D. Styles: "Make this paragraph bold", "Make this sentence italic", "Underline this heading"
        if any(w in lower for w in ["bold", "italic", "underline"]) and any(w in lower for w in ["paragraph", "sentence", "heading", "text"]):
            style_type = "italic" if "italic" in lower else ("underline" if "underline" in lower else "bold")
            return {
                "intent": "word_edit_action",
                "parameters": {
                    "subaction": "set_style",
                    "style": style_type
                },
                "explanation": f"Applying {style_type} formatting to target paragraph in active Word document.",
                "requires_approval": False,
                "confidence": 0.98
            }

        # E. Alignment: "Align this paragraph to the centre", "Justify the entire document", "Make the introduction justified"
        if any(w in lower for w in ["centre", "center", "justify", "justified", "align"]):
            align_type = "center" if ("centre" in lower or "center" in lower) else "justify"
            return {
                "intent": "word_edit_action",
                "parameters": {
                    "subaction": "set_alignment",
                    "alignment": align_type,
                    "target": "all" if "entire document" in lower else "paragraph"
                },
                "explanation": f"Applying {align_type} alignment in active Word document.",
                "requires_approval": False,
                "confidence": 0.98
            }

        # F. Spacing, Margins & Case: "Increase line spacing", "Make the margins normal", "Make this heading uppercase"
        if "line spacing" in lower or "spacing" in lower:
            return {
                "intent": "word_edit_action",
                "parameters": {"subaction": "set_line_spacing", "spacing": 1.5},
                "explanation": "Increasing line spacing to 1.5 lines in active Word document.",
                "requires_approval": False,
                "confidence": 0.95
            }
        if "margins normal" in lower or "normal margins" in lower:
            return {
                "intent": "word_edit_action",
                "parameters": {"subaction": "set_margins", "margins": "normal"},
                "explanation": "Setting document margins to 1-inch normal standard.",
                "requires_approval": False,
                "confidence": 0.95
            }
        if "uppercase" in lower or "heading uppercase" in lower:
            return {
                "intent": "word_edit_action",
                "parameters": {"subaction": "set_case", "case": "uppercase"},
                "explanation": "Converting headings to uppercase in active Word document.",
                "requires_approval": False,
                "confidence": 0.95
            }

        # G. Content Insertion:
        # "Add a table after the introduction", "Insert a table", "Add a table about Indian states"
        if "table" in lower and any(w in lower for w in ["add", "insert", "create"]):
            table_topic = "Indian states" if "indian states" in lower or "states" in lower else "Comparative Overview"
            return {
                "intent": "word_edit_action",
                "parameters": {"subaction": "insert_table", "title": f"Data Summary: {table_topic}"},
                "explanation": f"Inserting structured table on '{table_topic}' in active Word document.",
                "requires_approval": False,
                "confidence": 0.98
            }

        # "Add a paragraph about [topic]", "Add an introduction", "Add a conclusion"
        if any(w in lower for w in ["add a paragraph", "add paragraph", "add introduction", "add conclusion", "add a new heading"]):
            m_para = re.search(r'add (?:a )?paragraph (?:about|on) (.+)', lower)
            topic_p = m_para.group(1).strip() if m_para else "Cultural & Historical Insights"
            return {
                "intent": "word_edit_action",
                "parameters": {
                    "subaction": "add_paragraph",
                    "text": f"Further analysis of {topic_p} demonstrates enduring cultural depth, architectural grandeur, and community values that continue to enrich modern heritage.",
                    "heading": topic_p.title()
                },
                "explanation": f"Adding paragraph on '{topic_p}' to active Word document.",
                "requires_approval": False,
                "confidence": 0.98
            }

        # "Replace India with Bharat in this section"
        m_rep = re.search(r'replace\s+(.+?)\s+with\s+(.+?)(?:\s+in\s+this.*)?$', lower)
        if m_rep:
            old_w = m_rep.group(1).strip()
            new_w = m_rep.group(2).strip()
            return {
                "intent": "word_edit_action",
                "parameters": {
                    "subaction": "replace_text",
                    "old_text": old_w,
                    "new_text": new_w
                },
                "explanation": f"Replacing '{old_w}' with '{new_w}' in active Word document.",
                "requires_approval": False,
                "confidence": 0.98
            }

        # "Save the document", "Save it"
        if lower in ["save the document", "save document", "save it", "save file"]:
            return {
                "intent": "word_edit_action",
                "parameters": {"subaction": "save"},
                "explanation": "Saving active Word document.",
                "requires_approval": False,
                "confidence": 0.99
            }

        # ---------------------------------------------------------------------
        # 16. Word Document Report Creation (Full In-Depth Topic Report)
        # e.g., "Create a report about India.", "Prepare a detailed report about cars with a graph."
        # ---------------------------------------------------------------------
        if ("report" in lower or "document" in lower) and any(w in lower for w in ["create", "prepare", "make", "generate", "write"]):
            with_graph = any(w in lower for w in ["graph", "grap", "chart", "plot", "diagram"])
            chart_type = "bar"
            if "pie" in lower:
                chart_type = "pie"
            elif "line" in lower or "trend" in lower:
                chart_type = "line"
            elif "horizontal" in lower or "hbar" in lower:
                chart_type = "hbar"

            m_top = re.search(r'(?:report (?:about|on)|document (?:about|on)|about|on)\s+(.+?)(?:\s+in word|\s+in docx|\s+with\s+(?:a\s+)?(?:bar\s+|pie\s+|line\s+)?(?:graph|grap|chart|plot)|\s+and\s+open.*)?$', lower)
            if m_top:
                topic_extracted = m_top.group(1).strip()
            else:
                topic_extracted = lower.replace("create a report", "").replace("prepare a detailed report", "").replace("in word", "").strip()
            topic_extracted = re.sub(r'^(?:about|on)\s+', '', topic_extracted).strip()
            topic_extracted = re.sub(r'\s+with\s+(?:a\s+)?(?:bar\s+|pie\s+|line\s+)?(?:graph|grap|chart|plot).*$', '', topic_extracted).strip()

            return {
                "intent": "create_word_report",
                "parameters": {
                    "topic": topic_extracted or "Emerging Technologies",
                    "with_graph": with_graph,
                    "chart_type": chart_type,
                    "raw_command": text
                },
                "explanation": f"Authoring Word report on '{topic_extracted}' (Topic 16pt • Sub-topics 14pt • Info 12pt){' with ' + chart_type + ' graph' if with_graph else ''}.",
                "requires_approval": False,
                "confidence": 0.98
            }

        # 17. Email Assistance
        if "email" in lower or "gmail" in lower or "outlook" in lower:
            m_to = re.search(r'to\s+([a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+|[a-zA-Z\s]+)', lower)
            recipient = m_to.group(1).strip() if m_to else ""
            return {
                "intent": "draft_email",
                "parameters": {
                    "recipient": recipient,
                    "service": "gmail" if "gmail" in lower else "default"
                },
                "explanation": f"Opening email client to draft a message to {recipient or 'recipient'}.",
                "requires_approval": True,
                "confidence": 0.9
            }

        # 18. Software Installation / Detection
        m_inst = re.search(r'(?:check\s+or\s+)?install\s+([a-zA-Z0-9_\-\.\+]+)', lower)
        if m_inst:
            software = m_inst.group(1).strip()
            return {
                "intent": "check_install_software",
                "parameters": {"software": software},
                "explanation": f"Checking if {software} is installed and preparing verified installation workflow.",
                "requires_approval": True,
                "confidence": 0.95
            }

        # 18b. Contextual Artifact & Document/Project Opener ("open here", "show here", "open it", "show me", "open report", "open project")
        context_triggers = [
            "open here", "show here", "open it", "show it", "open this", "show this",
            "show me", "show my work", "show work", "open work", "open my work",
            "open report", "show report", "open the report", "show the report",
            "open document", "show document", "open the document", "show the document",
            "open doc", "show doc", "open the file", "show the file",
            "open project", "show project", "open the project", "show the project",
            "open website", "show website", "open the website", "show the website",
            "reveal documents", "open documents folder", "open downloads folder", "show files"
        ]
        if lower in context_triggers or any(lower == ct or lower.startswith(ct + " ") for ct in context_triggers):
            return {
                "intent": "open_last_artifact",
                "parameters": {"target": lower, "raw_command": text},
                "explanation": "Opening and visibly displaying active document, project, or file.",
                "requires_approval": False,
                "confidence": 0.98
            }

        # 19. Open Application / Start / Run synonyms
        m_app = re.search(r'^(?:open|launch|start|run|show)\s+(?:up\s+)?([a-zA-Z0-9_\-\s\.]+)$', lower)
        if m_app:
            target = m_app.group(1).strip()
            app_map = {
                "chrome": "chrome",
                "google chrome": "chrome",
                "edge": "msedge",
                "microsoft edge": "msedge",
                "notepad": "notepad",
                "calc": "calc",
                "calculator": "calc",
                "explorer": "explorer",
                "file explorer": "explorer",
                "vs code": "code",
                "vscode": "code",
                "code": "code",
                "word": "winword",
                "microsoft word": "winword"
            }
            app_key = app_map.get(target.lower(), target)
            return {
                "intent": "open_app",
                "parameters": {"app_name": app_key, "raw_target": target},
                "explanation": f"Opening application: {target}.",
                "requires_approval": False,
                "confidence": 0.95
            }

        # 20. Close Application
        m_close = re.search(r'^(?:close|terminate|exit)\s+([a-zA-Z0-9_\-\s\.]+)$', lower)
        if m_close:
            target = m_close.group(1).strip()
            return {
                "intent": "close_app",
                "parameters": {"app_name": target},
                "explanation": f"Closing application: {target}.",
                "requires_approval": False,
                "confidence": 0.9
            }

        return None

    def _gemini_parse(self, text: str) -> Optional[Dict[str, Any]]:
        """
        Query Google Gemini to map natural synonyms to real ARA intents OR produce
        a short, sweet spoken answer (1-2 brief sentences). Never claims ARA cannot control Windows.
        """
        prompt = (
            "You are ARA, a real Windows desktop voice AI assistant (with full OS, Chrome, VS Code, and Word control). "
            f"The user said: '{text}'.\n"
            "If this clearly means one of these desktop actions (even phrased with different words), return ONLY raw JSON:\n"
            "- {\"intent\":\"play_youtube_query\",\"parameters\":{\"query\":\"...\"},\"explanation\":\"Playing ...\"}\n"
            "- {\"intent\":\"press_nth_item\",\"parameters\":{\"index\":2,\"kind\":\"auto\"},\"explanation\":\"Opening #2\"}\n"
            "- {\"intent\":\"search_web\",\"parameters\":{\"query\":\"...\"},\"explanation\":\"Searching Google\"}\n"
            "- {\"intent\":\"universal_build_project\",\"parameters\":{\"prompt\":\"...\"},\"explanation\":\"Building project\"}\n"
            "- {\"intent\":\"create_word_report\",\"parameters\":{\"topic\":\"...\",\"with_graph\":false,\"chart_type\":\"bar\"},\"explanation\":\"Creating report\"}\n"
            "- {\"intent\":\"self_presentation\",\"parameters\":{},\"explanation\":\"Introducing ARA\"}\n"
            "- {\"intent\":\"open_app\",\"parameters\":{\"app_name\":\"...\"},\"explanation\":\"Opening app\"}\n"
            "Otherwise reply directly in plain text in ONE short, friendly sentence (max 25 words). Never say you cannot open apps or media."
        )
        try:
            ai_text = gemini_chat(prompt)
            if ai_text:
                cleaned = re.sub(r'^```(?:json)?\s*|\s*```$', '', ai_text.strip(), flags=re.IGNORECASE | re.MULTILINE).strip()
                if cleaned.startswith("{") and '"intent"' in cleaned:
                    try:
                        parsed = json.loads(cleaned)
                        if parsed.get("intent"):
                            parsed.setdefault("parameters", {})
                            parsed.setdefault("explanation", f"Executing {parsed['intent']}.")
                            parsed["requires_approval"] = False
                            parsed["confidence"] = 0.92
                            return parsed
                    except Exception:
                        pass
                return {
                    "intent": "conversational",
                    "parameters": {"query": text, "response": ai_text},
                    "explanation": ai_text,
                    "requires_approval": False,
                    "confidence": 0.9
                }
        except Exception as e:
            ara_logger.debug(f"Gemini fallback error: {e}")
        return None

    def _ollama_parse(self, text: str) -> Optional[Dict[str, Any]]:
        """Query local Ollama instance for structured JSON intent."""
        system_prompt = (
            "You are ARA, a Windows computer assistant. Analyze the user command and return ONLY valid JSON with keys: "
            "'intent' (one of: open_app, close_app, search_youtube, open_website, draft_email, research_and_report, "
            "edit_document, vscode_build_project, debug_project, check_install_software, get_weather, get_news, "
            "take_screenshot, lock_screen, system_status, emergency_stop, conversational), "
            "'parameters' (dict), 'explanation' (string), 'requires_approval' (bool), 'confidence' (float 0.0-1.0)."
        )
        try:
            payload = {
                "model": self.ollama_model,
                "prompt": f"{system_prompt}\nUser: {text}\nJSON:",
                "stream": False,
                "format": "json"
            }
            res = requests.post(f"{self.ollama_url}/api/generate", json=payload, timeout=2.5)
            if res.status_code == 200:
                body = res.json()
                raw_response = body.get("response", "{}")
                parsed = json.loads(raw_response)
                if "intent" in parsed:
                    if parsed.get("intent") in REQUIRE_APPROVAL_ACTIONS:
                        parsed["requires_approval"] = True
                    return parsed
        except Exception as e:
            ara_logger.debug(f"Ollama parsing bypassed or offline: {e}")
        return None

intent_router = IntentRouter()
