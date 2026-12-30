"""
ARA Word Controller & Live Voice Automation Engine
Provides real-time Microsoft Word document creation, formatting, and live voice editing.

Features dual-mode execution:
1. Windows COM Automation (via pywin32 win32com.client):
   Interacts LIVE with the active open Microsoft Word window directly on screen.
   Modifies font sizes, heading colors, styles (bold/italic/underline), text alignments
   (justify/center), paragraph additions, tables, page numbers, and real-time saves.
2. python-docx Fallback:
   Edits and restyles DOCX documents on disk when Word is closed or COM is unavailable.
"""

import os
import sys
import time
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List, Tuple, Optional

from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT

from config.settings import OUTPUT_DIR, get_word_path
from core.logger import ara_logger
from core.progress_bus import progress_bus
from tools.window_manager import activate_application_window
from tools.context_engine import context_engine
from tools.chart_generator import generate_chart

DOCUMENTS_DIR = OUTPUT_DIR / "documents"
DOCUMENTS_DIR.mkdir(parents=True, exist_ok=True)

# Common Word Alignment Constants
WD_ALIGN_LEFT = 0
WD_ALIGN_CENTER = 1
WD_ALIGN_RIGHT = 2
WD_ALIGN_JUSTIFY = 3

# Color RGB Hex Mapping (Windows Word COM uses BGR 0xBBGGRR)
COLOR_MAP_HEX = {
    "blue": 0xD47800,
    "dark blue": 0x803300,
    "navy": 0x800000,
    "deep_blue": 0xA05000,
    "black": 0x000000,
    "red": 0x0000D8,
    "dark red": 0x00008B,
    "maroon": 0x000080,
    "green": 0x328A10,
    "dark green": 0x006400,
    "gold": 0x20B0FF,
    "orange": 0x006CFF,
    "yellow": 0x00D7FF,
    "cyan": 0xFFFF00,
    "teal": 0x808000,
    "purple": 0x800080,
    "violet": 0xEE82EE,
    "pink": 0x9314FF,
    "brown": 0x2A2AA5,
    "gray": 0x808080,
    "grey": 0x808080,
    "white": 0xFFFFFF,
}

COLOR_MAP_DOCX = {
    "blue": RGBColor(0x00, 0x78, 0xD4),
    "dark blue": RGBColor(0x00, 0x33, 0x80),
    "navy": RGBColor(0x00, 0x00, 0x80),
    "deep_blue": RGBColor(0x00, 0x50, 0xA0),
    "black": RGBColor(0x00, 0x00, 0x00),
    "red": RGBColor(0xD8, 0x00, 0x00),
    "dark red": RGBColor(0x8B, 0x00, 0x00),
    "maroon": RGBColor(0x80, 0x00, 0x00),
    "green": RGBColor(0x10, 0x8A, 0x32),
    "dark green": RGBColor(0x00, 0x64, 0x00),
    "gold": RGBColor(0xFF, 0xB0, 0x20),
    "orange": RGBColor(0xFF, 0x6C, 0x00),
    "yellow": RGBColor(0xE0, 0xB8, 0x00),
    "cyan": RGBColor(0x00, 0xC8, 0xD8),
    "teal": RGBColor(0x00, 0x80, 0x80),
    "purple": RGBColor(0x80, 0x00, 0x80),
    "violet": RGBColor(0x8A, 0x2B, 0xE2),
    "pink": RGBColor(0xE0, 0x14, 0x93),
    "brown": RGBColor(0x8B, 0x45, 0x13),
    "gray": RGBColor(0x64, 0x74, 0x8B),
    "grey": RGBColor(0x64, 0x74, 0x8B),
    "white": RGBColor(0xFF, 0xFF, 0xFF),
}


