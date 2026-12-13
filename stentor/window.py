"""Main window: the sidebar, dashboard, dictionary, snippets and settings."""
from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPixmap
from PySide6.QtWidgets import (
    QButtonGroup, QCheckBox, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit,
    QPushButton, QSizePolicy, QStackedWidget, QVBoxLayout, QWidget,
)

from . import stats, theme, win
from .dashboard import Dashboard
from .frame import RADIUS, STRIP, Framed
from .glass import Panel, backdrop, icon
from .parts import Choice, button, clear, label, scroller

SIDEBAR = 196
KEEP = (("Until I delete them", 0), ("For 3 days", 3), ("For 7 days", 7), ("For 30 days", 30))


def page():
    widget = QWidget()
    widget.setObjectName("page")
    column = QVBoxLayout(widget)
    column.setContentsMargins(32, 18, 32, 20)
    column.setSpacing(14)
    return widget, column


class Nav(QPushButton):
    """A sidebar row. The page you are on gets a lit disc."""

    def __init__(self, text, on_click):
        super().__init__(text)
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.TabFocus)
        self.setFixedHeight(46)
        self.clicked.connect(lambda: on_click())

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        on, over = self.isChecked(), self.underMouse() or self.hasFocus()
        disc = QRectF(6, 6, 34, 34)
        p.setPen(Qt.NoPen)
        if on:
            p.setBrush(theme.glow(disc.center(), 23, theme.MINT, 0.6))
            p.drawEllipse(disc.center(), 23, 23)
        p.setBrush(QColor(theme.PALE) if on else theme.tint(theme.EMERALD, 0.3 if over else 0.0))
        p.drawEllipse(disc)
        ink = theme.DEEP if on else theme.SNOW if over else theme.MIST
        p.drawPixmap(QPointF(14, 14), icon(self.text().lower(), 18, ink, self.devicePixelRatioF()))
        font = p.font()
        font.setWeight(QFont.DemiBold if on else QFont.Normal)
        p.setFont(font)
        p.setPen(QColor(theme.SNOW if on or over else theme.MIST))
        row = QRectF(self.rect())
        p.drawText(row.adjusted(54, 0, 0, 0), Qt.AlignLeft | Qt.AlignVCenter, self.text())
        if self.hasFocus():
            p.setBrush(Qt.NoBrush)
            p.setPen(theme.pen(theme.SNOW, 2))
            p.drawRoundedRect(row.adjusted(1, 1, -1, -1), 22, 22)


class Pages(QStackedWidget):
    def hasHeightForWidth(self):
        # Otherwise the tallest page's preferred height becomes the window's minimum.
        return False


