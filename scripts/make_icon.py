"""Writes data/stentor.ico for the Start menu shortcut."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtGui import QGuiApplication

from stentor import DATA, theme

app = QGuiApplication([])
DATA.mkdir(exist_ok=True)
if not theme.mark(256).save(str(DATA / "stentor.ico"), "ICO"):
    sys.exit("Could not write the icon")
