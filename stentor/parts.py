"""Small widgets shared by every page."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QComboBox, QLabel, QPushButton, QScrollArea, QVBoxLayout, QWidget


def label(text, name="", wrap=False):
    out = QLabel(text)
    out.setObjectName(name)
    out.setWordWrap(wrap)
    out.setTextFormat(Qt.PlainText)
    return out


def button(text, on_click, name="", accessible=""):
    out = QPushButton(text)
    out.setObjectName(name)
    out.setCursor(Qt.PointingHandCursor)
    out.setFocusPolicy(Qt.TabFocus)
    out.setAccessibleName(accessible or text)
    out.clicked.connect(lambda: on_click())
    return out


def clear(layout):
    while layout.count():
        item = layout.takeAt(0)
        if item.widget():
            item.widget().hide()
            item.widget().deleteLater()


def scroller(name):
    inner = QWidget()
    inner.setObjectName("list")
    column = QVBoxLayout(inner)
    column.setContentsMargins(0, 0, 12, 0)
    column.setSpacing(4)
    area = QScrollArea()
    area.setAccessibleName(name)
    area.setWidgetResizable(True)
    area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    area.setWidget(inner)
    return area, column


class Choice(QComboBox):
    """A dropdown the mouse wheel cannot change by accident while the page scrolls."""

    def wheelEvent(self, event):
        event.ignore()
