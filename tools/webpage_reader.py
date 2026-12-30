"""
ARA Webpage Reader Agent
Inspects active browser tabs (Google Chrome / Microsoft Edge), extracts clean semantic article text using
trafilatura and BeautifulSoup, and generates concise AI spoken summaries via Google Gemini.
"""

import re
import urllib.parse
from typing import Tuple, Optional, Dict, Any
import requests
from bs4 import BeautifulSoup
import trafilatura

from core.logger import ara_logger
from tools.window_manager import ensure_default_desktop, get_visible_windows
from tools.gemini_agent import gemini_chat, is_available as is_gemini_available

class WebpageReader:
    """Extracts, parses, and summarizes the contents of the currently active browser tab."""

    def __init__(self):
        self.headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            )
        }

    def get_active_browser_url(self) -> Tuple[Optional[str], Optional[str], Optional[str]]:
        """
        Locates the active or foremost browser window (Edge or Chrome),
        reads the address bar using Windows UI Automation, and returns (url, browser_name, page_title).
        """
        ensure_default_desktop()
        # Import uiautomation lazily after thread desktop is set
        import uiautomation as auto

        windows = get_visible_windows()
        browser_windows = []

        for hwnd, pid, pname, title in windows:
            p_lower = pname.lower()
            if any(b in p_lower for b in ["chrome", "msedge", "edge", "brave", "firefox"]):
                browser_windows.append((hwnd, pid, pname, title))

        if not browser_windows:
            return None, None, None

        # Inspect candidate browser windows
        for hwnd, pid, pname, title in browser_windows:
            try:
                ctrl = auto.ControlFromHandle(hwnd)
                edit = ctrl.EditControl(searchDepth=12)
                if edit.Exists(0.8):
                    val = edit.GetValuePattern().Value
                    if val and val.strip():
                        raw_url = val.strip()
                        # Skip ARA HUD itself if other pages exist
                        if ("127.0.0.1:5000" in raw_url or "localhost:5000" in raw_url) and len(browser_windows) > 1:
                            continue

                        # Format URL
                        if not raw_url.startswith("http://") and not raw_url.startswith("https://"):
                            final_url = f"https://{raw_url}"
                        else:
                            final_url = raw_url

                        bname = "Google Chrome" if "chrome" in pname.lower() else "Microsoft Edge"
                        return final_url, bname, title
            except Exception as e:
                ara_logger.debug(f"Error inspecting browser window HWND {hwnd}: {e}")

        # Fallback to the first found browser window title if address bar reading was blocked
        hwnd, pid, pname, title = browser_windows[0]
        bname = "Google Chrome" if "chrome" in pname.lower() else "Microsoft Edge"
        return None, bname, title

    def fetch_page_content(self, url: str) -> Tuple[bool, str, str]:
        """
        Downloads the HTML from the target URL and extracts clean article text.
        Returns (success, page_title, clean_text).
        """
        try:
            # First try trafilatura's built-in fast fetcher
            downloaded = trafilatura.fetch_url(url)
            html = downloaded

            if not html:
                # Fallback to requests with browser headers
                res = requests.get(url, headers=self.headers, timeout=8)
                if res.status_code == 200:
                    html = res.text

            if not html:
                return False, "", "Could not download webpage content."

            # Extract title using BeautifulSoup
            soup = BeautifulSoup(html, "html.parser")
            page_title = soup.title.string.strip() if soup.title and soup.title.string else url

            # Clean semantic text extraction via trafilatura
            clean_text = trafilatura.extract(
                html,
                include_comments=False,
                include_tables=True,
                no_fallback=False
            )

            # Fallback to BeautifulSoup paragraph extraction if trafilatura extracted nothing
            if not clean_text or len(clean_text.strip()) < 50:
                paragraphs = [p.get_text().strip() for p in soup.find_all("p") if len(p.get_text().strip()) > 30]
                clean_text = "\n\n".join(paragraphs)

            if not clean_text or len(clean_text.strip()) < 30:
                return False, page_title, "Webpage contains minimal readable text or requires user login."

            return True, page_title, clean_text

        except Exception as e:
            ara_logger.error(f"Error fetching page content for {url}: {e}")
            return False, "", str(e)

    def summarize_article(self, title: str, text: str, url: str) -> str:
        """
        Synthesizes a spoken 2-3 sentence executive summary using Google Gemini (or local extractive fallback).
        """
        clean_excerpt = text[:4000]

        if is_gemini_available():
            prompt = (
                f"You are ARA, a Windows desktop AI voice assistant. The user said: 'Hi ARA, read this page'.\n"
                f"Page URL: {url}\n"
                f"Page Title: {title}\n"
                f"Extracted Article Text:\n{clean_excerpt}\n\n"
                f"Provide a concise, professional 2-3 sentence verbal summary of what this webpage is about. "
                f"Focus on the main conclusion or core facts. Do NOT use bullet points, asterisks, or markdown symbols."
            )
            try:
                summary = gemini_chat(prompt)
                if summary and len(summary.strip()) > 20:
                    # Clean out markdown symbols for clean TTS reading
                    clean_spoken = re.sub(r'[*_#`]', '', summary).strip()
                    return clean_spoken
            except Exception as e:
                ara_logger.warning(f"Gemini page summarization error: {e}")

        # Local extractive summarization fallback
        sentences = [s.strip() for s in re.split(r'(?<=[.!?])\s+', clean_excerpt) if len(s.strip()) > 40]
        if sentences:
            return f"According to '{title}': " + " ".join(sentences[:3])
        return f"This page covers '{title}'. Content details: {clean_excerpt[:250]}..."

    def read_active_webpage(self) -> Tuple[bool, str]:
        """
        Full end-to-end operation for 'Hi ARA, read this page':
        1. Detect active browser tab URL.
        2. Download & extract clean text.
        3. Summarize with Gemini.
        4. Return clean summary for HUD log and voice output.
        """
        ara_logger.info("WebpageReader: Detecting active browser tab...")
        url, browser_name, win_title = self.get_active_browser_url()

        if not url:
            if win_title:
                return True, f"Active browser window is '{win_title}'. Please navigate to an article or news webpage for me to read."
            return False, "No active web browser window found. Please open a webpage in Google Chrome or Microsoft Edge."

        if "127.0.0.1:5000" in url or "localhost:5000" in url:
            return True, "You are currently viewing the ARA dashboard. Switch to an article or documentation tab for me to read."

        ara_logger.info(f"WebpageReader: Extracting content from '{url}'...")
        ok, title, text = self.fetch_page_content(url)
        if not ok:
            return False, f"Could not read webpage: {text}"

        summary = self.summarize_article(title, text, url)
        response_msg = f"Reading from {browser_name} ({title}): {summary}"
        ara_logger.info(f"WebpageReader: Summary generated successfully.")
        return True, response_msg

webpage_reader = WebpageReader()
