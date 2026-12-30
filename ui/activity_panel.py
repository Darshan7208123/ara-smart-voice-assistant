from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, 
    QProgressBar, QTabWidget, QTextEdit, QListWidget, QListWidgetItem, QFrame
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QColor
from core.logger import ara_logger

class ActivityPanel(QWidget):
    """
    Collapsible HUD panel showing live task execution timeline, active application,
    step-by-step progress, pause/cancel controls, live terminal logs, and history.
    """

    def __init__(self, task_manager, db, parent=None):
        super().__init__(parent)
        self.task_manager = task_manager
        self.db = db

        self.setFixedHeight(210)
        self._build_ui()
        self._connect_signals()

    def _build_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(10, 8, 10, 8)
        main_layout.setSpacing(6)

        # Tabs: Timeline, Terminal, History
        self.tabs = QTabWidget()
        self.tabs.setStyleSheet("""
            QTabWidget::pane {
                border: 1px solid #0d4361;
                background-color: rgba(3, 12, 24, 0.85);
                border-radius: 4px;
            }
            QTabBar::tab {
                background: #051428;
                color: #6bd4ff;
                padding: 5px 14px;
                border: 1px solid #0d4361;
                border-bottom: none;
                border-top-left-radius: 4px;
                border-top-right-radius: 4px;
                font-family: 'Consolas', monospace;
                font-size: 11px;
            }
            QTabBar::tab:selected {
                background: #08294d;
                color: #00f0ff;
                border-color: #00d2ff;
                font-weight: bold;
            }
        """)

        # Tab 1: Live Timeline & Controls
        timeline_widget = QWidget()
        tl_layout = QVBoxLayout(timeline_widget)
        tl_layout.setContentsMargins(12, 8, 12, 8)
        tl_layout.setSpacing(6)

        # Top row: Task Title + Target App + Control Buttons
        top_row = QHBoxLayout()
        self.lbl_task_title = QLabel("CURRENT TASK: None (System Idle)")
        self.lbl_task_title.setStyleSheet("color: #00f0ff; font-weight: bold; font-size: 12px;")
        top_row.addWidget(self.lbl_task_title)

        self.lbl_app_target = QLabel("TARGET: Windows Desktop")
        self.lbl_app_target.setStyleSheet("color: #ffb020; font-size: 11px; font-family: 'Consolas';")
        top_row.addWidget(self.lbl_app_target)

        top_row.addStretch()

        # Controls
        self.btn_pause = QPushButton("⏸ PAUSE")
        self.btn_pause.setFixedSize(75, 24)
        self.btn_pause.setStyleSheet("background: #0a2540; color: #6bd4ff; border: 1px solid #00d2ff; border-radius: 3px; font-size: 10px;")
        self.btn_pause.clicked.connect(self._toggle_pause)
        top_row.addWidget(self.btn_pause)

        self.btn_cancel = QPushButton("⏹ STOP")
        self.btn_cancel.setFixedSize(70, 24)
        self.btn_cancel.setStyleSheet("background: #401018; color: #ff6677; border: 1px solid #ff3344; border-radius: 3px; font-size: 10px;")
        self.btn_cancel.clicked.connect(self.task_manager.cancel)
        top_row.addWidget(self.btn_cancel)

        tl_layout.addLayout(top_row)

        # Middle: Current step description & progress
        mid_row = QHBoxLayout()
        self.lbl_step_info = QLabel("Step: Standing by for command...")
        self.lbl_step_info.setStyleSheet("color: #6bd4ff; font-size: 11px;")
        mid_row.addWidget(self.lbl_step_info)

        self.progress_bar = QProgressBar()
        self.progress_bar.setFixedHeight(12)
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setStyleSheet("""
            QProgressBar {
                background-color: #051428;
                border: 1px solid #0d4361;
                border-radius: 6px;
            }
            QProgressBar::chunk {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0078d4, stop:1 #00f0ff);
                border-radius: 5px;
            }
        """)
        mid_row.addWidget(self.progress_bar)
        tl_layout.addLayout(mid_row)

        # Steps checklist list widget
        self.steps_list = QListWidget()
        self.steps_list.setFixedHeight(65)
        self.steps_list.setStyleSheet("""
            QListWidget {
                background: #030d1c;
                border: 1px solid #07223d;
                border-radius: 4px;
                color: #a0d8ef;
                font-family: 'Consolas', monospace;
                font-size: 11px;
            }
        """)
        tl_layout.addWidget(self.steps_list)
        self.tabs.addTab(timeline_widget, "LIVE TIMELINE")

        # Tab 2: Terminal Output
        self.terminal_view = QTextEdit()
        self.terminal_view.setReadOnly(True)
        self.terminal_view.setStyleSheet("""
            QTextEdit {
                background-color: #020813;
                color: #00ff88;
                border: 1px solid #07223d;
                font-family: 'Consolas', monospace;
                font-size: 11px;
            }
        """)
        self.tabs.addTab(self.terminal_view, "TERMINAL OUTPUT")

        # Tab 3: Task History
        self.history_list = QListWidget()
        self.history_list.setStyleSheet("""
            QListWidget {
                background-color: #020813;
                color: #6bd4ff;
                border: 1px solid #07223d;
                font-family: 'Consolas', monospace;
                font-size: 11px;
            }
        """)
        self.tabs.addTab(self.history_list, "RECENT TASKS")

        main_layout.addWidget(self.tabs)
        self._refresh_history()

    def _connect_signals(self):
        self.task_manager.task_started.connect(self._on_task_started)
        self.task_manager.step_started.connect(self._on_step_started)
        self.task_manager.step_progress.connect(self._on_step_progress)
        self.task_manager.step_completed.connect(self._on_step_completed)
        self.task_manager.action_preview.connect(self._on_action_preview)
        self.task_manager.task_completed.connect(self._on_task_finished)
        self.task_manager.task_failed.connect(self._on_task_finished)

        # Connect logger to terminal view
        ara_logger.log_emitted.connect(self._append_log)

    def _toggle_pause(self):
        if self.btn_pause.text() == "⏸ PAUSE":
            self.task_manager.pause()
            self.btn_pause.setText("▶ RESUME")
        else:
            self.task_manager.resume()
            self.btn_pause.setText("⏸ PAUSE")

    def _on_task_started(self, task_id: str, command: str, steps: list):
        self.lbl_task_title.setText(f"TASK [{task_id}]: {command[:40]}")
        self.steps_list.clear()
        for idx, s in enumerate(steps):
            item = QListWidgetItem(f"[{idx+1}/{len(steps)}] ⏳ {s.get('name')}: {s.get('desc')}")
            self.steps_list.addItem(item)
        self.progress_bar.setValue(5)
        self._refresh_history()

    def _on_step_started(self, idx: int, name: str, desc: str):
        self.lbl_step_info.setText(f"Active Step: {name} — {desc}")
        if idx < self.steps_list.count():
            item = self.steps_list.item(idx)
            item.setText(f"[{idx+1}/{self.steps_list.count()}] ⚙️ {name}: {desc}")
            item.setForeground(QColor("#00f0ff"))

    def _on_step_progress(self, idx: int, pct: int, status: str):
        total = max(1, self.steps_list.count())
        overall = int((idx / total) * 100 + (pct / total))
        self.progress_bar.setValue(min(100, overall))

    def _on_step_completed(self, idx: int, name: str, result: str):
        if idx < self.steps_list.count():
            item = self.steps_list.item(idx)
            item.setText(f"[{idx+1}/{self.steps_list.count()}] ✅ {name}: {result[:45]}")
            item.setForeground(QColor("#00ff88"))

    def _on_action_preview(self, app: str, desc: str):
        self.lbl_app_target.setText(f"TARGET: {app.upper()}")

    def _on_task_finished(self, task_id: str, msg: str):
        self.progress_bar.setValue(100)
        self.lbl_step_info.setText(f"Finished: {msg[:60]}")
        self._refresh_history()

    def _append_log(self, level: str, msg: str, ts: str):
        color = "#00ff88" if level == "INFO" else ("#ffb020" if level == "WARNING" else "#ff3344")
        self.terminal_view.append(f"<span style='color:#6bd4ff;'>[{ts}]</span> <span style='color:{color}; font-weight:bold;'>[{level}]</span> <span style='color:#e0f0ff;'>{msg}</span>")

    def _refresh_history(self):
        try:
            tasks = self.db.get_recent_tasks(8)
            self.history_list.clear()
            for t in tasks:
                icon = "✅" if t["status"] == "COMPLETED" else ("❌" if t["status"] == "FAILED" else "⏹")
                self.history_list.addItem(f"{icon} [{t['task_id']}] {t['command']} — {t['status']}")
        except Exception:
            pass
