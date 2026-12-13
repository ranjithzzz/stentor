"""Palette, type and stylesheet.

A deep green sidebar beside a soft white page. A few cards are green:
dark ones carry white text, the pale one carries dark text. EMBER is for errors.
"""
import ctypes

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QLinearGradient, QPainter, QPen, QPixmap, QRadialGradient

INK = "#031009"
DEEP, EMERALD, MINT = "#0A5A32", "#33B071", "#36FB9D"
SNOW, MIST, EDGE, EMBER = "#F2FBF6", "#A9CBBA", "#4A7862", "#FF8A47"
PALE, LEAF = "#B8FFDB", "#0B7A4B"
# Dimmed on purpose: pure white is too bright at night.
PAPER, CARD, SAGE, LINE = "#D2DDD6", "#E0E9E3", "#B2D2BF", "#BFCEC5"
TEXT, SOFT = "#0A2418", "#385346"

# Bahnschrift is an instrument-panel face that ships with Windows.
DISPLAY = "Bahnschrift"
BODY = "Segoe UI Variable Text"

QSS = f"""
* {{ font-family: "{BODY}", "Segoe UI"; font-size: 14px; color: {TEXT}; }}
QWidget#page, QWidget#list, QScrollArea, QLabel {{ background: transparent; border: 0; }}
QLabel#wordmark {{ font-family: "{DISPLAY}"; font-size: 22px; font-weight: 600; color: {SNOW}; }}
QLabel#title {{ font-family: "{DISPLAY}"; font-size: 24px; font-weight: 600; }}
QLabel#day {{ font-family: "{DISPLAY}"; font-size: 16px; font-weight: 600; }}
QLabel#quiet {{ color: {SOFT}; }}
QLabel#pill {{ background: #A5CAB3; border: 1px solid {EDGE}; border-radius: 18px; padding: 0 15px;
    min-height: 34px; max-height: 34px; }}
QLabel#pill[live="true"] {{ background: {MINT}; border-color: {MINT}; color: {INK}; font-weight: 600; }}
QLabel#problem {{ color: #8F3300; }}
QWidget[dark="true"] QLabel, QWidget[dark="true"] QPushButton {{ color: {SNOW}; }}
QWidget[dark="true"] QLabel#quiet {{ color: {MIST}; }}
QWidget[dark="true"] QLabel#tag {{ background: rgba(255, 255, 255, 28); border-radius: 12px;
    padding: 4px 11px; font-size: 13px; }}
QPushButton {{ background: {CARD}; border: 1px solid {EDGE}; border-radius: 10px; padding: 8px 15px;
    min-height: 22px; }}
QPushButton:hover {{ background: #CFDED5; }}
QPushButton:pressed {{ background: {SAGE}; }}
QPushButton:disabled {{ color: {SOFT}; }}
QPushButton:focus {{ border: 2px solid {LEAF}; padding: 7px 14px; }}
QPushButton#entry {{ background: transparent; padding: 0; border: 0; border-bottom: 2px solid transparent;
    text-align: left; font-size: 15px;
    font-weight: 600; border-radius: 0; }}
QPushButton#entry:focus {{ border-bottom-color: {LEAF}; }}
QWidget[dark="true"] QPushButton#entry:focus {{ border-bottom-color: {SNOW}; }}
QPushButton#round {{ border: 2px solid transparent; border-radius: 17px; padding: 0;
    min-width: 30px; max-width: 30px; min-height: 30px; max-height: 30px; background: #CDDBD3; }}
QPushButton#round:hover {{ background: {SAGE}; }}
QPushButton#round:focus {{ border-color: {LEAF}; }}
QWidget[dark="true"] QPushButton#round {{ background: rgba(255, 255, 255, 28); }}
QWidget[dark="true"] QPushButton#round:hover {{ background: rgba(255, 255, 255, 55); }}
QWidget[dark="true"] QPushButton#round:focus {{ border-color: {SNOW}; }}
QPushButton#small, QPushButton#primary {{ background: {LEAF}; color: {SNOW}; font-weight: 600;
    border: 2px solid {LEAF}; }}
QPushButton#small {{ font-size: 13px; border-radius: 14px; padding: 2px 12px; }}
QPushButton#primary {{ padding: 7px 14px; }}
QPushButton#small:hover, QPushButton#primary:hover {{ background: #096540; border-color: #096540; }}
QPushButton#small:pressed, QPushButton#primary:pressed {{ background: {DEEP}; }}
QPushButton#small:focus, QPushButton#primary:focus {{ border-color: {INK}; }}
QPushButton#small:disabled {{ background: transparent; border-color: {EDGE}; color: {SOFT}; }}
QLineEdit, QPlainTextEdit, QComboBox {{ background: {CARD};
    border: 1px solid {EDGE}; border-radius: 10px; padding: 8px 10px; min-height: 22px;
    selection-background-color: {MINT}; selection-color: {INK}; }}
QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus {{ border: 2px solid {LEAF}; padding: 7px 9px; }}
QPlainTextEdit#note, QPlainTextEdit#note:focus {{ background: transparent; border: 0; padding: 0; }}
QLineEdit, QPlainTextEdit {{ placeholder-text-color: {SOFT}; }}
QComboBox::drop-down {{ border: 0; width: 34px; }}
QComboBox::down-arrow {{ image: url("ARROW"); width: 14px; height: 14px; }}
QComboBox QAbstractItemView {{ background: {CARD}; border: 1px solid {EDGE};
    selection-background-color: {SAGE}; selection-color: {TEXT}; outline: 0; }}
QCheckBox {{ spacing: 12px; min-height: 28px; background: transparent; }}
QCheckBox::indicator {{ width: 18px; height: 18px; border: 1px solid {EDGE}; border-radius: 5px;
    background: {CARD}; }}
QCheckBox::indicator:hover {{ background: #CFDED5; }}
QCheckBox::indicator:checked {{ background: {LEAF}; border: 1px solid {LEAF}; image: url("CHECK"); }}
QCheckBox::indicator:focus {{ border: 2px solid {INK}; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 0; }}
QScrollBar::handle:vertical {{ background: {EDGE}; border-radius: 5px; min-height: 36px; }}
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{
    height: 0; background: transparent; }}
QToolTip {{ background: {INK}; color: {SNOW}; border: 0; padding: 4px 8px; }}
QMenu {{ background: {CARD}; border: 1px solid {EDGE}; padding: 6px; }}
QMenu::item {{ padding: 7px 22px; border-radius: 5px; }}
QMenu::item:selected {{ background: {SAGE}; }}
QMenu::item:disabled {{ color: {SOFT}; }}
"""


