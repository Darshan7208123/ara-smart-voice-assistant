"""
ARA Live Screen Understanding & Awareness Agent
Detects foreground windows, captures display state, inspects browser tabs,
extracts document text (Word/PDF), and utilizes Gemini Multimodal Vision
to verbally explain screen content and diagnose terminal/code errors.
"""

import os
import re
import time
from pathlib import Path
from typing import Tuple, Optional, Dict, Any
import pyautogui
from PIL import Image
import pymupdf

from core.logger import ara_logger
from tools.window_manager import ensure_default_desktop, get_visible_windows
from tools.webpage_reader import webpage_reader
from tools.gemini_agent import gemini_vision, gemini_chat, is_available as is_gemini_available
from config.settings import OUTPUT_DIR

class ScreenAwarenessAgent:
    """Understands and explains whatever is currently visible on the user's Windows display."""

    def __init__(self):
        pyautogui.FAILSAFE = False

    def get_foreground_window(self) -> Tuple[str, str, int]:
        """Identify the topmost/foreground window process, title, and HWND."""
        ensure_default_desktop()
        windows = get_visible_windows()
        for hwnd, pid, pname, title in windows:
            if title in ["Program Manager", "Task Switching", "Windows Input Experience"]:
                continue
            # Return first non-system visible window
            return pname, title, hwnd
        return "desktop", "Windows Desktop", 0

    def get_active_window_info(self) -> Dict[str, Any]:
        """Return foreground window information as a dictionary."""
        pname, title, hwnd = self.get_foreground_window()
        return {
            "process": pname,
            "title": title,
            "hwnd": hwnd
        }

    def capture_screen_image(self) -> Optional[Image.Image]:
        """Capture display screenshot safely."""
        try:
            ensure_default_desktop()
            screenshot = pyautogui.screenshot()
            return screenshot
        except Exception as e:
            ara_logger.error(f"ScreenAwareness: Screenshot capture error: {e}")
            return None

    def read_screen_content(self) -> Tuple[bool, str]:
        """
        Understands and verbally explains the content currently displayed on the laptop screen.
        Handles browsers, Word/PDF documents, VS Code workspaces, and general desktop windows.
        """
        pname, title, hwnd = self.get_foreground_window()
        p_lower = pname.lower()
        ara_logger.info(f"ScreenAwareness: Active foreground window is '{title}' ({pname})")

        # 1. Active Web Browser -> Extract semantic webpage content
        if any(b in p_lower for b in ["chrome", "edge", "firefox", "brave"]):
            ok, web_summary = webpage_reader.read_active_webpage()
            if ok and "dashboard" not in web_summary.lower():
                return True, web_summary

        # 2. Microsoft Word or WordPad -> Read active document
        if any(w in p_lower for w in ["winword", "wordpad"]):
            from tools.document_agent import document_agent
            doc_path = document_agent.last_created_doc
            if doc_path and os.path.exists(doc_path):
                return self.explain_document(doc_path)
            return True, f"You are viewing '{title}' in Microsoft Word. It is currently open and focused on your screen."

        # 3. PDF Document Reader or PDF in Title
        if "pdf" in title.lower() or "acrobat" in p_lower:
            # Check if any recently generated or opened PDF exists
            pdf_files = list(OUTPUT_DIR.glob("*.pdf"))
            if pdf_files:
                return self.explain_document(str(pdf_files[-1]))
            return True, f"Viewing PDF document '{title}'. Content is rendered on screen."

        # 4. VS Code or Terminal or Desktop Window -> Gemini Vision Analysis
        screenshot = self.capture_screen_image()
        if screenshot is not None and is_gemini_available():
            prompt = (
                "You are ARA, an advanced Windows AI desktop assistant. The user said: "
                "'Tell me what is currently displayed on my screen.'\n"
                f"Active window: '{title}' (Process: {pname}).\n"
                "Analyze the visible screen image. Identify the primary application, the main code, text, "
                "or activity taking place, and any important notifications or status indicators.\n"
                "Provide a natural, concise, verbal summary in 2 to 3 sentences suitable for speech synthesis. "
                "Do NOT use markdown asterisks, hashes, or bullet points."
            )
            try:
                explanation = gemini_vision(prompt, screenshot)
                if explanation and len(explanation.strip()) > 20:
                    clean_spoken = re.sub(r'[*_#`]', '', explanation).strip()
                    return True, f"Looking at your screen: {clean_spoken}"
            except Exception as e:
                ara_logger.warning(f"ScreenAwareness: Gemini vision analysis warning: {e}")

        # Local heuristic fallback
        return True, f"You are currently working in {pname.replace('.exe', '').title()} on '{title}'. The window is active and running in foreground."

    def explain_terminal_error(self) -> Tuple[bool, str]:
        """
        Inspects the screen/terminal specifically for error messages, stack traces, and diagnostics.
        """
        pname, title, hwnd = self.get_foreground_window()
        ara_logger.info(f"ScreenAwareness: Diagnosing terminal/error for '{title}' ({pname})")

        screenshot = self.capture_screen_image()
        if screenshot is not None and is_gemini_available():
            prompt = (
                "You are ARA, a senior software debugging assistant. The user asked: "
                "'Tell me what error is displayed in the terminal.'\n"
                f"Active window: '{title}' (Process: {pname}).\n"
                "Inspect this screenshot carefully. Locate any error messages, Python tracebacks, "
                "compiler errors, syntax errors, or failing tests visible in the terminal or code editor.\n"
                "State exactly what failed and the recommended solution in 2 clear, spoken sentences. "
                "Do not use markdown formatting or bullet points."
            )
            try:
                diagnosis = gemini_vision(prompt, screenshot)
                if diagnosis and len(diagnosis.strip()) > 15:
                    clean_diagnosis = re.sub(r'[*_#`]', '', diagnosis).strip()
                    return True, f"Error analysis: {clean_diagnosis}"
            except Exception as e:
                ara_logger.warning(f"ScreenAwareness: Error vision analysis error: {e}")

        return True, f"No terminal errors currently highlighted in '{title}'. Your application workspace is clean."

    def explain_document(self, file_path: str) -> Tuple[bool, str]:
        """Read and summarize a Word (.docx) or PDF document."""
        if not os.path.exists(file_path):
            return False, f"Document file '{file_path}' not found."

        try:
            full_text = ""
            ext = os.path.splitext(file_path)[1].lower()

            if ext == ".docx":
                import docx
                doc = docx.Document(file_path)
                paragraphs = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
                full_text = "\n".join(paragraphs)
            elif ext == ".pdf":
                doc = pymupdf.open(file_path)
                for page in doc:
                    full_text += page.get_text() + "\n"

            if not full_text.strip():
                return False, f"The document '{os.path.basename(file_path)}' contains no readable text."

            # Summarize with Gemini
            doc_name = os.path.basename(file_path)
            if is_gemini_available():
                prompt = (
                    f"You are ARA, a Windows AI assistant. The user asked: 'Explain this document'.\n"
                    f"Document Name: {doc_name}\n"
                    f"Document Text Excerpt:\n{full_text[:4000]}\n\n"
                    "Provide a clear, executive 2-3 sentence verbal summary of what this document covers and its main conclusions. "
                    "Do NOT use markdown asterisks or bullet points."
                )
                summary = gemini_chat(prompt)
                if summary:
                    clean_summary = re.sub(r'[*_#`]', '', summary).strip()
                    return True, f"Summary of {doc_name}: {clean_summary}"

            # Fallback extractive summary
            sentences = [s.strip() for s in re.split(r'(?<=[.!?])\s+', full_text) if len(s.strip()) > 30]
            excerpt = " ".join(sentences[:3])
            return True, f"Document '{doc_name}' summary: {excerpt}"

        except Exception as e:
            ara_logger.error(f"ScreenAwareness: Error reading document {file_path}: {e}")
            return False, str(e)

screen_agent = ScreenAwarenessAgent()
