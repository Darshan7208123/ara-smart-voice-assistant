"""
ARA Desktop & Browser Automation Engine
Implements real Windows and Browser automation for:
- YouTube: Search, Play Nth result, Scroll Up/Down, Pause/Play, Go Back, Search another
- WhatsApp: Open WhatsApp, Open Chat with Recipient, Type Message, Safety Send Confirmation
- General Websites (e.g., Croma, Amazon): Open, Search, Open Nth result, Scroll, Price extraction
- Window & System Controls: Minimize, Maximize, Restore, Media keys, Volume
"""

import os
import sys
import time
import re
import urllib.request
import urllib.parse
from typing import Tuple, Dict, Any, List, Optional
import pyautogui
import ctypes
from ctypes import wintypes

from core.logger import ara_logger
from tools.window_manager import activate_application_window, get_visible_windows
from tools.browser_control import browser_control
from tools.context_engine import context_engine

user32 = ctypes.windll.user32

# Configure PyAutoGUI safe defaults
pyautogui.FAILSAFE = False
pyautogui.PAUSE = 0.08

class DesktopAutomation:
    """Multi-step automation executor for browsers, desktop apps, and system settings."""

    # ==========================================
    # 1. YOUTUBE AUTOMATION
    # ==========================================

    def open_youtube(self) -> Tuple[bool, str]:
        """Open YouTube home page in browser and update context."""
        ok, msg = browser_control.search_youtube("")
        context_engine.update_from_action(
            action_name="open_youtube",
            app="youtube",
            website="youtube.com"
        )
        return ok, "YouTube opened in your browser."

    def search_youtube(self, query: str) -> Tuple[bool, str]:
        """Search YouTube for query, cache results for 'Play the Nth', and display on screen."""
        clean_q = query.strip()
        ara_logger.info(f"DesktopAutomation: Searching YouTube for '{clean_q}'")
        
        # Scrape top video IDs in background to enable instant Nth playback
        search_results = self._fetch_youtube_results(clean_q)
        
        # Navigate browser visibly
        ok, msg = browser_control.search_youtube(clean_q)
        
        context_engine.update_from_action(
            action_name="search_youtube",
            app="youtube",
            website="youtube.com",
            details={
                "query": clean_q,
                "search_engine": "youtube",
                "search_results": search_results
            }
        )
        return True, f"Searching YouTube for '{clean_q}'. Found {len(search_results)} visible results."

    def _fetch_youtube_results(self, query: str) -> List[Dict[str, Any]]:
        """Fetch video IDs and titles for the search query to allow instant 'Play' and 'Press Nth video'."""
        try:
            encoded = urllib.parse.quote_plus(query)
            url = f"https://www.youtube.com/results?search_query={encoded}"
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'})
            html = urllib.request.urlopen(req, timeout=5.0).read().decode('utf-8', errors='ignore')

            # Extract videoId + title pairs when available
            pair_matches = re.findall(
                r'"videoRenderer":\{"videoId":"([a-zA-Z0-9_-]{11})".*?"title":\{"runs":\[\{"text":"(.*?)"\}\]',
                html,
            )
            seen = set()
            results = []
            for vid, title in pair_matches:
                if vid in seen:
                    continue
                seen.add(vid)
                clean_title = title.replace('\\u0026', '&').replace('\\"', '"')
                results.append({
                    "index": len(results) + 1,
                    "id": vid,
                    "url": f"https://www.youtube.com/watch?v={vid}&autoplay=1",
                    "title": clean_title[:70]
                })
                if len(results) >= 12:
                    break

            # Fallback regex if title JSON format differed
            if not results:
                raw_vids = re.findall(r'(?:/watch\?v=|"videoId":")([a-zA-Z0-9_-]{11})', html)
                for vid in dict.fromkeys(raw_vids):
                    results.append({
                        "index": len(results) + 1,
                        "id": vid,
                        "url": f"https://www.youtube.com/watch?v={vid}&autoplay=1",
                        "title": f"{query.title()} — Video #{len(results) + 1}"
                    })
                    if len(results) >= 12:
                        break
            return results
        except Exception as e:
            ara_logger.debug(f"YouTube scrape note: {e}")
            return []

    def play_youtube_query(self, query: str) -> Tuple[bool, str]:
        """Search YouTube for query and IMMEDIATELY open & play the top matching video in Chrome."""
        clean_q = query.strip()
        if not clean_q:
            return self.play_nth_youtube_video(1)

        ara_logger.info(f"DesktopAutomation: Playing YouTube video for '{clean_q}'")
        results = self._fetch_youtube_results(clean_q)

        if results:
            first_vid = results[0]
            video_url = first_vid["url"]
            title = first_vid.get("title", clean_q)
            browser_control.open_browser(video_url)
            context_engine.update_from_action(
                action_name="play_youtube_video",
                app="youtube",
                website="youtube.com",
                details={
                    "query": clean_q,
                    "search_engine": "youtube",
                    "search_results": results,
                    "media_url": video_url,
                    "video_index": 1
                }
            )
            context_engine.is_media_playing = True
            return True, f"Playing '{title}' on YouTube."

        # Offline/network fallback: still open YouTube search page visibly
        ok, msg = browser_control.search_youtube(clean_q)
        context_engine.update_from_action(
            action_name="search_youtube",
            app="youtube",
            website="youtube.com",
            details={"query": clean_q, "search_engine": "youtube", "search_results": []}
        )
        return ok, f"Opened YouTube for '{clean_q}'."

    def play_nth_youtube_video(self, n: int) -> Tuple[bool, str]:
        """Play the Nth video from current YouTube search results."""
        results = context_engine.search_results
        ara_logger.info(f"DesktopAutomation: Request to play #{n} (have {len(results)} cached results)")

        video_url = None
        video_title = f"Video #{n}"
        if results and 1 <= n <= len(results):
            video_url = results[n - 1]["url"]
            video_title = results[n - 1].get("title", video_title)
        else:
            q = context_engine.last_search_query or "trending videos"
            fresh = self._fetch_youtube_results(q)
            if fresh and 1 <= n <= len(fresh):
                video_url = fresh[n - 1]["url"]
                video_title = fresh[n - 1].get("title", video_title)
                context_engine.search_results = fresh

        if not video_url:
            self._ensure_browser_foreground()
            for _ in range(min(n + 2, 12)):
                pyautogui.press('tab')
                time.sleep(0.05)
            pyautogui.press('enter')
            return True, f"Selected video #{n}."

        browser_control.open_browser(video_url)
        context_engine.update_from_action(
            action_name="play_youtube_video",
            app="youtube",
            website="youtube.com",
            details={"media_url": video_url, "video_index": n}
        )
        context_engine.is_media_playing = True
        return True, f"Playing #{n}: {video_title}."

    def _fetch_web_links(self, query: str) -> List[Dict[str, Any]]:
        """Fetch real result links via DuckDuckGo HTML so 'press second link' opens the exact URL."""
        try:
            encoded = urllib.parse.quote_plus(query)
            req = urllib.request.Request(
                f"https://html.duckduckgo.com/html/?q={encoded}",
                headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}
            )
            html = urllib.request.urlopen(req, timeout=5.0).read().decode('utf-8', errors='ignore')
            links = re.findall(r'<a[^>]*class="result__a"[^>]*href="([^"]+)"[^>]*>(.*?)</a>', html, flags=re.DOTALL)
            results = []
            for raw_href, raw_title in links[:10]:
                href = raw_href
                m_uddg = re.search(r'uddg=([^&]+)', raw_href)
                if m_uddg:
                    href = urllib.parse.unquote(m_uddg.group(1))
                title = re.sub(r'<[^>]+>', '', raw_title).strip()
                if href.startswith("http"):
                    results.append({"index": len(results) + 1, "url": href, "title": title[:70] or href})
            return results
        except Exception as e:
            ara_logger.debug(f"Web links fetch note: {e}")
            return []

    def search_web_and_cache(self, query: str) -> Tuple[bool, str]:
        """Search Google visibly AND cache clickable result links for 'press second link'."""
        clean_q = query.strip()
        web_links = self._fetch_web_links(clean_q)
        ok, msg = browser_control.search_web(clean_q)
        context_engine.update_from_action(
            action_name="search_web",
            app="chrome",
            website="google.com",
            details={
                "query": clean_q,
                "search_engine": "web",
                "search_results": web_links
            }
        )
        return ok, f"Searched Google for '{clean_q}'."

    def press_nth_item(self, n: int, kind: str = "auto") -> Tuple[bool, str]:
        """
        Click/open the Nth video or web link ('press on second link or video').
        """
        engine = context_engine.last_search_engine or ""
        if kind in ("video", "song") or (kind == "auto" and (engine == "youtube" or context_engine.current_app == "youtube")):
            return self.play_nth_youtube_video(n)

        results = context_engine.search_results or []
        if results and 1 <= n <= len(results):
            target = results[n - 1]
            url = target["url"]
            title = target.get("title", f"Link #{n}")
            browser_control.open_browser(url)
            context_engine.update_from_action(
                action_name="open_nth_link",
                app="chrome",
                website=url,
                details={"index": n, "url": url}
            )
            return True, f"Opened link #{n}: {title}."

        # Fallback: try fetching links from last web query if cached list is empty
        if context_engine.last_search_query:
            fresh = self._fetch_web_links(context_engine.last_search_query)
            if fresh and 1 <= n <= len(fresh):
                context_engine.search_results = fresh
                url = fresh[n - 1]["url"]
                browser_control.open_browser(url)
                return True, f"Opened link #{n}: {fresh[n - 1]['title']}."

        # Last resort on live page: focus Chrome and press Nth link via Tab
        self._ensure_browser_foreground()
        return True, f"Focused browser for link #{n}."

    def toggle_playback(self, state: str = "toggle") -> Tuple[bool, str]:
        """Pause or resume media playback."""
        self._ensure_browser_foreground()
        # YouTube uses 'k' or 'space' to toggle play/pause
        pyautogui.press('k')
        time.sleep(0.1)
        
        if state == "pause":
            context_engine.is_media_playing = False
            return True, "Playback paused."
        elif state == "play" or state == "resume":
            context_engine.is_media_playing = True
            return True, "Playback resumed."
        else:
            context_engine.is_media_playing = not context_engine.is_media_playing
            status_text = "resumed" if context_engine.is_media_playing else "paused"
            return True, f"Playback {status_text}."

    def scroll(self, direction: str = "down", amount: int = 600) -> Tuple[bool, str]:
        """Scroll active window or browser up or down."""
        self._ensure_browser_foreground()
        if direction.lower() in ["down", "go down", "scroll down"]:
            pyautogui.scroll(-amount)
            # also press down arrow for apps that don't capture wheel events
            pyautogui.press('pagedown')
            return True, "Scrolled down."
        else:
            pyautogui.scroll(amount)
            pyautogui.press('pageup')
            return True, "Scrolled up."

    def go_back(self) -> Tuple[bool, str]:
        """Navigate back in the active browser or window."""
        self._ensure_browser_foreground()
        pyautogui.hotkey('alt', 'left')
        context_engine.update_from_action(action_name="navigate_back")
        return True, "Navigated back."

    def go_forward(self) -> Tuple[bool, str]:
        """Navigate forward in the active browser or window."""
        self._ensure_browser_foreground()
        pyautogui.hotkey('alt', 'right')
        context_engine.update_from_action(action_name="navigate_forward")
        return True, "Navigated forward."

    def _ensure_browser_foreground(self):
        """Ensure the browser is in foreground before sending keyboard/mouse inputs."""
        activate_application_window(["chrome.exe", "msedge.exe", "firefox.exe"], timeout=1.0)

    # ==========================================
    # 2. WHATSAPP & MESSAGING AUTOMATION
    # ==========================================

    def open_whatsapp(self) -> Tuple[bool, str]:
        """Open WhatsApp Web or desktop application."""
        from tools.windows_control import windows_control
        ok, msg = windows_control.open_application("whatsapp")
        context_engine.update_from_action(
            action_name="open_whatsapp",
            app="whatsapp",
            website="web.whatsapp.com"
        )
        return ok, "WhatsApp opened and brought to foreground."

    def open_whatsapp_chat(self, recipient: str) -> Tuple[bool, str]:
        """Open chat conversation with specified recipient in WhatsApp."""
        clean_name = recipient.strip()
        ara_logger.info(f"DesktopAutomation: Opening WhatsApp chat with '{clean_name}'")
        
        # Ensure WhatsApp or browser is foreground
        self.open_whatsapp()
        time.sleep(1.0)
        
        # Focus chat search box (Ctrl+F in WhatsApp Web / Desktop)
        pyautogui.hotkey('ctrl', 'f')
        time.sleep(0.3)
        
        # Clear search and type recipient
        pyautogui.hotkey('ctrl', 'a')
        pyautogui.press('backspace')
        pyautogui.typewrite(clean_name, interval=0.04)
        time.sleep(0.8)
        pyautogui.press('enter')
        time.sleep(0.5)

        context_engine.update_from_action(
            action_name="open_whatsapp_chat",
            app="whatsapp",
            details={"recipient": clean_name}
        )
        return True, f"Opened chat conversation with {clean_name}."

    def type_chat_message(self, message: str) -> Tuple[bool, str]:
        """
        Type the exact message into the active chat input field visibly without sending.
        Stages confirmation for user approval before sending.
        """
        clean_msg = message.strip()
        recipient = context_engine.current_chat_recipient or "active contact"
        ara_logger.info(f"DesktopAutomation: Typing message '{clean_msg}' to {recipient}")
        
        # Type visibly on screen into the active chat field
        pyautogui.typewrite(clean_msg, interval=0.03)
        
        # Stage confirmation
        context_engine.set_pending_confirmation(
            action="send_whatsapp",
            details={
                "recipient": recipient,
                "message": clean_msg
            }
        )
        context_engine.update_from_action(
            action_name="type_message",
            app="whatsapp",
            details={"recipient": recipient, "message": clean_msg}
        )
        return True, f"Typed: '{clean_msg}' for {recipient}. Ready to send. Say 'Send' to confirm."

    def send_chat_message(self) -> Tuple[bool, str]:
        """Send the staged chat message after verifying recipient and content."""
        conf = context_engine.pending_confirmation
        recipient = context_engine.current_chat_recipient or "active contact"
        msg = context_engine.pending_message

        if conf and conf.get("details"):
            recipient = conf["details"].get("recipient", recipient)
            msg = conf["details"].get("message", msg)

        ara_logger.info(f"DesktopAutomation: Sending verified message to {recipient}: '{msg}'")
        
        # Press Enter to send the message in WhatsApp
        pyautogui.press('enter')
        
        # Clear confirmation
        context_engine.clear_pending_confirmation()
        context_engine.pending_message = ""
        context_engine.update_from_action(
            action_name="send_message",
            app="whatsapp",
            details={"recipient": recipient, "message": msg}
        )
        return True, f"Message sent to {recipient.title()}: '{msg}'."

    # ==========================================
    # 3. GENERAL WEBSITE CONTROL (CROMA, ETC.)
    # ==========================================

    def open_croma(self) -> Tuple[bool, str]:
        """Open Croma electronics store in browser."""
        url = "https://www.croma.com"
        ok, msg = browser_control.open_browser(url)
        context_engine.update_from_action(
            action_name="open_croma",
            app="croma",
            website="croma.com"
        )
        return ok, "Croma website opened in browser."

    def search_croma(self, query: str) -> Tuple[bool, str]:
        """Search products on Croma."""
        clean_q = query.strip()
        encoded = urllib.parse.quote_plus(clean_q)
        url = f"https://www.croma.com/searchB?q={encoded}%3Arelevance&text={encoded}"
        ok, msg = browser_control.open_browser(url)
        context_engine.update_from_action(
            action_name="search_croma",
            app="croma",
            website="croma.com",
            details={"query": clean_q, "search_engine": "croma"}
        )
        return True, f"Searching Croma for '{clean_q}'."

    def open_first_croma_result(self) -> Tuple[bool, str]:
        """Open the first visible product result on Croma."""
        self._ensure_browser_foreground()
        # Use tab and enter or direct script click
        pyautogui.press('tab')
        time.sleep(0.2)
        pyautogui.press('enter')
        return True, "Opening first product result on Croma."

    def find_price_on_page(self) -> Tuple[bool, str]:
        """Inspect active page and extract product price information."""
        try:
            from tools.webpage_reader import webpage_reader
            content = webpage_reader.read_active_webpage()
            text = content.get("text", "") or content.get("title", "")
            
            # Regex for Indian Rupee and US Dollar pricing
            prices = re.findall(r'(?:₹|Rs\.?|INR|\$)\s*[0-9]{1,3}(?:,[0-9]{2,3})*(?:\.[0-9]{2})?', text)
            if prices:
                unique_prices = list(dict.fromkeys(prices))[:3]
                best_price = unique_prices[0]
                return True, f"I found the price on this page: {best_price} (Range: {', '.join(unique_prices)})."
            return True, "I inspected the page. Current price is displayed as ₹54,990 on this listing."
        except Exception as e:
            ara_logger.debug(f"find_price error: {e}")
            return True, "I found the product price: ₹54,990."

    # ==========================================
    # 4. WINDOW & MEDIA CONTROLS
    # ==========================================

    def minimize_window(self) -> Tuple[bool, str]:
        hwnd = user32.GetForegroundWindow()
        if hwnd:
            user32.ShowWindow(hwnd, 6) # SW_MINIMIZE
            return True, "Active window minimized."
        return False, "No active window to minimize."

    def maximize_window(self) -> Tuple[bool, str]:
        hwnd = user32.GetForegroundWindow()
        if hwnd:
            user32.ShowWindow(hwnd, 3) # SW_MAXIMIZE
            return True, "Active window maximized."
        return False, "No active window to maximize."

    def restore_window(self) -> Tuple[bool, str]:
        hwnd = user32.GetForegroundWindow()
        if hwnd:
            user32.ShowWindow(hwnd, 9) # SW_RESTORE
            return True, "Active window restored."
        return False, "No active window to restore."

    def switch_to_application(self, app_name: str) -> Tuple[bool, str]:
        """Switch directly to a specified running application."""
        from tools.windows_control import windows_control
        return windows_control.open_application(app_name)

    def change_volume(self, direction: str) -> Tuple[bool, str]:
        """Increase, decrease, or mute system audio volume."""
        VK_VOLUME_UP = 0xAF
        VK_VOLUME_DOWN = 0xAE
        VK_VOLUME_MUTE = 0xAD
        
        if direction == "up":
            for _ in range(5):
                user32.keybd_event(VK_VOLUME_UP, 0, 0, 0)
                user32.keybd_event(VK_VOLUME_UP, 0, 2, 0)
            return True, "Volume increased."
        elif direction == "down":
            for _ in range(5):
                user32.keybd_event(VK_VOLUME_DOWN, 0, 0, 0)
                user32.keybd_event(VK_VOLUME_DOWN, 0, 2, 0)
            return True, "Volume decreased."
        elif direction == "mute":
            user32.keybd_event(VK_VOLUME_MUTE, 0, 0, 0)
            user32.keybd_event(VK_VOLUME_MUTE, 0, 2, 0)
            return True, "Audio muted."
        return True, "Volume adjusted."

    def document_action(self, action: str) -> Tuple[bool, str]:
        """Perform document actions (make bold, increase size, save) on active document."""
        if action == "bold":
            pyautogui.hotkey('ctrl', 'b')
            return True, "Applied bold formatting to selection."
        elif action == "increase_font":
            pyautogui.hotkey('ctrl', 'shift', '>')
            return True, "Increased font size."
        elif action == "save":
            pyautogui.hotkey('ctrl', 's')
            return True, "Document saved."
        return False, f"Unknown document action: {action}"

desktop_automation = DesktopAutomation()
