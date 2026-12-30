from PySide6.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QTextEdit
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont

class ApprovalDialog(QDialog):
    """Futuristic modal dialog requesting human authorization for sensitive computer operations."""

    def __init__(self, action_type: str, details: dict, parent=None):
        super().__init__(parent)
        self.setWindowTitle("ARA SECURITY CLEARANCE REQUIRED")
        self.setFixedSize(500, 320)
        self.setWindowFlags(Qt.Dialog | Qt.CustomizeWindowHint | Qt.WindowTitleHint)
        self.setStyleSheet("""
            QDialog {
                background-color: #030a16;
                border: 2px solid #ffb020;
                border-radius: 8px;
            }
            QLabel {
                color: #00f0ff;
                font-family: 'Segoe UI', sans-serif;
            }
            QTextEdit {
                background-color: #051326;
                color: #6bd4ff;
                border: 1px solid #0d4361;
                border-radius: 4px;
                font-family: 'Consolas', monospace;
                font-size: 12px;
            }
            QPushButton#btn_approve {
                background-color: #008855;
                color: #ffffff;
                border: 1px solid #00ff88;
                border-radius: 4px;
                padding: 10px 20px;
                font-weight: bold;
                font-size: 13px;
            }
            QPushButton#btn_approve:hover {
                background-color: #00aa66;
            }
            QPushButton#btn_reject {
                background-color: #881122;
                color: #ffffff;
                border: 1px solid #ff3344;
                border-radius: 4px;
                padding: 10px 20px;
                font-weight: bold;
                font-size: 13px;
            }
            QPushButton#btn_reject:hover {
                background-color: #aa1133;
            }
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(14)

        # Header
        header = QLabel(f"⚠️ AUTHORIZATION REQUIRED: {action_type.upper()}")
        font_h = QFont("Segoe UI", 13, QFont.Bold)
        header.setFont(font_h)
        header.setStyleSheet("color: #ffb020;")
        layout.addWidget(header)

        sub = QLabel("ARA is about to execute a high-privilege or external operation. Do you authorize this action?")
        sub.setWordWrap(True)
        sub.setStyleSheet("color: #a0d8ef; font-size: 12px;")
        layout.addWidget(sub)

        # Details box
        details_box = QTextEdit()
        details_box.setReadOnly(True)
        text_lines = [f"ACTION: {action_type}"]
        for k, v in details.items():
            text_lines.append(f"{k.upper()}: {v}")
        details_box.setPlainText("\n".join(text_lines))
        layout.addWidget(details_box)

        # Buttons
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(15)

        self.btn_reject = QPushButton("REJECT / CANCEL")
        self.btn_reject.setObjectName("btn_reject")
        self.btn_reject.clicked.connect(self.reject)
        btn_layout.addWidget(self.btn_reject)

        self.btn_approve = QPushButton("APPROVE ACTION")
        self.btn_approve.setObjectName("btn_approve")
        self.btn_approve.clicked.connect(self.accept)
        btn_layout.addWidget(self.btn_approve)

        layout.addLayout(btn_layout)
