import os
import sys
import webbrowser
from datetime import datetime
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel, 
    QPushButton, QLineEdit, QTextEdit, QProgressBar, QFrame, 
    QScrollArea, QSizePolicy
)
from PySide6.QtCore import Qt, QTimer, Slot
from PySide6.QtGui import QFont, QIcon

from config.settings import (
    APP_TITLE, ASSISTANT_NAME, VERSION, DEFAULT_CITY,
    THEME_ACCENT_AMBER, THEME_ACCENT_GREEN, THEME_ACCENT_RED
)
from ui.hologram import HologramWidget
from ui.activity_panel import ActivityPanel
from ui.approval_dialog import ApprovalDialog
from core.assistant import assistant
from core.task_manager import task_manager
from storage.database import Database
from tools.system_monitor import system_monitor
from tools.weather_agent import weather_agent
from tools.news_agent import news_agent
from core.logger import ara_logger

class ARADashboard(QMainWindow):
    """Futuristic holographic desktop dashboard for ARA Assistant."""

    def __init__(self):
        super().__init__()
        self.db = Database()
        self.assistant = assistant
        self.task_manager = task_manager

        self.setWindowTitle(APP_TITLE)
        self.resize(1240, 820)
        self.setMinimumSize(1080, 700)

        self._load_stylesheet()
        self._build_ui()
        self._connect_signals()
        self._start_hud_timers()

        # Announce initialization
        self.assistant.message_posted.emit("ARA", f"ARA OS v{VERSION} online. Holographic HUD synchronized.", "#00f0ff")

    def _load_stylesheet(self):
        qss_path = os.path.join(os.path.dirname(__file__), "styles.qss")
        if os.path.exists(qss_path):
            with open(qss_path, "r", encoding="utf-8") as f:
                self.setStyleSheet(f.read())

    def _build_ui(self):
        central_widget = QWidget()
        central_widget.setObjectName("CentralWidget")
        self.setCentralWidget(central_widget)

        root_layout = QVBoxLayout(central_widget)
        root_layout.setContentsMargins(16, 12, 16, 12)
        root_layout.setSpacing(10)

        # 1. Top Header Bar
        header_bar = self._create_header_bar()
        root_layout.addLayout(header_bar)

        # 2. Main Middle Workspace (3 Columns: Left Sidebar, Center HUD, Right Sidebar)
        workspace = QHBoxLayout()
        workspace.setSpacing(14)

        # Left Column
        left_col = self._create_left_column()
        workspace.addLayout(left_col, 25)

        # Center Column
        center_col = self._create_center_column()
        workspace.addLayout(center_col, 50)

        # Right Column
        right_col = self._create_right_column()
        workspace.addLayout(right_col, 25)

        root_layout.addLayout(workspace, 70)

        # 3. Bottom Activity & Execution Panel
        self.activity_panel = ActivityPanel(self.task_manager, self.db, self)
        root_layout.addWidget(self.activity_panel, 30)

    def _create_header_bar(self) -> QHBoxLayout:
        bar = QHBoxLayout()
        bar.setContentsMargins(4, 0, 4, 4)

        # Title: ARA HOLOGRAPHIC HUD
        title_box = QHBoxLayout()
        title_box.setSpacing(8)
        lbl_title = QLabel("ARA")
        lbl_title.setStyleSheet("font-size: 19px; font-weight: 800; color: #00f0ff; letter-spacing: 2px;")
        lbl_sub = QLabel("HOLOGRAPHIC HUD")
        lbl_sub.setStyleSheet("font-size: 11px; font-weight: 600; color: #0d88b8; letter-spacing: 1.5px; margin-top: 5px;")
        title_box.addWidget(lbl_title)
        title_box.addWidget(lbl_sub)
        bar.addLayout(title_box)

        bar.addStretch()

        # Date, Time, Status
        self.lbl_date = QLabel()
        self.lbl_date.setStyleSheet("color: #6bd4ff; font-family: 'Consolas', monospace; font-size: 12px; margin-right: 15px;")
        bar.addWidget(self.lbl_date)

        self.lbl_time = QLabel()
        self.lbl_time.setStyleSheet("color: #00f0ff; font-family: 'Consolas', monospace; font-size: 13px; font-weight: bold; margin-right: 18px;")
        bar.addWidget(self.lbl_time)

        self.lbl_status_pill = QLabel("ONLINE ●")
        self.lbl_status_pill.setStyleSheet("color: #00ff88; font-weight: bold; font-family: 'Consolas', monospace; font-size: 12px;")
        bar.addWidget(self.lbl_status_pill)

        return bar

    def _create_left_column(self) -> QVBoxLayout:
        col = QVBoxLayout()
        col.setSpacing(12)

        # Card 1: Weather Card
        weather_card = QFrame()
        weather_card.setProperty("class", "hud-card")
        w_layout = QVBoxLayout(weather_card)
        w_layout.setContentsMargins(14, 12, 14, 12)
        w_layout.setSpacing(6)

        lbl_w_hdr = QLabel("✦ WEATHER")
        lbl_w_hdr.setProperty("class", "section-header")
        w_layout.addWidget(lbl_w_hdr)

        self.lbl_temp = QLabel("27°C")
        self.lbl_temp.setStyleSheet("font-size: 32px; font-weight: 800; color: #00f0ff; font-family: 'Segoe UI';")
        w_layout.addWidget(self.lbl_temp)

        self.lbl_condition = QLabel("Overcast • 💧 52%")
        self.lbl_condition.setStyleSheet("color: #6bd4ff; font-size: 12px;")
        w_layout.addWidget(self.lbl_condition)

        self.lbl_location = QLabel(f"📍 {DEFAULT_CITY}")
        self.lbl_location.setStyleSheet("color: #0d88b8; font-size: 11px;")
        w_layout.addWidget(self.lbl_location)
        col.addWidget(weather_card)

        # Card 2: System Status Card
        sys_card = QFrame()
        sys_card.setProperty("class", "hud-card")
        s_layout = QVBoxLayout(sys_card)
        s_layout.setContentsMargins(14, 12, 14, 12)
        s_layout.setSpacing(8)

        lbl_s_hdr = QLabel("✦ SYSTEM STATUS")
        lbl_s_hdr.setProperty("class", "section-header")
        s_layout.addWidget(lbl_s_hdr)

        # CPU
        self.lbl_cpu, self.bar_cpu = self._create_metric_row(s_layout, "⚡ CPU", "26%")
        # RAM
        self.lbl_ram, self.bar_ram = self._create_metric_row(s_layout, "💾 RAM", "86%")
        # DISK
        self.lbl_disk, self.bar_disk = self._create_metric_row(s_layout, "📁 DISK", "88%")
        # BATTERY
        self.lbl_bat, self.bar_bat = self._create_metric_row(s_layout, "🔋 BAT", "70%")

        col.addWidget(sys_card)

        # Card 3: Quick Actions
        qa_card = QFrame()
        qa_card.setProperty("class", "hud-card")
        qa_layout = QVBoxLayout(qa_card)
        qa_layout.setContentsMargins(14, 12, 14, 12)
        qa_layout.setSpacing(8)

        lbl_qa_hdr = QLabel("✦ QUICK ACTIONS")
        lbl_qa_hdr.setProperty("class", "section-header")
        qa_layout.addWidget(lbl_qa_hdr)

        self.btn_qa_voice = self._create_hud_btn("🎤   Voice Command")
        self.btn_qa_voice.clicked.connect(self._on_mic_clicked)
        qa_layout.addWidget(self.btn_qa_voice)

        btn_qa_shot = self._create_hud_btn("📷   Screenshot")
        btn_qa_shot.clicked.connect(lambda: self.assistant.process_command("take a screenshot"))
        qa_layout.addWidget(btn_qa_shot)

        btn_qa_web = self._create_hud_btn("🌐   Web HUD")
        btn_qa_web.clicked.connect(lambda: self.assistant.process_command("open chrome"))
        qa_layout.addWidget(btn_qa_web)

        btn_qa_lock = self._create_hud_btn("🔒   Lock Screen")
        btn_qa_lock.clicked.connect(lambda: self.assistant.process_command("lock screen"))
        qa_layout.addWidget(btn_qa_lock)

        btn_qa_abort = self._create_hud_btn("🛑   Emergency Stop", is_danger=True)
        btn_qa_abort.clicked.connect(self.assistant.emergency_stop)
        qa_layout.addWidget(btn_qa_abort)

        col.addWidget(qa_card)
        col.addStretch()
        return col

    def _create_hud_btn(self, text: str, is_danger: bool = False) -> QPushButton:
        btn = QPushButton(text)
        btn.setMinimumHeight(32)
        if is_danger:
            btn.setStyleSheet("""
                background-color: #2a0b12;
                color: #ff5566;
                border: 1px solid #ff3344;
                border-radius: 6px;
                padding: 4px 12px;
                font-family: 'Segoe UI', sans-serif;
                font-size: 12px;
                font-weight: bold;
                text-align: left;
            """)
        else:
            btn.setStyleSheet("""
                background-color: #071e36;
                color: #00f0ff;
                border: 1px solid #00d2ff;
                border-radius: 6px;
                padding: 4px 12px;
                font-family: 'Segoe UI', sans-serif;
                font-size: 12px;
                font-weight: 600;
                text-align: left;
            """)
        return btn

    def _create_metric_row(self, layout: QVBoxLayout, label_text: str, default_val: str):
        row = QHBoxLayout()
        lbl_title = QLabel(label_text)
        lbl_title.setStyleSheet("color: #6bd4ff; font-size: 11px; font-weight: 500;")
        row.addWidget(lbl_title)
        row.addStretch()

        lbl_val = QLabel(default_val)
        lbl_val.setStyleSheet("color: #00f0ff; font-family: 'Consolas', monospace; font-size: 11px; font-weight: bold;")
        row.addWidget(lbl_val)
        layout.addLayout(row)

        pbar = QProgressBar()
        pbar.setProperty("class", "hud-progress")
        pbar.setRange(0, 100)
        pbar.setValue(50)
        pbar.setTextVisible(False)
        layout.addWidget(pbar)
        return lbl_val, pbar

    def _create_center_column(self) -> QVBoxLayout:
        col = QVBoxLayout()
        col.setSpacing(10)

        # Hologram Core Widget
        self.hologram = HologramWidget(self)
        col.addWidget(self.hologram, 35)

        # Communication Log Card
        comm_card = QFrame()
        comm_card.setProperty("class", "hud-card")
        c_layout = QVBoxLayout(comm_card)
        c_layout.setContentsMargins(14, 12, 14, 12)
        c_layout.setSpacing(8)

        lbl_comm_hdr = QLabel("✦ COMMUNICATION LOG")
        lbl_comm_hdr.setProperty("class", "section-header")
        c_layout.addWidget(lbl_comm_hdr)

        # Message Output Area
        self.comm_log = QTextEdit()
        self.comm_log.setReadOnly(True)
        self.comm_log.setStyleSheet("""
            QTextEdit {
                background-color: rgba(2, 10, 20, 0.7);
                border: 1px solid #07223d;
                border-radius: 4px;
                color: #6bd4ff;
                font-family: 'Consolas', monospace;
                font-size: 12px;
                padding: 8px;
            }
        """)
        c_layout.addWidget(self.comm_log, 80)

        # Bottom Input Row
        input_row = QHBoxLayout()
        input_row.setSpacing(8)

        self.input_box = QLineEdit()
        self.input_box.setProperty("class", "cmd-input")
        self.input_box.setPlaceholderText("Type a command... (e.g. 'open Chrome', 'create calculator project', 'weather')")
        self.input_box.returnPressed.connect(self._on_send_clicked)
        input_row.addWidget(self.input_box, 85)

        self.btn_mic = QPushButton("🎤")
        self.btn_mic.setProperty("class", "mic-btn")
        self.btn_mic.setToolTip("Toggle Voice Listening")
        self.btn_mic.clicked.connect(self._on_mic_clicked)
        input_row.addWidget(self.btn_mic)

        self.btn_send = QPushButton("SEND")
        self.btn_send.setProperty("class", "send-btn")
        self.btn_send.clicked.connect(self._on_send_clicked)
        input_row.addWidget(self.btn_send)

        c_layout.addLayout(input_row, 20)
        col.addWidget(comm_card, 65)

        return col

    def _create_right_column(self) -> QVBoxLayout:
        col = QVBoxLayout()
        col.setSpacing(12)

        # Card 1: Features Status Card
        feat_card = QFrame()
        feat_card.setProperty("class", "hud-card")
        f_layout = QVBoxLayout(feat_card)
        f_layout.setContentsMargins(14, 12, 14, 12)
        f_layout.setSpacing(9)

        lbl_f_hdr = QLabel("✦ FEATURES")
        lbl_f_hdr.setProperty("class", "section-header")
        f_layout.addWidget(lbl_f_hdr)

        self._add_feature_row(f_layout, "🎤  Voice", "ACTIVE", "#00ff88")
        self._add_feature_row(f_layout, "✋  Gesture", "AVAILABLE", "#6bd4ff")
        self._add_feature_row(f_layout, "👤  Face ID", "NOT CONFIGURED", "#667788")
        self._add_feature_row(f_layout, "🙂  Emotion", "NOT CONFIGURED", "#667788")
        self._add_feature_row(f_layout, "🤖  AI Engine", "ACTIVE", "#00ff88")

        col.addWidget(feat_card)

        # Card 2: News Feed Card
        news_card = QFrame()
        news_card.setProperty("class", "hud-card")
        n_layout = QVBoxLayout(news_card)
        n_layout.setContentsMargins(14, 12, 14, 12)
        n_layout.setSpacing(8)

        lbl_n_hdr = QLabel("✦ NEWS FEED")
        lbl_n_hdr.setProperty("class", "section-header")
        n_layout.addWidget(lbl_n_hdr)

        self.news_text = QTextEdit()
        self.news_text.setReadOnly(True)
        self.news_text.setStyleSheet("""
            QTextEdit {
                background-color: rgba(2, 10, 20, 0.6);
                border: 1px solid #07223d;
                border-radius: 4px;
                color: #a0d8ef;
                font-family: 'Segoe UI', sans-serif;
                font-size: 11px;
                line-height: 1.4;
            }
        """)
        n_layout.addWidget(self.news_text)

        col.addWidget(news_card)
        col.addStretch()
        return col

    def _add_feature_row(self, layout: QVBoxLayout, name: str, status: str, status_color: str):
        row = QHBoxLayout()
        lbl_n = QLabel(name)
        lbl_n.setStyleSheet("color: #6bd4ff; font-size: 12px; font-weight: 500;")
        row.addWidget(lbl_n)
        row.addStretch()

        lbl_s = QLabel(status)
        lbl_s.setStyleSheet(f"color: {status_color}; font-family: 'Consolas', monospace; font-size: 11px; font-weight: bold;")
        row.addWidget(lbl_s)
        layout.addLayout(row)

    def _connect_signals(self):
        # Connect assistant signals
        self.assistant.status_changed.connect(self._on_status_changed)
        self.assistant.message_posted.connect(self._append_message)
        self.task_manager.approval_requested.connect(self._on_approval_requested)

    def _start_hud_timers(self):
        # 1. Clock timer (1 second interval)
        self.clock_timer = QTimer(self)
        self.clock_timer.timeout.connect(self._refresh_clock)
        self.clock_timer.start(1000)
        self._refresh_clock()

        # 2. System status metrics timer (3 second interval)
        self.sys_timer = QTimer(self)
        self.sys_timer.timeout.connect(self._refresh_system_metrics)
        self.sys_timer.start(3000)
        self._refresh_system_metrics()

        # 3. Weather refresh timer (5 minutes interval)
        self.weather_timer = QTimer(self)
        self.weather_timer.timeout.connect(self._refresh_weather)
        self.weather_timer.start(300000)
        self._refresh_weather()

        # 4. News feed timer (10 minutes interval)
        self.news_timer = QTimer(self)
        self.news_timer.timeout.connect(self._refresh_news)
        self.news_timer.start(600000)
        self._refresh_news()

    def _refresh_clock(self):
        now = datetime.now()
        self.lbl_date.setText(now.strftime("%A, %b %d"))
        self.lbl_time.setText(now.strftime("%I:%M:%S %p"))

    def _refresh_system_metrics(self):
        try:
            metrics = system_monitor.get_metrics()
            self.lbl_cpu.setText(f"{metrics['cpu_percent']}%")
            self.bar_cpu.setValue(metrics['cpu_percent'])

            self.lbl_ram.setText(f"{metrics['ram_percent']}%")
            self.bar_ram.setValue(metrics['ram_percent'])

            self.lbl_disk.setText(f"{metrics['disk_percent']}%")
            self.bar_disk.setValue(metrics['disk_percent'])

            self.lbl_bat.setText(f"{metrics['battery_percent']}%")
            self.bar_bat.setValue(metrics['battery_percent'])
        except Exception:
            pass

    def _refresh_weather(self):
        try:
            ok, w = weather_agent.get_weather()
            self.lbl_temp.setText(w["temperature"])
            self.lbl_condition.setText(f"{w['condition']} • 💧 {w['humidity']}")
            self.lbl_location.setText(f"📍 {w['location']}")
        except Exception:
            pass

    def _refresh_news(self):
        try:
            news_items = news_agent.fetch_latest_news(4)
            html = ""
            for item in news_items:
                title = item["title"]
                link = item.get("link", "#")
                src = item.get("source", "Tech")
                html += f"<p style='margin: 0 0 8px 0;'><span style='color: #00d2ff;'>•</span> <a href='{link}' style='color: #a0d8ef; text-decoration: none;'>{title}</a><br><span style='color: #0d88b8; font-size: 10px;'>[{src}]</span></p>"
            self.news_text.setHtml(html)
        except Exception:
            pass

    @Slot(str)
    def _on_status_changed(self, status: str):
        self.hologram.set_state(status)
        if status == "LISTENING":
            self.btn_mic.setStyleSheet("background-color: #00ff88; color: #030811; border: 2px solid #ffffff;")
            self.btn_qa_voice.setStyleSheet("background: rgba(0, 255, 136, 0.3); border-color: #00ff88; color: #ffffff;")
        else:
            self.btn_mic.setStyleSheet("")
            self.btn_qa_voice.setStyleSheet("")

    @Slot(str, str, str)
    def _append_message(self, sender: str, text: str, color: str):
        tag_color = "#00f0ff" if sender == "ARA" else "#ffb020"
        entry_html = (
            f"<div style='margin-bottom: 10px;'>"
            f"<span style='color:{tag_color}; font-weight:bold; letter-spacing:1px;'>{sender}</span><br>"
            f"<span style='color:{color}; font-size: 12px;'>{text}</span>"
            f"</div>"
        )
        self.comm_log.append(entry_html)
        self.comm_log.verticalScrollBar().setValue(self.comm_log.verticalScrollBar().maximum())

    def _on_send_clicked(self):
        cmd = self.input_box.text().strip()
        if cmd:
            self.input_box.clear()
            self.assistant.process_command(cmd)

    def _on_mic_clicked(self):
        self.assistant.toggle_listening()

    def _on_approval_requested(self, action_type: str, details: dict):
        dialog = ApprovalDialog(action_type, details, self)
        accepted = dialog.exec() == ApprovalDialog.Accepted
        self.task_manager.submit_approval(accepted)