class Window(Framed):
    settings_changed = Signal(str)
    microphones_wanted = Signal()

    def __init__(self, store):
        super().__init__()
        self.setObjectName("window")
        self.store = store
        self._back = QPixmap()
        self.setWindowTitle("Stentor")
        self.setWindowIcon(theme.icon())
        self.resize(1212, 800)
        self.setMinimumSize(780, 520)
        self.setFocusPolicy(Qt.ClickFocus)

        root = QHBoxLayout(self)
        root.setSpacing(0)
        holder = QWidget()
        holder.setObjectName("page")
        holder.setFixedWidth(SIDEBAR)
        side = QVBoxLayout(holder)
        side.setContentsMargins(16, 22, 8, 16)
        side.setSpacing(4)
        brand = QHBoxLayout()
        brand.setContentsMargins(8, 0, 0, 18)
        brand.setSpacing(10)
        logo = QLabel()
        logo.setPixmap(crisp_mark(self, 28))
        brand.addWidget(logo)
        brand.addWidget(label("Stentor", "wordmark"))
        brand.addStretch()
        side.addLayout(brand)

        self.pages = Pages()
        self.pages.setContentsMargins(0, STRIP - 12, 0, 0)
        self._nav = QButtonGroup(self)
        self.dashboard = Dashboard(store)
        for i, (name, widget) in enumerate((("Dashboard", self.dashboard),
                                            ("Dictionary", self._build_pairs("word")),
                                            ("Snippets", self._build_pairs("snippet")),
                                            ("Settings", self._build_settings()))):
            self.pages.addWidget(widget)
            nav = Nav(name, lambda i=i: self.open_page(i))
            self._nav.addButton(nav, i)
            if name == "Settings":
                side.addStretch()
            side.addWidget(nav)
        root.addWidget(holder)
        root.addWidget(self.pages, 1)
        self.open_page(0)
        self._clock = QTimer(self)
        self._clock.setInterval(30_000)
        self._clock.timeout.connect(self._check_clock)
        self._clock.start()
        self._zone = stats.local_now()

    def _check_clock(self):
        """Redraw when the hour, the day or the laptop's time zone changes."""
        now = stats.local_now()
        if (now.hour, now.date(), now.utcoffset()) != (
                self._zone.hour, self._zone.date(), self._zone.utcoffset()):
            self._zone = now
            self.refresh()

    def showEvent(self, event):
        super().showEvent(event)
        self.setFocus()
        self.refresh()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._back = QPixmap()

    def paintEvent(self, _event):
        if self._back.isNull():
            edge = 2 * self.edge()
            self._back = backdrop(self.width() - edge, self.height() - edge, SIDEBAR, RADIUS)
        self.paint_pane(QPainter(self), self._back)

    def refresh(self):
        self.dashboard.refresh()

    def set_state(self, state, detail=""):
        self.dashboard.set_state(state, detail)

    def closeEvent(self, event):
        event.ignore()
        self.hide()

    def open_page(self, index):
        self._nav.button(index).setChecked(True)
        self.pages.setCurrentIndex(index)
        if index == 0:
            self.refresh()
        if index == 3:
            self.microphones_wanted.emit()

    def _build_pairs(self, kind):
        word = kind == "word"
        widget, column = page()
        column.addWidget(label("Dictionary" if word else "Snippets", "title"))
        column.addWidget(label(
            "Teach Stentor names and terms it gets wrong." if word else
            "Say a short phrase and get a longer piece of text.", "quiet", wrap=True))

        form = QHBoxLayout()
        form.setSpacing(12)
        heard = QLineEdit()
        heard.setPlaceholderText("get hub" if word else "my sign-off")
        if word:
            written = QLineEdit()
            written.setPlaceholderText("GitHub")
        else:
            written = QPlainTextEdit()
            written.setPlaceholderText("Thanks for your time,\nYour name")
            written.setFixedHeight(84)
            written.setTabChangesFocus(True)
        for title, field, stretch in (("When it hears" if word else "When you say", heard, 2),
                                      ("Write" if word else "Type this", written, 2 if word else 3)):
            box = QVBoxLayout()
            box.setSpacing(5)
            caption = label(title)
            caption.setBuddy(field)
            field.setAccessibleName(title)
            box.addWidget(caption)
            box.addWidget(field)
            box.addStretch()
            form.addLayout(box, stretch)
        note = label("", "quiet")
        area, rows = scroller("Saved words" if word else "Saved snippets")

        def value():
            return (written.text() if word else written.toPlainText()).strip()

        def add():
            if not value() or not heard.text().strip():
                note.setText("Fill in both boxes first.")
                (written if heard.text().strip() else heard).setFocus()
                return
            self.store.add_pair(kind, heard.text().strip(), value())
            note.setText("")
            heard.clear()
            written.clear()
            heard.setFocus()
            fill()

        def remove(id_):
            self.store.delete_pair(id_)
            fill()

        def fill():
            clear(rows)
            pairs = self.store.pairs(kind)
            if not pairs:
                rows.addWidget(label(
                    "No words yet. Add one when you spot a name spelled wrong." if word else
                    "No snippets yet. Good first ones: your address, a sign-off, a prompt you reuse.",
                    "quiet", wrap=True))
            for id_, said, text in pairs:
                holder = Panel(12, (16, 8, 10, 8))
                row = QHBoxLayout()
                holder.column.addLayout(row)
                row.setSpacing(16)
                left = label(said, "quiet", wrap=True)
                left.setFixedWidth(200)
                row.addWidget(left, 0, Qt.AlignVCenter)
                row.addWidget(label(text, wrap=True), 1)
                row.addWidget(button("Remove", lambda i=id_: remove(i), "row", f"Remove {said}"),
                              0, Qt.AlignVCenter)
                rows.addWidget(holder)
            rows.addStretch()

        heard.returnPressed.connect(add)
        if word:
            written.returnPressed.connect(add)
        box = Panel(look="sage")
        box.column.setSpacing(12)
        box.column.addLayout(form)
        column.addWidget(box)
        actions = QHBoxLayout()
        actions.addWidget(button("Add word" if word else "Add snippet", add, "primary"))
        actions.addWidget(note)
        actions.addStretch()
        box.column.addLayout(actions)
        column.addWidget(area, 1)
        fill()
        return widget

    def _build_settings(self):
        outer, column = page()
        column.addWidget(label("Settings", "title"))
        area, body = scroller("Settings")
        sheet = Panel(18, (22, 20, 8, 12))
        sheet.column.addWidget(area)
        column.addWidget(sheet, 1)
        body.setSpacing(12)
        form = QFormLayout()
        form.setHorizontalSpacing(28)
        form.setVerticalSpacing(12)
        form.setLabelAlignment(Qt.AlignLeft | Qt.AlignVCenter)

        hotkey = Choice()
        hotkey.addItems(list(win.HOTKEYS))
        hotkey.setCurrentText(self.store.get("hotkey"))
        hotkey.currentTextChanged.connect(lambda v: self._save("hotkey", v))
        self.mics = Choice()
        self.set_microphones([])
        self.mics.activated.connect(lambda _i: self._save("microphone", self.mics.currentData()))
        keep = Choice()
        for text, days in KEEP:
            keep.addItem(text, days)
        keep.setCurrentIndex(max(0, keep.findData(self.store.get("keep_days"))))
        keep.activated.connect(lambda _i: self._save("keep_days", keep.currentData()))
        for name, field in (("Talk key", hotkey), ("Microphone", self.mics),
                            ("Keep transcripts", keep)):
            field.setCursor(Qt.PointingHandCursor)
            field.setAccessibleName(name)
            field.setFixedWidth(380)
            caption = label(name)
            caption.setBuddy(field)
            caption.setFixedHeight(40)
            form.addRow(caption, field)
        body.addLayout(form)
        body.addWidget(label("Expired transcripts are deleted for good, within an hour or the next "
                             "time Stentor starts.", "quiet", wrap=True))
        body.addSpacing(10)

        for key, text in (
            ("remove_fillers", "Remove “um”, “uh” and stuttered words"),
            ("make_lists", "Turn steps and bullet points into a list, like “first... second...” or “bullet point”"),
            ("fix_grammar", "Fix small grammar slips, like “a account” or “they was”"),
            ("trailing_space", "Add a space after each dictation"),
            ("chat_style", "Drop the final full stop in Discord, WhatsApp, Telegram and Slack"),
            ("keep_history", "Save new transcripts on this PC"),
        ):
            body.addWidget(self._check(text, self.store.get(key), lambda on, k=key: self._save(k, on)))
        body.addWidget(self._check("Start with Windows", win.autostart_enabled(), win.set_autostart))
        body.addSpacing(10)

        resting = "Delete all transcripts"
        wipe = button(resting, lambda: confirm())
        wipe.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
        relax = QTimer(wipe)
        relax.setSingleShot(True)
        relax.timeout.connect(lambda: wipe.setText(resting))

        def confirm():
            if wipe.text() == resting:
                wipe.setText("Click again to delete them for good")
                relax.start(4000)
            elif wipe.text().startswith("Click again"):
                self.store.delete_history()
                wipe.setText("Transcripts deleted")
                relax.start(2000)

        body.addWidget(wipe)
        body.addWidget(label("Speech is recognised on this PC. Audio is never saved or uploaded.",
                             "quiet", wrap=True))
        body.addStretch()
        return outer

    def _check(self, text, on, changed):
        box = QCheckBox(text)
        box.setChecked(on)
        box.setCursor(Qt.PointingHandCursor)
        box.toggled.connect(changed)
        return box

    def _save(self, key, value):
        self.store.set(key, value)
        self.settings_changed.emit(key)

    def set_microphones(self, names):
        chosen = self.store.get("microphone")
        self.mics.blockSignals(True)
        self.mics.clear()
        self.mics.addItem("Windows default", "")
        for name in names:
            self.mics.addItem(name, name)
        if chosen and chosen not in names:
            self.mics.addItem(f"{chosen} (not connected)", chosen)
        self.mics.setCurrentIndex(max(0, self.mics.findData(chosen)))
        self.mics.blockSignals(False)


def crisp_mark(widget, size):
    ratio = widget.devicePixelRatioF()
    pix = theme.mark(round(size * ratio))
    pix.setDevicePixelRatio(ratio)
    return pix
