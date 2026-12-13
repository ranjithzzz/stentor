"""Wires the hotkey, microphone, engine, recording bar and window together."""
import sys
import time

from PySide6.QtCore import QMimeData, QObject, QTimer, Signal
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from . import DATA, theme, win
from .audio import Recorder
from .engine import Engine
from .pill import Pill
from .store import Store
from .textproc import clean, count_fillers, word_count
from .window import Window

TAP = 0.3
DOUBLE_TAP_MS = 400
MAX_SECONDS = 10 * 60
# A pasted line break can run a command here, so steps stay in one paragraph.
TERMINALS = {"windowsterminal", "powershell", "pwsh", "cmd", "conhost", "openconsole"}
CHAT_APPS = {"discord", "whatsapp", "whatsapp.root", "telegram", "slack"}
NO_HISTORY = 'application/x-qt-windows-mime;value="ExcludeClipboardContentFromMonitorProcessing"'


def one_shot(parent, ms, slot):
    timer = QTimer(parent)
    timer.setSingleShot(True)
    timer.setInterval(ms)
    timer.timeout.connect(slot)
    return timer


class App(QObject):
    """Signals carry worker-thread callbacks onto the GUI thread."""

    key = Signal(str)
    engine_ready = Signal()
    engine_failed = Signal(str)
    transcribed = Signal(int, str, float, float)
    mic_stopped = Signal(int)
    mic_failed = Signal(int)
    mics_listed = Signal(list)

    def __init__(self, store):
        super().__init__()
        self.store = store
        self.session = 0
        self.mode = "loading"
        self.pressed_at = 0.0
        self.last_text = ""
        self._restore = None
        self._pasted = ""

        self.engine = Engine(self.engine_ready.emit, self.engine_failed.emit, self.transcribed.emit)
        self.recorder = Recorder(self.engine.feed, self.mic_stopped.emit, self.mic_failed.emit)
        self.hook = win.HotkeyHook(self.key.emit, store.get("hotkey"))
        self.window = Window(store)
        self.pill = Pill(lambda: self.recorder.recent)

        self.key.connect(self.on_key)
        self.engine_ready.connect(self.on_ready)
        self.engine_failed.connect(self.on_failed)
        self.transcribed.connect(self.on_transcribed)
        self.mic_stopped.connect(self.on_mic_stopped)
        self.mic_failed.connect(self.on_mic_failed)
        self.mics_listed.connect(self.window.set_microphones)
        self.pill.accepted.connect(self.finish)
        self.pill.cancelled.connect(self.cancel)
        self.window.settings_changed.connect(self.on_setting)
        self.window.microphones_wanted.connect(
            lambda: self.recorder.list_microphones(self.mics_listed.emit))

        self.tap_timer = one_shot(self, DOUBLE_TAP_MS, self.cancel)
        self.limit = one_shot(self, MAX_SECONDS * 1000, self.finish)
        self.restore_timer = one_shot(self, 500, self.restore_clipboard)
        self.cleanup = QTimer(self)
        self.cleanup.setInterval(60 * 60 * 1000)
        self.cleanup.timeout.connect(self.delete_expired)
        self.cleanup.start()
        self.delete_expired()
        self._build_tray()
        self.window.set_state("loading")
        self.engine.start()
        self.recorder.start()
        self.hook.start()
        one_shot(self, 1500, self._check_hook).start()

    def _build_tray(self):
        self.icons = {False: theme.icon(), True: theme.icon(live=True)}
        self.tray = QSystemTrayIcon(self.icons[False], self)
        self.tray.setToolTip("Stentor")
        self.menu = QMenu()
        self.menu.addAction("Open Stentor", self.show_window)
        self.copy_action = self.menu.addAction("Copy last transcript", self.copy_last)
        self.copy_action.setEnabled(False)
        self.menu.addSeparator()
        self.menu.addAction("Quit", QApplication.quit)
        self.tray.setContextMenu(self.menu)
        self.tray.activated.connect(
            lambda why: self.show_window() if why == QSystemTrayIcon.Trigger else None)
        self.tray.show()

    def _check_hook(self):
        if self.hook.error:
            self.set_mode("error", self.hook.error)

    def show_window(self):
        self.window.showNormal()
        self.window.raise_()
        self.window.activateWindow()

    def copy_last(self):
        QApplication.clipboard().setText(self.last_text)

    def set_mode(self, mode, detail=""):
        self.mode = mode
        live = mode in ("listening", "handsfree")
        self.hook.recording = live
        self.tray.setIcon(self.icons[live])
        self.window.set_state(mode, detail)
        if live or mode == "working":
            self.pill.set_state(mode)

    def on_setting(self, key):
        if key == "hotkey":
            self.hook.set_hotkey(self.store.get("hotkey"))
            self.window.set_state(self.mode)

    def delete_expired(self):
        if self.store.delete_expired():
            self.window.refresh()

    def on_ready(self):
        if self.mode == "loading":
            self.set_mode("ready")

    def on_failed(self, message):
        print("engine:", message)
        if self.mode == "loading":
            self.set_mode("error", message)
            return
        self._quiet_timers()
        self.recorder.end(self.session, keep_tail=False)
        self.set_mode("ready")
        self.pill.set_state("message", "Something went wrong. Please say it again.")

    def on_key(self, event):
        if event == "press":
            self._press()
        elif event == "release" and self.mode == "listening":
            if time.monotonic() - self.pressed_at < TAP:
                self.tap_timer.start()
            else:
                self.finish()
        elif event == "interrupt" and self.mode == "listening":
            self.cancel()
        elif event == "escape":
            self.cancel()

    def _press(self):
        if self.mode == "loading":
            self.pill.set_state("message", "Still loading, one moment")
        elif self.mode == "error":
            self.show_window()
        elif self.mode == "handsfree":
            self.finish()
        elif self.mode == "listening" and self.tap_timer.isActive():
            self.tap_timer.stop()
            self.set_mode("handsfree")
        elif self.mode == "ready":
            self.session += 1
            self.pressed_at = time.monotonic()
            self.set_mode("listening")
            self.recorder.begin(self.session, self.store.get("microphone"))
            self.limit.start()

    def finish(self):
        if self.mode in ("listening", "handsfree"):
            self._quiet_timers()
            self.set_mode("working")
            self.recorder.end(self.session)

    def cancel(self):
        if self.mode in ("listening", "handsfree"):
            self._quiet_timers()
            self.engine.cancel(self.session)
            self.recorder.end(self.session, keep_tail=False)
            self.set_mode("ready")
            self.pill.set_state("hidden")

    def _quiet_timers(self):
        self.tap_timer.stop()
        self.limit.stop()

    def on_mic_stopped(self, session):
        if session == self.session and self.mode == "working":
            self.engine.finish(session)

    def on_mic_failed(self, session):
        if session == self.session and self.mode in ("listening", "handsfree", "working"):
            self._quiet_timers()
            self.engine.cancel(session)
            self.set_mode("ready")
            self.pill.set_state(
                "message", "Can't reach the microphone. Check Windows privacy settings.", 4500)

    def on_transcribed(self, session, raw, seconds, wait):
        if session != self.session or self.mode != "working":
            return
        print(f"{seconds:.1f}s spoken, {wait:.2f}s wait")
        self.set_mode("ready")
        words = [p[1:] for p in self.store.pairs("word")]
        snippets = [p[1:] for p in self.store.pairs("snippet")]
        app = win.foreground_app()
        lists = self.store.get("make_lists") and app.lower() not in TERMINALS
        text = clean(raw, words, snippets, self.store.get("remove_fillers"), lists,
                     self.store.get("fix_grammar"))
        if not text:
            self.pill.set_state("message", "Didn't catch that", 1500)
            return
        chatty = self.store.get("chat_style") and app.lower() in CHAT_APPS
        if chatty and "\n" not in text and text.endswith(".") and not text.endswith(".."):
            text = text[:-1]
        self.last_text = text
        self.copy_action.setEnabled(True)
        if self.store.get("keep_history"):
            fillers = count_fillers(raw) if self.store.get("remove_fillers") else 0
            self.store.add_history(text, app, word_count(text), seconds, fillers)
        space = self.store.get("trailing_space") and not text.endswith("\n")
        self.paste(text + (" " if space else ""))
        self.pill.set_state("done")
        self.window.refresh()

    def paste(self, text):
        clipboard = QApplication.clipboard()
        # A second dictation inside the restore window must not save the first one as "yours".
        if self._restore is None:
            self._restore = copy_mime(clipboard.mimeData())
        self.restore_timer.stop()
        data = QMimeData()
        data.setText(text)
        data.setData(NO_HISTORY, b"\x00\x00\x00\x00")
        clipboard.setMimeData(data)
        self._pasted = text
        win.send_paste()
        self.restore_timer.start()

    def restore_clipboard(self):
        clipboard = QApplication.clipboard()
        if self._restore is not None and clipboard.text() == self._pasted:
            clipboard.setMimeData(self._restore)
        self._restore = None


def copy_mime(source):
    out = QMimeData()
    for fmt in source.formats() if source else []:
        out.setData(fmt, source.data(fmt))
    if source and source.hasImage():
        out.setImageData(source.imageData())
    return out


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Stentor")
    app.setQuitOnLastWindowClosed(False)

    socket = QLocalSocket()
    socket.connectToServer("stentor-single")
    if socket.waitForConnected(300):
        return 0
    QLocalServer.removeServer("stentor-single")
    server = QLocalServer()
    server.listen("stentor-single")

    app.setWindowIcon(theme.icon())
    app.setStyleSheet(theme.stylesheet(DATA))
    stentor = App(Store(DATA / "stentor.db"))

    def second_launch():
        server.nextPendingConnection()
        stentor.show_window()

    server.newConnection.connect(second_launch)
    if "--background" not in sys.argv:
        stentor.show_window()
    return app.exec()