def tint(color, alpha):
    out = QColor(color)
    out.setAlphaF(max(0.0, min(1.0, alpha)))
    return out


def pen(color, width):
    return QPen(QColor(color), width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)


def glow(center, radius, color, alpha):
    """A soft pool of light."""
    out = QRadialGradient(center, radius)
    out.setColorAt(0, tint(color, alpha))
    out.setColorAt(0.5, tint(color, alpha * 0.35))
    out.setColorAt(1, tint(color, 0))
    return out


def mark(size, live=False):
    """Seven of the fifty voices on a lit green tile."""
    pix = QPixmap(size, size)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    tile = QLinearGradient(0, 0, 0, size)
    tile.setColorAt(0, QColor(MINT if live else "#1E965A"))
    tile.setColorAt(1, QColor(EMERALD if live else DEEP))
    p.setPen(Qt.NoPen)
    p.setBrush(tile)
    p.drawRoundedRect(QRectF(0, 0, size, size), size * 0.26, size * 0.26)
    p.setPen(pen(INK if live else SNOW, max(1.3, size * 0.062)))
    for i, height in enumerate((0.05, 0.2, 0.42, 0.64, 0.42, 0.2, 0.05)):
        x = size * (0.2 + 0.1 * i)
        p.drawLine(QPointF(x, size * (0.5 - height / 2)), QPointF(x, size * (0.5 + height / 2)))
    p.end()
    return pix


def icon(live=False):
    out = QIcon()
    for size in (16, 20, 24, 32, 48, 64, 256):
        out.addPixmap(mark(size, live))
    return out


def stylesheet(folder):
    """Qt style sheets can only draw marks from image files, so write them out first."""
    folder.mkdir(parents=True, exist_ok=True)
    check = _stroke(folder / "check.png", SNOW, [(9, 19), (15, 25), (27, 11)])
    arrow = _stroke(folder / "arrow.png", TEXT, [(8, 13), (18, 23), (28, 13)])
    return QSS.replace("CHECK", check).replace("ARROW", arrow)


def _stroke(path, color, points):
    pix = QPixmap(36, 36)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(pen(color, 4.5))
    p.drawPolyline([QPointF(x, y) for x, y in points])
    p.end()
    pix.save(str(path))
    return path.as_posix()


def motion_allowed():
    on = ctypes.c_int(1)
    ctypes.windll.user32.SystemParametersInfoW(0x1042, 0, ctypes.byref(on), 0)
    return bool(on.value)
