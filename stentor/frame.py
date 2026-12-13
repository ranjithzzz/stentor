"""One rounded window in place of the Windows title bar: its buttons, dragging and resizing."""
from PySide6.QtCore import QPointF, QRect, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath
from PySide6.QtWidgets import QHBoxLayout, QPushButton, QWidget

from . import theme
from .glass import rim

MARGIN, RADIUS = 14, 24  # The margin holds the shadow and the resize grips.
STRIP, TOP = 34, 70  # Height of the window buttons, and of the area that drags.


class Control(QPushButton):
    """Minimise, maximise or close, drawn like the Windows ones."""

    def __init__(self, name, on_click):
        super().__init__()
        self._name = name
        self.setFixedSize(46, STRIP)
        self.setFocusPolicy(Qt.TabFocus)
        self.setCursor(Qt.PointingHandCursor)
        self.setAccessibleName(name)
        self.setToolTip(name)
        self.clicked.connect(lambda: on_click())

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        close, full = self._name == "Close", self.window().isMaximized()
        rect = QRectF(self.rect())
        if self.underMouse():
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#C42B1C") if close else theme.tint(theme.TEXT, 0.10))
            p.setOpacity(0.8 if self.isDown() else 1)
            if close and not full:
                # Follow the window's curve: only the top right corner is round.
                p.setClipRect(rect)
                p.drawRoundedRect(rect.adjusted(-RADIUS, 0, 0, RADIUS), RADIUS, RADIUS)
                p.setClipping(False)
            else:
                p.drawRect(rect)
            p.setOpacity(1)
        if self.hasFocus():
            p.setBrush(Qt.NoBrush)
            p.setPen(theme.pen(theme.LEAF, 2))
            p.drawRoundedRect(rect.adjusted(5, 4, -5, -4), 6, 6)
        p.setBrush(Qt.NoBrush)
        p.setPen(theme.pen("#FFFFFF" if close and self.underMouse() else theme.TEXT, 1.1))
        c = QPointF(int(rect.center().x()) + 0.5, int(rect.center().y()) + 0.5)
        if close:
            p.drawLine(c + QPointF(-5, -5), c + QPointF(5, 5))
            p.drawLine(c + QPointF(-5, 5), c + QPointF(5, -5))
        elif self._name == "Minimise":
            p.drawLine(c + QPointF(-5, 0), c + QPointF(5, 0))
        elif full:
            p.drawRoundedRect(QRectF(c.x() - 5, c.y() - 3, 8, 8), 1.5, 1.5)
            p.drawPolyline([c + QPointF(-2.5, -5), c + QPointF(5, -5), c + QPointF(5, 2.5)])
        else:
            p.drawRoundedRect(QRectF(c.x() - 5, c.y() - 5, 10, 10), 1.5, 1.5)


class Controls(QWidget):
    def __init__(self, window):
        super().__init__(window)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(0)
        for name, action in (("Minimise", window.showMinimized), ("Maximise", window.toggle_size),
                             ("Close", window.close)):
            row.addWidget(Control(name, action))
        self.setFixedSize(3 * 46, STRIP)


class Grip(QWidget):
    """An invisible edge or corner. x and y are -1, 0 or 1: the side it moves."""

    def __init__(self, window, x, y):
        super().__init__(window)
        self._x, self._y = x, y
        self._from = None
        self.setCursor(Qt.SizeHorCursor if not y else Qt.SizeVerCursor if not x
                       else Qt.SizeFDiagCursor if x == y else Qt.SizeBDiagCursor)

    def place(self, width, height):
        reach, corner = MARGIN + 4, MARGIN + 12

        def span(side, length):
            if side:
                size = corner if self._x and self._y else reach
                return (0 if side < 0 else length - size), size
            return corner, length - 2 * corner

        (x, w), (y, h) = span(self._x, width), span(self._y, height)
        self.setGeometry(x, y, w, h)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._from = event.globalPosition().toPoint(), self.window().geometry()

    def mouseMoveEvent(self, event):
        if self._from is None:
            return
        start, was = self._from
        moved, window = event.globalPosition().toPoint() - start, self.window()
        width = max(window.minimumWidth(), was.width() + self._x * moved.x())
        height = max(window.minimumHeight(), was.height() + self._y * moved.y())
        window.setGeometry(QRect(was.right() + 1 - width if self._x < 0 else was.x(),
                                 was.bottom() + 1 - height if self._y < 0 else was.y(),
                                 width, height))

    def mouseReleaseEvent(self, _event):
        self._from = None


class Framed(QWidget):
    """A window that is a single rounded pane. Drag it by its top."""

    def __init__(self):
        super().__init__(None, Qt.Window | Qt.FramelessWindowHint | Qt.WindowSystemMenuHint
                         | Qt.WindowMinMaxButtonsHint | Qt.WindowCloseButtonHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self._grips = [Grip(self, x, y) for x in (-1, 0, 1) for y in (-1, 0, 1) if x or y]
        self._controls = Controls(self)

    def edge(self):
        return 0 if self.isMaximized() else MARGIN

    def toggle_size(self):
        self.showNormal() if self.isMaximized() else self.showMaximized()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        edge = self.edge()
        self.layout().setContentsMargins(edge, edge, edge, edge)
        for grip in self._grips:
            grip.setVisible(edge > 0)
            grip.place(self.width(), self.height())
            grip.raise_()
        self._controls.move(self.width() - edge - self._controls.width(), edge)
        self._controls.raise_()

    def _on_top(self, event):
        return (event.button() == Qt.LeftButton
                and event.position().y() < self.edge() + TOP)

    def mousePressEvent(self, event):
        if self._on_top(event):
            self.windowHandle().startSystemMove()

    def mouseDoubleClickEvent(self, event):
        if self._on_top(event):
            self.toggle_size()

    def paint_pane(self, p, picture):
        """Draw picture as the pane, with a soft shadow around it."""
        p.setRenderHint(QPainter.Antialiasing)
        edge = self.edge()
        pane = QRectF(self.rect()).adjusted(edge, edge, -edge, -edge)
        if not edge:
            p.drawPixmap(0, 0, picture)
            return
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 4))
        for grow in range(1, edge - 1):
            p.drawRoundedRect(pane.adjusted(-grow, 2 - grow, grow, grow + 1),
                              RADIUS + grow, RADIUS + grow)
        shape = QPainterPath()
        shape.addRoundedRect(pane, RADIUS, RADIUS)
        p.save()
        p.translate(pane.topLeft())
        p.setBrush(picture)
        p.drawPath(shape.translated(-pane.topLeft()))
        p.restore()
        rim(p, pane, RADIUS, theme.INK, 0.3)
