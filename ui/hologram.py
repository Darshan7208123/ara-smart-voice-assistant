import math
from PySide6.QtCore import Qt, QTimer, QRectF
from PySide6.QtGui import QPainter, QColor, QPen, QBrush, QRadialGradient, QFont
from PySide6.QtWidgets import QWidget

class HologramWidget(QWidget):
    """
    Futuristic holographic core widget for ARA with concentric rotating scanning rings,
    radar ticks, particle dots, and a glowing pulsing central reactor.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(220, 220)
        self.setMaximumHeight(280)

        # Animation states
        self.angle_outer = 0.0
        self.angle_middle = 0.0
        self.angle_inner = 0.0
        self.pulse = 0.0
        self.pulse_dir = 1
        self.state_label = "STANDBY"

        # Colors
        self.color_core = QColor(0, 240, 255)
        self.color_ring = QColor(0, 180, 240, 160)
        self.color_glow = QColor(0, 120, 200, 70)
        self.color_amber = QColor(255, 176, 32)
        self.color_red = QColor(255, 51, 68)

        # 30 FPS smooth animation timer
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._animate_step)
        self.timer.start(33)

    def set_state(self, state: str):
        """Update display state (e.g. STANDBY, LISTENING, THINKING, EXECUTING, SPEAKING, ERROR)."""
        self.state_label = state.upper()
        self.update()

    def _animate_step(self):
        # Rotation speeds depend on state
        speed = 1.0
        if self.state_label == "THINKING":
            speed = 2.5
        elif self.state_label == "EXECUTING":
            speed = 1.8
        elif self.state_label == "LISTENING":
            speed = 1.2

        self.angle_outer = (self.angle_outer + 0.8 * speed) % 360
        self.angle_middle = (self.angle_middle - 1.2 * speed) % 360
        self.angle_inner = (self.angle_inner + 2.0 * speed) % 360

        # Pulse breathing effect
        self.pulse += 0.04 * self.pulse_dir
        if self.pulse >= 1.0:
            self.pulse = 1.0
            self.pulse_dir = -1
        elif self.pulse <= 0.0:
            self.pulse = 0.0
            self.pulse_dir = 1

        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        width = self.width()
        height = self.height()
        center_x = width / 2.0
        center_y = height / 2.0 - 15.0 # leave room for label
        radius = min(center_x, center_y) - 10.0
        if radius < 30:
            return

        # Choose theme color based on status
        if self.state_label == "ERROR":
            active_core = self.color_red
            active_ring = QColor(255, 51, 68, 180)
        elif self.state_label in ["WAITING FOR APPROVAL", "THINKING"]:
            active_core = self.color_amber
            active_ring = QColor(255, 176, 32, 180)
        elif self.state_label == "LISTENING":
            active_core = QColor(0, 255, 136) # Neon green
            active_ring = QColor(0, 255, 136, 180)
        else:
            active_core = self.color_core
            active_ring = self.color_ring

        # 1. Outer Scanning Track (Dashed arcs)
        r_outer = radius * 0.95
        painter.save()
        painter.translate(center_x, center_y)
        painter.rotate(self.angle_outer)

        pen_outer = QPen(active_ring, 1.5, Qt.DashLine)
        pen_outer.setDashPattern([12, 10, 4, 10])
        painter.setPen(pen_outer)
        painter.drawEllipse(QRectF(-r_outer, -r_outer, r_outer * 2, r_outer * 2))

        # Satellite dots on outer ring
        for a in [0, 90, 180, 270]:
            rad = math.radians(a)
            dx = r_outer * math.cos(rad)
            dy = r_outer * math.sin(rad)
            painter.setBrush(QBrush(active_core))
            painter.setPen(Qt.NoPen)
            painter.drawEllipse(QRectF(dx - 3, dy - 3, 6, 6))
        painter.restore()

        # 2. Middle Counter-Rotating Ring with Tick Marks
        r_mid = radius * 0.72
        painter.save()
        painter.translate(center_x, center_y)
        painter.rotate(self.angle_middle)

        pen_mid = QPen(QColor(active_ring.red(), active_ring.green(), active_ring.blue(), 140), 1.2)
        painter.setPen(pen_mid)
        painter.setBrush(Qt.NoBrush)
        painter.drawEllipse(QRectF(-r_mid, -r_mid, r_mid * 2, r_mid * 2))

        # Arc segments
        pen_arc = QPen(active_core, 2.5)
        painter.setPen(pen_arc)
        painter.drawArc(QRectF(-r_mid, -r_mid, r_mid * 2, r_mid * 2), 30 * 16, 60 * 16)
        painter.drawArc(QRectF(-r_mid, -r_mid, r_mid * 2, r_mid * 2), 210 * 16, 60 * 16)

        # Tech tick marks
        pen_tick = QPen(active_core, 1.0)
        painter.setPen(pen_tick)
        for i in range(24):
            deg = i * 15
            rad = math.radians(deg)
            x1 = (r_mid - 4) * math.cos(rad)
            y1 = (r_mid - 4) * math.sin(rad)
            x2 = (r_mid + 4) * math.cos(rad)
            y2 = (r_mid + 4) * math.sin(rad)
            painter.drawLine(x1, y1, x2, y2)
        painter.restore()

        # 3. Inner Rotating Target Ring
        r_inner = radius * 0.48
        painter.save()
        painter.translate(center_x, center_y)
        painter.rotate(self.angle_inner)
        pen_inner = QPen(active_ring, 1.5, Qt.DotLine)
        painter.setPen(pen_inner)
        painter.drawEllipse(QRectF(-r_inner, -r_inner, r_inner * 2, r_inner * 2))
        painter.restore()

        # 4. Central Reactor Glow & Core Orb
        r_core = radius * 0.26 + (self.pulse * 5.0)
        radial_grad = QRadialGradient(center_x, center_y, r_core * 1.8)
        radial_grad.setColorAt(0.0, active_core)
        radial_grad.setColorAt(0.5, QColor(active_core.red(), active_core.green(), active_core.blue(), 180))
        radial_grad.setColorAt(1.0, QColor(0, 20, 50, 0))

        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(radial_grad))
        painter.drawEllipse(QRectF(center_x - r_core * 1.5, center_y - r_core * 1.5, r_core * 3.0, r_core * 3.0))

        # Solid inner bright core
        painter.setBrush(QBrush(QColor(220, 250, 255)))
        painter.drawEllipse(QRectF(center_x - r_core * 0.5, center_y - r_core * 0.5, r_core, r_core))

        # 5. State Label Underneath
        painter.setPen(QPen(active_core))
        font = QFont("Consolas", 10, QFont.Bold)
        font.setLetterSpacing(QFont.AbsoluteSpacing, 3)
        painter.setFont(font)
        label_rect = QRectF(0, height - 28, width, 24)
        painter.drawText(label_rect, Qt.AlignCenter, self.state_label)
