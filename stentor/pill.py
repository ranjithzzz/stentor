"""The recording bar. It never takes focus, so your cursor stays where you are typing."""
from PySide6.QtCore import QElapsedTimer, QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import (
    QColor, QCursor, QFont, QFontMetricsF, QGuiApplication, QLinearGradient, QPainter, QPainterPath,
    QPen,
)
from PySide6.QtWidgets import QWidget

from . import theme
from .voices import Voices

HEIGHT = 36
WIDTHS = {"listening": 164, "handsfree": 232, "working": HEIGHT, "done": HEIGHT}
DONE_MS = 420


class Pill(QWidget):
    cancelled = Signal()
    accepted = Signal()

    def __init__(self, wave):
        super().__init__(None, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint
                         | Qt.WindowDoesNotAcceptFocus | Qt.NoDropShadowWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setMouseTracking(True)
        self.setAccessibleName("Stentor recording bar")
        self.setWindowTitle("Stentor recording bar")
        self.resize(480, 72)
        self._wave = wave
        self._voices = Voices()
        self._state, self._face, self._text = "hidden", "listening", ""
        self._width = self._opacity = self._tick_drawn = self._shine = 0.0
        self._hover = None
        self._font = QFont(theme.BODY)
        self._font.setPixelSize(13)
        self._clock = QElapsedTimer()
        self._tick = QTimer(self)
        self._tick.setInterval(16)
        self._tick.timeout.connect(self._step)
        self._hide = QTimer(self)
        self._hide.setSingleShot(True)
        self._hide.timeout.connect(lambda: self.set_state("hidden"))

    @property
    def state(self):
        return self._state

    def set_state(self, state, text="", linger=2600):
        self._hide.stop()
        if state != "hidden" and self._state == "hidden" and self._opacity < 0.05:
            self._place()
            self._voices.reset()
            self._width = HEIGHT
        if state == "done":
            self._tick_drawn = 0.0
            self._hide.start(DONE_MS)
        self._state = state
        # While fading out, keep drawing what was last on screen.
        if state != "hidden":
            self._face = state
        if text:
            self._text = text
        self.setCursor(Qt.ArrowCursor)
        self._hover = None
        if state == "message":
            self._hide.start(linger)
        if state != "hidden" or self._opacity > 0:
            self.show()
            if not self._tick.isActive():
                self._clock.restart()
                self._tick.start()

    def _place(self):
        screen = QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen()
        area = screen.availableGeometry()
        self.move(area.center().x() - self.width() // 2, area.bottom() - self.height())

    def _target_width(self):
        if self._state == "message":
            text = QFontMetricsF(self._font).horizontalAdvance(self._text)
            return min(self.width() - 24, text + 40)
        return WIDTHS.get(self._state, self._width)

    def _step(self):
        dt = min(0.05, self._clock.restart() / 1000)
        calm = not theme.motion_allowed()
        shown = self._state != "hidden"
        fade = 1.0 if calm else min(1.0, dt * (26 if shown else 14))
        self._opacity += (shown - self._opacity) * fade
        self._width += (self._target_width() - self._width) * (1.0 if calm else min(1.0, dt * 18))
        live = self._state in ("listening", "handsfree")
        gather = self._face in ("working", "done")
        self._voices.step(dt, self._wave() if live else None, gather, calm)
        self._tick_drawn = 1.0 if calm else min(1.0, self._tick_drawn + dt * 6)
        if not calm:
            self._shine = (self._shine + dt * (0.22 + 0.9 * self._voices.energy)) % 1.0
        if not shown and self._opacity < 0.02:
            self._opacity = 0.0
            self._tick.stop()
            self.hide()
        elif (self._state == "message" and self._opacity > 0.99
              and abs(self._width - self._target_width()) < 0.5):
            self._tick.stop()
        self.update()

    def _body(self):
        return QRectF((self.width() - self._width) / 2, (self.height() - HEIGHT) / 2,
                      self._width, HEIGHT)

    def _buttons(self):
        b = self._body()
        return {"cancel": QRectF(b.left(), b.top(), 38, HEIGHT),
                "accept": QRectF(b.right() - 38, b.top(), 38, HEIGHT)}

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setOpacity(self._opacity)
        body = self._body()
        live = self._state in ("listening", "handsfree")
        self._paint_halo(p, body, 0.10 + 0.75 * self._voices.energy if live else 0.08)
        self._paint_glass(p, body)
        if self._face == "message":
            p.setFont(self._font)
            p.setPen(QColor(theme.SNOW))
            p.drawText(body, Qt.AlignCenter, self._text)
            return
        if self._face == "done":
            self._paint_check(p, body.center())
            return
        # Keep the ring round and centred while the bar is still shrinking around it.
        margin = (42 if self._face == "handsfree" else 18) * (1 - self._voices.ring)
        line = body.adjusted(margin, 4, -margin, -4)
        if line.width() > 4:
            self._voices.paint(p, line, 10.5)
        if self._face == "handsfree" and self._width > 210:
            self._paint_buttons(p)

    def _paint_halo(self, p, body, strength):
        p.setPen(Qt.NoPen)
        for grow in range(14, 0, -2):
            p.setBrush(theme.tint(theme.MINT, strength * 0.13 * (1 - grow / 16)))
            r = HEIGHT / 2 + grow
            p.drawRoundedRect(body.adjusted(-grow, -grow, grow, grow), r, r)

    def _paint_glass(self, p, body):
        """Dark green body, lit from above, with a slow sheen that your voice speeds up."""
        shape = QPainterPath()
        shape.addRoundedRect(body, HEIGHT / 2, HEIGHT / 2)
        fill = QLinearGradient(body.topLeft(), body.bottomLeft())
        fill.setColorAt(0, QColor("#0E4A30"))
        fill.setColorAt(0.55, QColor("#07281B"))
        fill.setColorAt(1, QColor("#051A11"))
        p.setPen(Qt.NoPen)
        p.setBrush(fill)
        p.drawPath(shape)
        p.save()
        p.setClipPath(shape)
        x = body.left() - 50 + self._shine * (body.width() + 100)
        sheen = QLinearGradient(x - 46, 0, x + 46, 22)
        sheen.setColorAt(0, theme.tint(theme.MINT, 0))
        sheen.setColorAt(0.5, theme.tint(theme.MINT, 0.20))
        sheen.setColorAt(1, theme.tint(theme.MINT, 0))
        p.fillRect(body, sheen)
        p.restore()
        edge = QLinearGradient(body.topLeft(), body.bottomLeft())
        edge.setColorAt(0, theme.tint(theme.MINT, 0.45))
        edge.setColorAt(1, theme.tint(theme.MINT, 0.10))
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(edge, 1))
        p.drawPath(shape)

    def _paint_check(self, p, c):
        a, b, d = c + QPointF(-6.5, 0.5), c + QPointF(-2, 5), c + QPointF(7, -5.5)
        t = self._tick_drawn
        path = QPainterPath(a)
        path.lineTo(a + (b - a) * min(1.0, t * 2.5))
        if t > 0.4:
            path.lineTo(b + (d - b) * ((t - 0.4) / 0.6))
        p.setBrush(Qt.NoBrush)
        p.setPen(theme.pen("#FFFFFF", 2.6))
        p.drawPath(path)

    def _paint_buttons(self, p):
        for name, rect in self._buttons().items():
            c = rect.center()
            if self._hover == name:
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(theme.DEEP))
                p.drawEllipse(c, 13, 13)
            p.setBrush(Qt.NoBrush)
            p.setPen(theme.pen("#FFFFFF", 1.9))
            if name == "cancel":
                p.drawLine(c + QPointF(-3.8, -3.8), c + QPointF(3.8, 3.8))
                p.drawLine(c + QPointF(-3.8, 3.8), c + QPointF(3.8, -3.8))
            else:
                p.drawPolyline([c + QPointF(-4.8, 0.4), c + QPointF(-1.4, 3.8),
                                c + QPointF(5, -3.8)])

    def _hit(self, pos):
        if self._state != "handsfree":
            return None
        return next((n for n, r in self._buttons().items() if r.contains(pos)), None)

    def mouseMoveEvent(self, event):
        self._hover = self._hit(event.position())
        self.setCursor(Qt.PointingHandCursor if self._hover else Qt.ArrowCursor)

    def leaveEvent(self, _event):
        self._hover = None

    def mousePressEvent(self, event):
        hit = self._hit(event.position())
        if hit == "cancel":
            self.cancelled.emit()
        elif hit == "accept":
            self.accepted.emit()