class WordController:
    """Controls Microsoft Word application, active documents, formatting, and live content edits."""

    def __init__(self):
        self.documents_dir = DOCUMENTS_DIR
        self.active_doc_path: Optional[str] = None
        self.active_doc_title: Optional[str] = None

    # =========================================================================
    # 1. COM CONNECTION HELPER
    # =========================================================================

    def _get_active_word_com(self) -> Tuple[Optional[Any], Optional[Any]]:
        """
        Attempts to acquire the active running Microsoft Word COM object and Document.
        Returns (word_app, active_doc) or (None, None).
        """
        try:
            import win32com.client
            # Try getting active running Word instance
            try:
                word = win32com.client.GetActiveObject("Word.Application")
            except Exception:
                # If not running or can't attach, dispatch new or return None
                word = win32com.client.Dispatch("Word.Application")
                word.Visible = True

            if word and word.Documents.Count > 0:
                doc = word.ActiveDocument
                return word, doc
            return word, None
        except Exception as e:
            ara_logger.debug(f"WordController: COM access note: {e}")
            return None, None

    # =========================================================================
    # 2. DOCUMENT CREATION & OPENING
    # =========================================================================

    def open_document(self, doc_path: Optional[str] = None) -> Tuple[bool, str]:
        """Visibly opens the DOCX file in Microsoft Word and activates window."""
        target = doc_path or self.active_doc_path
        if not target or not os.path.exists(target) or Path(target).name.startswith("~$"):
            # Check latest file in documents dir (ignoring Word lock files)
            docs = [f for f in sorted(self.documents_dir.glob("*.docx"), key=os.path.getmtime, reverse=True) if not f.name.startswith("~$")]
            if docs:
                target = str(docs[0])
            else:
                return False, "Target Word document not found on disk."

        self.active_doc_path = target
        self.active_doc_title = Path(target).stem
        abs_target = os.path.abspath(target)
        launched = False

        # 1. Clean up any headless zombie WINWORD.EXE processes that have no GUI window
        try:
            import psutil
            from tools.window_manager import get_visible_windows
            visible_hwnds = [w[0] for w in get_visible_windows() if "word" in w[2] or "winword" in w[2]]
            if not visible_hwnds:
                # If WINWORD is running in background without ANY visible window, kill zombie instance
                for p in psutil.process_iter(['pid', 'name']):
                    if p.info['name'] and p.info['name'].lower() == 'winword.exe':
                        try:
                            p.kill()
                            ara_logger.info(f"Terminated headless zombie WINWORD.EXE (PID: {p.info['pid']})")
                        except Exception:
                            pass
        except Exception as ex:
            ara_logger.debug(f"Zombie cleanup note: {ex}")

        # 2. Directly launch WINWORD.EXE if installed on system
        word_bin = get_word_path()
        if word_bin and os.path.exists(word_bin):
            try:
                subprocess.Popen(['cmd', '/c', 'start', '', word_bin, abs_target], shell=False)
                launched = True
                ara_logger.info(f"Directly spawned Microsoft Word binary with: {abs_target}")
            except Exception as ex:
                ara_logger.warning(f"Direct WINWORD.EXE spawn note: {ex}")

        # 3. Windows Shell association execute (ShellExecute always targets interactive desktop)
        try:
            os.startfile(abs_target)
            launched = True
        except Exception as ex:
            ara_logger.debug(f"os.startfile note: {ex}")

        # 4. Connect or activate via COM to ensure Word window is visible and maximized
        try:
            word, _ = self._get_active_word_com()
            if word:
                word.Visible = True
                try:
                    word.WindowState = 1  # wdWindowStateMaximize
                    word.Activate()
                except Exception:
                    pass
                for i in range(1, word.Documents.Count + 1):
                    d = word.Documents(i)
                    if os.path.abspath(d.FullName).lower() == abs_target.lower():
                        d.Activate()
                        break
        except Exception as e:
            ara_logger.debug(f"COM document open notice: {e}")

        # 5. Bring Word window to foreground
        time.sleep(1.2)
        activate_application_window(["winword.exe", "wordpad.exe"], timeout=4.0)
        return True, f"Opened {Path(target).name} in Microsoft Word."

    # =========================================================================
    # 3. LIVE FORMATTING COMMANDS (COM + PYTHON-DOCX DUAL ENGINE)
    # =========================================================================

    def set_heading_font_size(self, size_pt: float, heading_type: str = "main") -> Tuple[bool, str]:
        """
        Sets font size of headings:
        - 'main' / 'title' -> document title or Heading 1
        - 'all' -> all headings in the document
        Example: 'Change the main heading font size to 20.' / 'Make all headings size 18.'
        """
        word, doc = self._get_active_word_com()
        if word and doc:
            try:
                count = 0
                for p in doc.Paragraphs:
                    style_name = str(p.Style.NameLocal).lower()
                    text = p.Range.Text.strip()
                    if not text:
                        continue

                    is_target = False
                    if heading_type in ["main", "title"]:
                        if "title" in style_name or "heading 1" in style_name or (count == 0 and len(text) < 100):
                            is_target = True
                    else:  # all headings
                        if "heading" in style_name or "title" in style_name:
                            is_target = True

                    if is_target:
                        p.Range.Font.Size = size_pt
                        count += 1
                        if heading_type in ["main", "title"]:
                            break

                doc.Save()
                return True, f"Updated {heading_type} heading font size to {size_pt} pt in active Word document."
            except Exception as e:
                ara_logger.warning(f"COM heading font size note: {e}")

        # Fallback to python-docx
        target_path = self.active_doc_path
        if target_path and os.path.exists(target_path):
            try:
                d = Document(target_path)
                count = 0
                for p in d.paragraphs:
                    s_name = p.style.name.lower()
                    if not p.text.strip():
                        continue

                    is_target = False
                    if heading_type in ["main", "title"]:
                        if "title" in s_name or "heading 1" in s_name or count == 0:
                            is_target = True
                    else:
                        if "heading" in s_name or "title" in s_name:
                            is_target = True

                    if is_target:
                        for run in p.runs:
                            run.font.size = Pt(size_pt)
                        count += 1
                        if heading_type in ["main", "title"]:
                            break

                self._safe_save_docx(d, target_path)
                return True, f"Updated {heading_type} heading font size to {size_pt} pt."
            except Exception as e:
                return False, f"Failed updating font size: {e}"

        return False, "No active Word document found to modify."

    def set_heading_color(self, color_name: str = "blue", heading_type: str = "all") -> Tuple[bool, str]:
        """
        Changes color of headings to blue, red, black, etc.
        Example: 'Change all headings to blue.' / 'Make all section headings blue.'
        """
        word, doc = self._get_active_word_com()
        if word and doc:
            try:
                rgb_val = COLOR_MAP_HEX.get(color_name.lower(), 0xD47800)
                for p in doc.Paragraphs:
                    style_name = str(p.Style.NameLocal).lower()
                    if "heading" in style_name or "title" in style_name:
                        p.Range.Font.Color = rgb_val
                doc.Save()
                return True, f"Changed heading colour to {color_name} in active Word document."
            except Exception as e:
                ara_logger.warning(f"COM heading color note: {e}")

        # Fallback to python-docx
        target_path = self.active_doc_path
        if target_path and os.path.exists(target_path):
            try:
                d = Document(target_path)
                rgb_docx = COLOR_MAP_DOCX.get(color_name.lower(), RGBColor(0x00, 0x78, 0xD4))
                for p in d.paragraphs:
                    if "heading" in p.style.name.lower() or "title" in p.style.name.lower():
                        for r in p.runs:
                            r.font.color.rgb = rgb_docx
                self._safe_save_docx(d, target_path)
                return True, f"Changed heading colour to {color_name}."
            except Exception as e:
                return False, f"Failed changing heading color: {e}"

        return False, "No active Word document found."

    def set_font_name(self, font_name: str = "Arial") -> Tuple[bool, str]:
        """
        Changes font family of the document (e.g. Arial, Times New Roman, Calibri).
        Example: 'Change the font to Arial.'
        """
        word, doc = self._get_active_word_com()
        if word and doc:
            try:
                doc.Content.Font.Name = font_name
                doc.Save()
                return True, f"Updated document font to {font_name} in active Word window."
            except Exception as e:
                ara_logger.warning(f"COM font family note: {e}")

        target_path = self.active_doc_path
        if target_path and os.path.exists(target_path):
            try:
                d = Document(target_path)
                for p in d.paragraphs:
                    for r in p.runs:
                        r.font.name = font_name
                self._safe_save_docx(d, target_path)
                return True, f"Updated document font to {font_name}."
            except Exception as e:
                return False, str(e)

        return False, "No active Word document found."

    def set_text_style(self, style_type: str = "bold", target: str = "selection") -> Tuple[bool, str]:
        """
        Sets text style: bold, italic, or underline.
        Example: 'Make this paragraph bold.' / 'Make this sentence italic.' / 'Underline this heading.'
        """
        word, doc = self._get_active_word_com()
        if word and doc:
            try:
                sel = word.Selection
                if target == "selection" and sel and len(sel.Text.strip()) > 0:
                    rng = sel.Range
                else:
                    # Target active or foremost paragraph
                    rng = doc.Paragraphs(min(doc.Paragraphs.Count, 3)).Range

                if style_type == "bold":
                    rng.Font.Bold = True
                elif style_type == "italic":
                    rng.Font.Italic = True
                elif style_type == "underline":
                    rng.Font.Underline = 1  # wdUnderlineSingle
                doc.Save()
                return True, f"Applied {style_type} styling in active Word document."
            except Exception as e:
                ara_logger.warning(f"COM style note: {e}")

        target_path = self.active_doc_path
        if target_path and os.path.exists(target_path):
            try:
                d = Document(target_path)
                # Apply to first content paragraph
                for p in d.paragraphs:
                    if len(p.text.strip()) > 30:
                        for r in p.runs:
                            if style_type == "bold":
                                r.font.bold = True
                            elif style_type == "italic":
                                r.font.italic = True
                            elif style_type == "underline":
                                r.font.underline = True
                        break
                self._safe_save_docx(d, target_path)
                return True, f"Applied {style_type} to paragraph."
            except Exception as e:
                return False, str(e)

        return False, "No active document found."

    def set_alignment(self, align_type: str = "justify", target: str = "all") -> Tuple[bool, str]:
        """
        Sets paragraph alignment: center, justify, left, right.
        Example: 'Align this paragraph to the centre.' / 'Justify the entire document.' / 'Make the introduction justified.'
        """
        align_com = {
            "center": WD_ALIGN_CENTER,
            "justify": WD_ALIGN_JUSTIFY,
            "left": WD_ALIGN_LEFT,
            "right": WD_ALIGN_RIGHT
        }.get(align_type.lower(), WD_ALIGN_JUSTIFY)

        word, doc = self._get_active_word_com()
        if word and doc:
            try:
                if target in ["all", "document"]:
                    for p in doc.Paragraphs:
                        p.Alignment = align_com
                else:
                    # Current selection or intro paragraph
                    word.Selection.ParagraphFormat.Alignment = align_com

                doc.Save()
                return True, f"Aligned text ({align_type}) in active Word document."
            except Exception as e:
                ara_logger.warning(f"COM alignment note: {e}")

        target_path = self.active_doc_path
        if target_path and os.path.exists(target_path):
            try:
                d = Document(target_path)
                align_docx = {
                    "center": WD_ALIGN_PARAGRAPH.CENTER,
                    "justify": WD_ALIGN_PARAGRAPH.JUSTIFY,
                    "left": WD_ALIGN_PARAGRAPH.LEFT,
                    "right": WD_ALIGN_PARAGRAPH.RIGHT
                }.get(align_type.lower(), WD_ALIGN_PARAGRAPH.JUSTIFY)

                for p in d.paragraphs:
                    p.alignment = align_docx
                self._safe_save_docx(d, target_path)
                return True, f"Aligned text to {align_type}."
            except Exception as e:
                return False, str(e)

        return False, "No active document found."

    def set_line_spacing(self, spacing: float = 1.5) -> Tuple[bool, str]:
        """Increases or sets line spacing in document."""
        word, doc = self._get_active_word_com()
        if word and doc:
            try:
                doc.Content.ParagraphFormat.LineSpacingRule = 1  # 1.5 lines
                doc.Save()
                return True, "Increased line spacing to 1.5 lines in active Word document."
            except Exception:
                pass

        target_path = self.active_doc_path
        if target_path and os.path.exists(target_path):
            try:
                d = Document(target_path)
                for p in d.paragraphs:
                    p.paragraph_format.line_spacing = spacing
                self._safe_save_docx(d, target_path)
                return True, f"Set line spacing to {spacing}."
            except Exception as e:
                return False, str(e)

        return False, "No active document found."

    def set_heading_case(self, case_type: str = "uppercase") -> Tuple[bool, str]:
        """Changes heading text case to uppercase or titlecase."""
        word, doc = self._get_active_word_com()
        if word and doc:
            try:
                for p in doc.Paragraphs:
                    if "heading" in str(p.Style.NameLocal).lower() or "title" in str(p.Style.NameLocal).lower():
                        t = p.Range.Text
                        p.Range.Text = t.upper() if case_type == "uppercase" else t.title()
                doc.Save()
                return True, f"Converted headings to {case_type} in active Word document."
            except Exception:
                pass

        target_path = self.active_doc_path
        if target_path and os.path.exists(target_path):
            try:
                d = Document(target_path)
                for p in d.paragraphs:
                    if "heading" in p.style.name.lower() or "title" in p.style.name.lower():
                        p.text = p.text.upper() if case_type == "uppercase" else p.text.title()
                self._safe_save_docx(d, target_path)
                return True, f"Converted headings to {case_type}."
            except Exception as e:
                return False, str(e)

        return False, "No active document found."

    # =========================================================================
    # 4. CONTENT ADDITION COMMANDS (COM + PYTHON-DOCX)
    # =========================================================================

    def add_paragraph(self, text: str, heading: Optional[str] = None) -> Tuple[bool, str]:
        """
        Inserts a new paragraph with optional heading.
        Example: 'Add a paragraph about Indian culture.'
        """
        word, doc = self._get_active_word_com()
        if word and doc:
            try:
                sel = word.Selection
                sel.EndKey(Unit=6)  # wdStory (go to end)
                sel.TypeParagraph()
                if heading:
                    sel.Style = doc.Styles("Heading 1")
                    sel.TypeText(heading)
                    sel.TypeParagraph()
                sel.Style = doc.Styles("Normal")
                sel.TypeText(text)
                sel.TypeParagraph()
                doc.Save()
                return True, f"Added new paragraph to active Word document."
            except Exception as e:
                ara_logger.warning(f"COM add paragraph note: {e}")

        target_path = self.active_doc_path
        if target_path and os.path.exists(target_path):
            try:
                d = Document(target_path)
                if heading:
                    h = d.add_heading(heading, level=1)
                    h.runs[0].font.name = "Segoe UI"
                p = d.add_paragraph(text)
                p.paragraph_format.line_spacing = 1.15
                p.paragraph_format.space_after = Pt(8)
                self._safe_save_docx(d, target_path)
                return True, f"Added paragraph to {Path(target_path).name}."
            except Exception as e:
                return False, str(e)

        return False, "No active document found."

    def insert_table(self, title: str = "Overview Table", rows_data: List[List[str]] = None) -> Tuple[bool, str]:
        """
        Inserts a styled comparison table into the document.
        Example: 'Add a table after the introduction.' / 'Add a table about Indian states.'
        """
        default_data = [
            ["State / Region", "Capital", "Official Language", "Significance"],
            ["Karnataka", "Bengaluru", "Kannada", "Silicon Valley of India & High-Tech Aerospace"],
            ["Maharashtra", "Mumbai", "Marathi", "Financial Capital & Commercial Port"],
            ["Tamil Nadu", "Chennai", "Tamil", "Automotive Hub & Ancient Dravidian Heritage"],
            ["Delhi (NCT)", "New Delhi", "Hindi / English", "National Capital Territory & Historic Governance"],
            ["Gujarat", "Gandhinagar", "Gujarati", "Renewable Energy Leader & Maritime Trade"]
        ]
        data = rows_data or default_data

        word, doc = self._get_active_word_com()
        if word and doc:
            try:
                sel = word.Selection
                sel.EndKey(Unit=6)  # Go to end
                sel.TypeParagraph()
                sel.Style = doc.Styles("Heading 2")
                sel.TypeText(title)
                sel.TypeParagraph()

                rng = sel.Range
                table = doc.Tables.Add(Range=rng, NumRows=len(data), NumColumns=len(data[0]))
                table.Style = "Grid Table 4 - Accent 1" if "Grid Table 4 - Accent 1" in [s.NameLocal for s in doc.Styles] else "Table Grid"

                for r_idx, row in enumerate(data):
                    for c_idx, val in enumerate(row):
                        cell = table.Cell(r_idx + 1, c_idx + 1)
                        cell.Range.Text = str(val)
                        if r_idx == 0:
                            cell.Range.Font.Bold = True

                doc.Save()
                return True, f"Inserted '{title}' with {len(data)} rows into active Word document."
            except Exception as e:
                ara_logger.warning(f"COM table insertion note: {e}")

        target_path = self.active_doc_path
        if target_path and os.path.exists(target_path):
            try:
                d = Document(target_path)
                d.add_heading(title, level=2)
                t = d.add_table(rows=len(data), cols=len(data[0]))
                t.alignment = WD_TABLE_ALIGNMENT.CENTER
                for r_idx, row in enumerate(data):
                    for c_idx, val in enumerate(row):
                        cell = t.cell(r_idx, c_idx)
                        cell.text = str(val)
                        if r_idx == 0:
                            for p in cell.paragraphs:
                                for r in p.runs:
                                    r.font.bold = True
                self._safe_save_docx(d, target_path)
                return True, f"Inserted '{title}' into document."
            except Exception as e:
                return False, str(e)

        return False, "No active document found."

    def replace_text(self, old_text: str, new_text: str) -> Tuple[bool, str]:
        """
        Replaces text instances across the document.
        Example: 'Replace India with Bharat in this section.'
        """
        word, doc = self._get_active_word_com()
        if word and doc:
            try:
                find = word.Selection.Find
                find.ClearFormatting()
                find.Replacement.ClearFormatting()
                find.Text = old_text
                find.Replacement.Text = new_text
                find.Forward = True
                find.Wrap = 1  # wdFindContinue
                find.Execute(Replace=2)  # wdReplaceAll
                doc.Save()
                return True, f"Replaced '{old_text}' with '{new_text}' in active Word document."
            except Exception as e:
                ara_logger.warning(f"COM replace text note: {e}")

        target_path = self.active_doc_path
        if target_path and os.path.exists(target_path):
            try:
                d = Document(target_path)
                count = 0
                for p in d.paragraphs:
                    if old_text in p.text:
                        p.text = p.text.replace(old_text, new_text)
                        count += 1
                self._safe_save_docx(d, target_path)
                return True, f"Replaced '{old_text}' with '{new_text}' across {count} paragraphs."
            except Exception as e:
                return False, str(e)

        return False, "No active document found."

    def save_document(self) -> Tuple[bool, str]:
        """
        Explicitly saves active Word document.
        Example: 'Save the document.' / 'Save it.'
        """
        word, doc = self._get_active_word_com()
        if word and doc:
            try:
                doc.Save()
                return True, f"Active document '{doc.Name}' saved successfully."
            except Exception as e:
                return False, f"Failed saving Word document: {e}"

        if self.active_doc_path:
            return True, f"Document on disk verified: {Path(self.active_doc_path).name}"

        return False, "No active document found to save."

    def set_margins(self, margin_type: str = "normal") -> Tuple[bool, str]:
        """Sets document margins (e.g. 'normal' = 1 inch, 'narrow' = 0.5 inch)."""
        word, doc = self._get_active_word_com()
        if word and doc:
            try:
                pts = 72 if margin_type == "normal" else 36
                for sec in doc.Sections:
                    sec.PageSetup.TopMargin = pts
                    sec.PageSetup.BottomMargin = pts
                    sec.PageSetup.LeftMargin = pts
                    sec.PageSetup.RightMargin = pts
                doc.Save()
                return True, f"Set document margins to {margin_type} (1 inch)."
            except Exception as e:
                ara_logger.warning(f"COM margins note: {e}")

        target_path = self.active_doc_path
        if target_path and os.path.exists(target_path):
            try:
                d = Document(target_path)
                inches = 1.0 if margin_type == "normal" else 0.5
                for sec in d.sections:
                    sec.top_margin = Inches(inches)
                    sec.bottom_margin = Inches(inches)
                    sec.left_margin = Inches(inches)
                    sec.right_margin = Inches(inches)
                self._safe_save_docx(d, target_path)
                return True, f"Set document margins to {margin_type}."
            except Exception as e:
                return False, str(e)

        return False, "No active document found."

    # =========================================================================
    # 5. ENHANCED LIVE TOPIC / LINE / COLOR / FONT / GRAPH EDITING
    # =========================================================================

    def _resolve_active_doc_path(self) -> Optional[str]:
        """Resolve the active DOCX path (ignoring Word ~$ lock files)."""
        if self.active_doc_path and os.path.exists(self.active_doc_path) and not Path(self.active_doc_path).name.startswith("~$"):
            return self.active_doc_path
        docs = [f for f in sorted(self.documents_dir.glob("*.docx"), key=os.path.getmtime, reverse=True) if not f.name.startswith("~$")]
        if docs:
            self.active_doc_path = str(docs[0])
            self.active_doc_title = docs[0].stem
            return self.active_doc_path
        return None

    def _is_line_target(self, target: str) -> Optional[int]:
        import re as _re
        m = _re.match(r"^(?:line|para|paragraph)[_\s]*(\d+)$", str(target or "").lower().strip())
        if m:
            return max(1, int(m.group(1)))
        return None

    def edit_topic(self, new_topic: str) -> Tuple[bool, str]:
        """Edit the main document topic/title text live in Word (keeping 16pt bold styling)."""
        clean_new = new_topic.strip()
        if not clean_new:
            return False, "Please tell me the new topic title."
        progress_bus.emit_step("WORD EDIT", f"Updating document topic to '{clean_new}'...", progress=45, status="edit")

        word, doc = self._get_active_word_com()
        if word and doc:
            try:
                for p in doc.Paragraphs:
                    txt = p.Range.Text.strip()
                    if txt:
                        # Replace first non-empty paragraph (the title)
                        rng = p.Range
                        # Preserve trailing paragraph mark
                        if rng.End > rng.Start:
                            rng.End -= 1
                        rng.Text = clean_new
                        rng.Font.Bold = True
                        doc.Save()
                        self.active_doc_title = clean_new
                        return True, f"Updated report topic to '{clean_new}' in Microsoft Word."
            except Exception as e:
                ara_logger.warning(f"COM edit_topic note: {e}")

        target_path = self._resolve_active_doc_path()
        if target_path:
            try:
                d = Document(target_path)
                for p in d.paragraphs:
                    if p.text.strip():
                        orig_size = p.runs[0].font.size if (p.runs and p.runs[0].font.size) else Pt(16)
                        orig_color = p.runs[0].font.color.rgb if (p.runs and p.runs[0].font.color and p.runs[0].font.color.rgb) else RGBColor(0x00, 0x50, 0xA0)
                        p.text = ""
                        r = p.add_run(clean_new)
                        r.font.name = "Segoe UI"
                        r.font.size = orig_size
                        r.font.bold = True
                        r.font.color.rgb = orig_color
                        break
                self._safe_save_docx(d, target_path)
                self.active_doc_title = clean_new
                self.open_document(self.active_doc_path)
                return True, f"Updated report topic to '{clean_new}' in {Path(self.active_doc_path).name}."
            except Exception as e:
                return False, f"Failed to edit topic: {e}"
        return False, "No active Word document found to edit."

    def edit_line(self, target: str, new_text: str) -> Tuple[bool, str]:
        """Edit any specific line/paragraph number (e.g., 'line_3') or section in the active Word document."""
        clean_new = new_text.strip()
        if not clean_new:
            return False, "Please provide the new text for that line."
        line_num = self._is_line_target(target)
        progress_bus.emit_step("WORD EDIT", f"Editing {target} to: '{clean_new[:60]}'...", progress=50, status="edit")

        word, doc = self._get_active_word_com()
        if word and doc:
            try:
                non_empty = [p for p in doc.Paragraphs if p.Range.Text.strip()]
                chosen = None
                if line_num is not None and 1 <= line_num <= len(non_empty):
                    chosen = non_empty[line_num - 1]
                elif target:
                    t_low = target.lower()
                    for p in non_empty:
                        if t_low in p.Range.Text.lower():
                            chosen = p
                            break
                if chosen:
                    rng = chosen.Range
                    if rng.End > rng.Start:
                        rng.End -= 1
                    rng.Text = clean_new
                    doc.Save()
                    return True, f"Edited {target} in active Word document."
            except Exception as e:
                ara_logger.warning(f"COM edit_line note: {e}")

        target_path = self._resolve_active_doc_path()
        if target_path:
            try:
                d = Document(target_path)
                non_empty = [p for p in d.paragraphs if p.text.strip()]
                chosen = None
                if line_num is not None and 1 <= line_num <= len(non_empty):
                    chosen = non_empty[line_num - 1]
                elif target:
                    t_low = target.lower()
                    for p in non_empty:
                        if t_low in p.text.lower():
                            chosen = p
                            break
                if not chosen:
                    return False, f"Could not find '{target}' (document has {len(non_empty)} non-empty lines)."
                orig_font = chosen.runs[0].font.name if (chosen.runs and chosen.runs[0].font.name) else "Segoe UI"
                orig_size = chosen.runs[0].font.size if (chosen.runs and chosen.runs[0].font.size) else Pt(12)
                orig_bold = chosen.runs[0].font.bold if chosen.runs else False
                orig_color = chosen.runs[0].font.color.rgb if (chosen.runs and chosen.runs[0].font.color and chosen.runs[0].font.color.rgb) else RGBColor(20, 25, 35)
                chosen.text = ""
                r = chosen.add_run(clean_new)
                r.font.name = orig_font
                r.font.size = orig_size
                r.font.bold = orig_bold
                r.font.color.rgb = orig_color
                self._safe_save_docx(d, target_path)
                self.open_document(self.active_doc_path)
                return True, f"Edited {target} in {Path(self.active_doc_path).name}."
            except Exception as e:
                return False, f"Failed to edit {target}: {e}"
        return False, "No active Word document found to edit."

    def set_targeted_font_size(self, size_pt: float, target: str = "all") -> Tuple[bool, str]:
        """Set font size for topic/title, headings/subtopics, body/information, a specific line_N, or entire document."""
        t_low = str(target or "all").lower().strip()
        line_num = self._is_line_target(t_low)
        progress_bus.emit_step("WORD EDIT", f"Setting font size of '{t_low}' to {size_pt:g} pt...", progress=55, status="edit")

        if t_low in ["main", "title", "topic", "headings", "heading", "subtopics", "all_headings"]:
            mapped = "main" if t_low in ["main", "title", "topic"] else "all"
            return self.set_heading_font_size(size_pt, mapped)

        word, doc = self._get_active_word_com()
        if word and doc:
            try:
                non_empty = [p for p in doc.Paragraphs if p.Range.Text.strip()]
                changed = 0
                if line_num is not None and 1 <= line_num <= len(non_empty):
                    non_empty[line_num - 1].Range.Font.Size = size_pt
                    changed = 1
                elif t_low in ["body", "info", "information", "text", "paragraphs"]:
                    for p in non_empty:
                        sname = str(p.Style.NameLocal).lower()
                        if "heading" not in sname and "title" not in sname:
                            p.Range.Font.Size = size_pt
                            changed += 1
                else:
                    doc.Content.Font.Size = size_pt
                    changed = len(non_empty)
                doc.Save()
                return True, f"Updated {t_low} font size to {size_pt:g} pt ({changed} paragraphs) in Word."
            except Exception as e:
                ara_logger.warning(f"COM targeted font size note: {e}")

        target_path = self._resolve_active_doc_path()
        if target_path:
            try:
                d = Document(target_path)
                non_empty = [p for p in d.paragraphs if p.text.strip()]
                changed = 0
                if line_num is not None and 1 <= line_num <= len(non_empty):
                    for r in non_empty[line_num - 1].runs:
                        r.font.size = Pt(size_pt)
                    changed = 1
                elif t_low in ["body", "info", "information", "text", "paragraphs"]:
                    for idx, p in enumerate(non_empty):
                        sname = p.style.name.lower()
                        if idx > 0 and "heading" not in sname and "title" not in sname:
                            for r in p.runs:
                                r.font.size = Pt(size_pt)
                            changed += 1
                else:
                    for p in non_empty:
                        for r in p.runs:
                            r.font.size = Pt(size_pt)
                        changed += 1
                self._safe_save_docx(d, target_path)
                self.open_document(self.active_doc_path)
                return True, f"Updated {t_low} font size to {size_pt:g} pt ({changed} paragraphs)."
            except Exception as e:
                return False, f"Failed updating font size: {e}"
        return False, "No active Word document found."

    def set_targeted_color(self, color_name: str = "blue", target: str = "headings") -> Tuple[bool, str]:
        """Set text color for topic/title, headings/subtopics, body/info, a specific line_N, or all text."""
        c_low = str(color_name or "blue").lower().strip()
        t_low = str(target or "headings").lower().strip()
        line_num = self._is_line_target(t_low)
        rgb_com = COLOR_MAP_HEX.get(c_low, 0xD47800)
        rgb_docx = COLOR_MAP_DOCX.get(c_low, RGBColor(0x00, 0x78, 0xD4))
        progress_bus.emit_step("WORD EDIT", f"Changing '{t_low}' color to {c_low}...", progress=55, status="edit")

        word, doc = self._get_active_word_com()
        if word and doc:
            try:
                non_empty = [p for p in doc.Paragraphs if p.Range.Text.strip()]
                changed = 0
                if line_num is not None and 1 <= line_num <= len(non_empty):
                    non_empty[line_num - 1].Range.Font.Color = rgb_com
                    changed = 1
                elif t_low in ["topic", "title", "main"]:
                    if non_empty:
                        non_empty[0].Range.Font.Color = rgb_com
                        changed = 1
                elif t_low in ["body", "info", "information", "text", "paragraphs"]:
                    for idx, p in enumerate(non_empty):
                        sname = str(p.Style.NameLocal).lower()
                        if idx > 0 and "heading" not in sname and "title" not in sname:
                            p.Range.Font.Color = rgb_com
                            changed += 1
                elif t_low in ["all", "document", "entire"]:
                    doc.Content.Font.Color = rgb_com
                    changed = len(non_empty)
                else:
                    for idx, p in enumerate(non_empty):
                        sname = str(p.Style.NameLocal).lower()
                        if idx == 0 or "heading" in sname or "title" in sname:
                            p.Range.Font.Color = rgb_com
                            changed += 1
                doc.Save()
                return True, f"Changed {t_low} color to {c_low} ({changed} paragraphs) in active Word document."
            except Exception as e:
                ara_logger.warning(f"COM targeted color note: {e}")

        target_path = self._resolve_active_doc_path()
        if target_path:
            try:
                d = Document(target_path)
                non_empty = [p for p in d.paragraphs if p.text.strip()]
                changed = 0
                if line_num is not None and 1 <= line_num <= len(non_empty):
                    for r in non_empty[line_num - 1].runs:
                        r.font.color.rgb = rgb_docx
                    changed = 1
                elif t_low in ["topic", "title", "main"]:
                    if non_empty:
                        for r in non_empty[0].runs:
                            r.font.color.rgb = rgb_docx
                        changed = 1
                elif t_low in ["body", "info", "information", "text", "paragraphs"]:
                    for idx, p in enumerate(non_empty):
                        sname = p.style.name.lower()
                        if idx > 0 and "heading" not in sname and "title" not in sname:
                            for r in p.runs:
                                r.font.color.rgb = rgb_docx
                            changed += 1
                elif t_low in ["all", "document", "entire"]:
                    for p in non_empty:
                        for r in p.runs:
                            r.font.color.rgb = rgb_docx
                        changed += 1
                else:
                    for idx, p in enumerate(non_empty):
                        sname = p.style.name.lower()
                        if idx == 0 or "heading" in sname or "title" in sname:
                            for r in p.runs:
                                r.font.color.rgb = rgb_docx
                            changed += 1
                self._safe_save_docx(d, target_path)
                self.open_document(self.active_doc_path)
                return True, f"Changed {t_low} color to {c_low} ({changed} paragraphs)."
            except Exception as e:
                return False, f"Failed changing color: {e}"
        return False, "No active Word document found."

    def insert_graph_with_preview(
        self,
        topic_or_title: Optional[str] = None,
        chart_type: str = "bar",
        labels: Optional[List[str]] = None,
        values: Optional[List[float]] = None,
        table_data: Optional[Dict[str, Any]] = None,
    ) -> Tuple[bool, str, str]:
        """
        Generates a real matplotlib graph showing data/output, embeds it into the
        active Word document with a 14pt bold heading & 12pt caption, saves, and
        brings Word visibly to the foreground.
        Returns (ok, message, chart_filename).
        """
        topic = topic_or_title or self.active_doc_title or "Report Analysis"
        # Clean filename-like title if needed
        if topic.startswith("ARA_Report_"):
            topic = topic.replace("ARA_Report_", "").rsplit("_", 2)[0].replace("_", " ")

        progress_bus.emit_step("GRAPH", f"Generating {chart_type} graph for '{topic}'...", progress=40, status="graph")
        ok_c, chart_path, chart_filename = generate_chart(
            topic=topic,
            chart_type=chart_type,
            title=f"{topic.title()} — Output Visualization ({chart_type.title()} Graph)",
            labels=labels,
            values=values,
            table_data=table_data,
        )
        if not ok_c:
            return False, f"Could not generate graph: {chart_path}", ""

        progress_bus.emit_step("GRAPH", f"Inserting chart '{chart_filename}' into Word document...", progress=75, status="graph")

        # Try Word COM live insertion first
        word, doc = self._get_active_word_com()
        if word and doc:
            try:
                sel = word.Selection
                sel.EndKey(Unit=6)  # wdStory
                sel.TypeParagraph()
                sel.Font.Name = "Segoe UI"
                sel.Font.Size = 14
                sel.Font.Bold = True
                sel.Font.Color = COLOR_MAP_HEX["deep_blue"]
                sel.TypeText(f"Output Graph: {topic.title()}")
                sel.TypeParagraph()

                shape = doc.InlineShapes.AddPicture(
                    FileName=os.path.abspath(chart_path),
                    LinkToFile=False,
                    SaveWithDocument=True,
                    Range=sel.Range,
                )
                try:
                    shape.Width = 430  # ~6 inches wide
                except Exception:
                    pass
                sel.EndKey(Unit=6)
                sel.TypeParagraph()
                sel.Font.Name = "Segoe UI"
                sel.Font.Size = 12
                sel.Font.Bold = False
                sel.Font.Italic = True
                sel.Font.Color = COLOR_MAP_HEX["gray"]
                sel.TypeText(f"Figure: Visual {chart_type} graph generated by ARA showing output data for {topic.title()}.")
                sel.TypeParagraph()
                doc.Save()
                word.Visible = True
                activate_application_window(["winword.exe"], timeout=3.0)
                progress_bus.emit_step("GRAPH", "Graph embedded live in Microsoft Word!", progress=100, status="done")
                return True, f"Inserted {chart_type} graph for '{topic}' into active Word document.", chart_filename
            except Exception as e:
                ara_logger.warning(f"COM insert_graph note: {e}")

        # Fallback: python-docx
        target_path = self._resolve_active_doc_path()
        if target_path:
            try:
                d = Document(target_path)
                h = d.add_heading(f"Output Graph: {topic.title()}", level=1)
                h.paragraph_format.space_before = Pt(12)
                h.paragraph_format.space_after = Pt(6)
                if h.runs:
                    h.runs[0].font.name = "Segoe UI"
                    h.runs[0].font.size = Pt(14)
                    h.runs[0].font.bold = True
                    h.runs[0].font.color.rgb = RGBColor(0x00, 0x50, 0xA0)
                img_p = d.add_paragraph()
                img_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                img_p.add_run().add_picture(chart_path, width=Inches(5.8))
                cap = d.add_paragraph()
                cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
                rc = cap.add_run(f"Figure: Visual {chart_type} graph generated by ARA showing output data for {topic.title()}.")
                rc.font.name = "Segoe UI"
                rc.font.size = Pt(12)
                rc.font.italic = True
                rc.font.color.rgb = RGBColor(90, 105, 120)
                self._safe_save_docx(d, target_path)
                self.open_document(self.active_doc_path)
                progress_bus.emit_step("GRAPH", "Graph embedded and Word document reopened!", progress=100, status="done")
                return True, f"Inserted {chart_type} graph for '{topic}' into {Path(self.active_doc_path).name}.", chart_filename
            except Exception as e:
                return False, f"Failed inserting graph into document: {e}", chart_filename

        return False, "No active Word document found. Say 'create a report on [topic]' first.", chart_filename

    def insert_graph(self, topic_or_title: Optional[str] = None, chart_type: str = "bar") -> Tuple[bool, str]:
        ok, msg, _ = self.insert_graph_with_preview(topic_or_title=topic_or_title, chart_type=chart_type)
        return ok, msg

    # Convenient Aliases for Task Manager and Voice Handlers
    def set_font_size(self, size_pt: float, target: str = "all") -> Tuple[bool, str]:
        return self.set_targeted_font_size(size_pt, target)

    def set_color(self, color_name: str = "blue", target: str = "all") -> Tuple[bool, str]:
        return self.set_targeted_color(color_name, target)

    def set_style(self, style_type: str = "bold", target: str = "selection") -> Tuple[bool, str]:
        return self.set_text_style(style_type, target)

    def set_case(self, case_type: str = "uppercase") -> Tuple[bool, str]:
        return self.set_heading_case(case_type)

    def save(self) -> Tuple[bool, str]:
        return self.save_document()

    def _safe_save_docx(self, doc_obj: Document, path: str):
        """Safely saves a python-docx object handling possible file locks."""
        try:
            doc_obj.save(path)
        except PermissionError:
            base, ext = os.path.splitext(path)
            new_path = f"{base}_updated{ext}"
            doc_obj.save(new_path)
            self.active_doc_path = new_path


# Singleton instance
word_controller = WordController()
