import ctypes
import os
import site
import sys
from pathlib import Path

root = Path(__file__).resolve().parent
sys.path.insert(0, str(root))
# The environment's own pythonw opens a console, so the shortcut runs the base one.
site.addsitedir(str(root / ".venv" / "Lib" / "site-packages"))
if sys.stdout is None:
    (root / "data").mkdir(exist_ok=True)
    sys.stdout = sys.stderr = open(root / "data" / "stentor.log", "w", buffering=1, encoding="utf-8")
# Without its own ID, Windows groups the window under Python on the taskbar.
ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Stentor.Dictation")

from stentor.app import main

code = main()
sys.stdout.flush()
# The hook and engine threads never return, so skip waiting for them.
os._exit(code)
