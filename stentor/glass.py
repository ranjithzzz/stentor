"""The look of the window: icons, the green and white backdrop, and the cards."""
import numpy as np
from PySide6.QtCore import QByteArray, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QVBoxLayout, QWidget

from . import theme

ICONS = {
    "dashboard": "M3 11L10 4L17 11M5 9.5V16H15V9.5",
    "dictionary": "M4 4H9Q10 4 10 5.5V17Q10 15.5 8.5 15.5H4ZM16 4H11Q10 4 10 5.5V17Q10 15.5 11.5 15.5H16Z",
    "snippets": "M7 5L3 10L7 15M13 5L17 10L13 15",
    "settings": "M4 6H11M15 6H16M4 14H5M9 14H16M13 4V8M7 12V16",
    "copy": "M7 7H16V16H7ZM4 13V4H13",
    "check": "M4 10.5L8.5 15L16 6",
    "delete": "M4 6H16M8 6V4H12V6M6 6L7 16H13L14 6",
}


def icon(name, size, color, ratio=1.0):
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 20 20"><path d="{ICONS[name]}" '
           f'fill="none" stroke="{color}" stroke-width="1.7" stroke-linecap="round" '
           'stroke-linejoin="round"/></svg>')
    pix = QPixmap(round(size * ratio), round(size * ratio))
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    QSvgRenderer(QByteArray(svg.encode())).render(p)
    p.end()
    pix.setDevicePixelRatio(ratio)
    return pix


def backdrop(width, height, sidebar, radius):
    """A deep green sidebar, lit from below, with the white page curving in beside it."""
    pix = QPixmap(width, height)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    side = QLinearGradient(0, 0, 0, height)
    side.setColorAt(0, QColor("#04140C"))
    side.setColorAt(0.55, QColor("#06281A"))
    side.setColorAt(1, QColor("#0A4A2C"))
    p.fillRect(pix.rect(), side)
    p.fillRect(pix.rect(), theme.glow(QPointF(0, height), sidebar * 1.5, theme.EMERALD, 0.20))
    # Fine grain hides the stripes that 8-bit screens show in dark gradients.
    grain = np.zeros((128, 128, 4), np.uint8)
    grain[..., 3] = np.random.default_rng(1).integers(0, 14, (128, 128))
    image = QImage(grain.tobytes(), 128, 128, QImage.Format_ARGB32)
    p.drawTiledPixmap(pix.rect(), QPixmap.fromImage(image))
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(theme.PAPER))
    p.drawRoundedRect(QRectF(sidebar, 0, width - sidebar + radius, height), radius, radius)
    p.end()
    return pix


def rim(p, rect, radius, color, strength):
    """A hairline edge, brightest where the light comes from."""
    edge = QLinearGradient(rect.topLeft(), rect.bottomRight())
    edge.setColorAt(0, theme.tint(color, strength))
    edge.setColorAt(0.45, theme.tint(color, strength * 0.25))
    edge.setColorAt(1, theme.tint(color, strength * 0.5))
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(edge, 1))
    p.drawRoundedRect(rect.adjusted(0.5, 0.5, -0.5, -0.5), radius, radius)


class Panel(QWidget):
    """A card: white, pale "sage", dark "deep", or "lit" for the open one. A "tray" holds others."""

    FILLS = {"card": (theme.CARD, theme.CARD), "sage": ("#BCD9C7", "#A5CAB3"),
             "deep": ("#06190F", "#0C3B26"), "lit": ("#05170E", "#0B5C38"),
             "tray": ("#C3D0C8", "#C3D0C8")}

    def __init__(self, radius=18, margins=(18, 16, 18, 16), look="card"):
        super().__init__()
        self._radius = radius
        self.column = QVBoxLayout(self)
        self.column.setContentsMargins(*margins)
        self.column.setSpacing(6)
        self.set_look(look)

    def set_look(self, look):
        self.look = look
        self.setProperty("dark", look in ("deep", "lit"))
        # Qt works out text colours once, so ask it to look again.
        for child in self.findChildren(QWidget):
            child.style().unpolish(child)
            child.style().polish(child)
        self.update()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        rect = QRectF(self.rect())
        shape = QPainterPath()
        shape.addRoundedRect(rect, self._radius, self._radius)
        fill = QLinearGradient(rect.topLeft(), rect.bottomLeft())
        for at, color in enumerate(self.FILLS[self.look]):
            fill.setColorAt(at, QColor(color))
        p.fillPath(shape, fill)
        if self.look == "lit":
            p.save()
            p.setClipPath(shape)
            p.translate(rect.center().x(), rect.bottom() + 4)
            p.scale(rect.width() * 0.6 / 24, 1)
            p.fillRect(QRectF(-24, -24, 48, 24), theme.glow(QPointF(0, 0), 24, theme.MINT, 0.8))
            p.restore()
        if self.property("dark"):
            rim(p, rect, self._radius, theme.PALE, 0.3)
        elif self.look == "card":
            p.setPen(QPen(QColor(theme.LINE), 1))
            p.drawRoundedRect(rect.adjusted(0.5, 0.5, -0.5, -0.5), self._radius, self._radius)
