"""The dashboard: what you said on the left, what it adds up to on the right."""
from datetime import date, datetime, timedelta

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QGuiApplication, QIcon, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import (
    QHBoxLayout, QLineEdit, QPlainTextEdit, QPushButton, QVBoxLayout, QWidget,
)

from . import stats, theme
from .glass import Panel, icon
from .parts import Choice, button, clear, label, scroller

SHADES = dict(zip(stats.KINDS, (theme.MINT, "#D9FFEC", "#1C9A60", "#9AD6BA")))
BAR = "#1C8C50"
PREVIEW = 170
NAMES = {"windowsterminal": "Terminal", "whatsapp.root": "WhatsApp", "whatsapp": "WhatsApp",
         "chrome": "Chrome", "msedge": "Edge", "code": "VS Code", "winword": "Word",
         "pythonw": "Stentor"}


def app_name(exe):
    return NAMES.get(exe.lower(), exe[:1].upper() + exe[1:])


def day_name(day):
    if day == date.today():
        return "Today"
    if day == date.today() - timedelta(days=1):
        return "Yesterday"
    return f"{day:%A}, {day.day} {day:%B}"


def plural(count, word):
    return f"{count:,} {word}{'' if count == 1 else 's'}"


def painter(widget, size=12, bold=False):
    p = QPainter(widget)
    p.setRenderHint(QPainter.Antialiasing)
    font = p.font()
    font.setPixelSize(size)
    font.setBold(bold)
    p.setFont(font)
    return p


class Headline(QWidget):
    """The big number, fading into green."""

    def __init__(self):
        super().__init__()
        self.setFixedHeight(48)
        self._text = ""

    def set_text(self, text):
        self._text = text
        self.setAccessibleName(text)
        self.update()

    def paintEvent(self, _event):
        p = painter(self, 38)
        font = p.font()
        font.setFamily(theme.DISPLAY)
        font.setWeight(font.Weight.DemiBold)
        p.setFont(font)
        ink = QLinearGradient(0, 0, p.fontMetrics().horizontalAdvance(self._text) + 1, 0)
        ink.setColorAt(0.35, QColor(theme.TEXT))
        ink.setColorAt(1, QColor(theme.LEAF))
        p.setPen(QPen(ink, 1))
        p.drawText(self.rect(), Qt.AlignLeft | Qt.AlignVCenter, self._text)


class Pie(QWidget):
    """What kind of things you dictate."""

    def __init__(self):
        super().__init__()
        self.setMinimumHeight(142)
        self._kinds, self._count = {}, 0

    def set_kinds(self, kinds, count):
        self._kinds, self._count = kinds, count
        self.setAccessibleName("What you dictate: " + ", ".join(f"{k} {v}" for k, v in kinds.items()))
        self.update()

    def paintEvent(self, _event):
        p = painter(self, 13)
        size = min(112, self.height() - 22)
        ring = QRectF(9, (self.height() - size) / 2, size, size)
        p.setPen(QPen(theme.tint(theme.EMERALD, 0.25), 17, Qt.SolidLine, Qt.FlatCap))
        p.drawEllipse(ring)
        turn, gap = 90.0, 3.0 if sum(v > 0 for v in self._kinds.values()) > 1 else 0.0
        for name, value in self._kinds.items():
            if value:
                sweep = 360 * value / self._count
                p.setPen(QPen(QColor(SHADES[name]), 17, Qt.SolidLine, Qt.FlatCap))
                p.drawArc(ring, round((turn - gap / 2) * 16), -round(max(1.0, sweep - gap) * 16))
                turn -= sweep
        left = ring.right() + 24
        top = self.height() / 2 - 56
        for i, (name, value) in enumerate(self._kinds.items()):
            row = QRectF(left, top + i * 28, self.width() - left, 28)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(SHADES[name]))
            p.drawEllipse(QPointF(left + 4, row.center().y()), 4, 4)
            p.setPen(QColor(theme.SNOW))
            p.drawText(row.adjusted(14, 0, 0, 0), Qt.AlignLeft | Qt.AlignVCenter, name)
            p.drawText(row, Qt.AlignRight | Qt.AlignVCenter, f"{value:,}")
        font = p.font()
        font.setFamily(theme.DISPLAY)
        font.setPixelSize(27)
        p.setFont(font)
        p.drawText(ring.adjusted(0, -10, 0, -10), Qt.AlignCenter, f"{self._count:,}")
        font.setFamily(theme.BODY)
        font.setPixelSize(12)
        p.setFont(font)
        p.setPen(QColor(theme.MIST))
        p.drawText(ring.adjusted(0, 18, 0, 18), Qt.AlignCenter, "dictations")


class Bars(QWidget):
    """Words over time, as upright bars on a counted scale."""

    LEFT, FOOT, HEAD = 40, 22, 22

    def __init__(self):
        super().__init__()
        self.setFixedHeight(140)
        self.setMouseTracking(True)
        self._bars, self._over = [], None

    def set_bars(self, bars):
        """bars: (what to say on hover, words, label under the bar or "")."""
        self._bars, self._over = bars, None
        self.setAccessibleName("Words: " + ", ".join(tip for tip, words, _l in bars if words))
        self.update()

    def mouseMoveEvent(self, event):
        i = int((event.position().x() - self.LEFT) / self._step())
        self._over = i if event.position().x() >= self.LEFT and i < len(self._bars) else None
        self.setToolTip("" if self._over is None else self._bars[i][0])
        self.update()

    def leaveEvent(self, _event):
        self._over = None
        self.update()

    def _step(self):
        return (self.width() - self.LEFT) / max(1, len(self._bars))

    def paintEvent(self, _event):
        p = painter(self)
        most = max([b[1] for b in self._bars] + [0])
        mark = stats.scale(most)
        top = max(mark, -(-most // mark) * mark)
        floor, room = self.height() - self.FOOT, self.height() - self.FOOT - self.HEAD
        for value in range(0, top + 1, mark):
            y = round(floor - room * value / top) + 0.5
            p.setPen(QPen(QColor(theme.EDGE if value == 0 else theme.LINE), 1))
            p.drawLine(QPointF(self.LEFT, y), QPointF(self.width(), y))
            p.setPen(QColor(theme.SOFT))
            p.drawText(QRectF(0, y - 9, self.LEFT - 8, 18), Qt.AlignRight | Qt.AlignVCenter, f"{value:,}")
        step = self._step()
        wide = min(26.0, step * 0.66)
        named = False
        for i, (_tip, words, under) in enumerate(self._bars):
            middle = self.LEFT + step * (i + 0.5)
            best = words == most and words > 0 and not named
            if words:
                tall = max(3.0, room * words / top)
                bar = QRectF(middle - wide / 2, floor - tall, wide, tall)
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(theme.DEEP if best or i == self._over else BAR))
                p.setClipRect(bar)
                p.drawRoundedRect(bar.adjusted(0, 0, 0, 4), 3, 3)
                p.setClipping(False)
            if best:
                named = True
                p.setPen(QColor(theme.TEXT))
                x = max(self.LEFT, min(self.width() - 60.0, middle - 30))
                p.drawText(QRectF(x, floor - room * words / top - 18, 60, 16), Qt.AlignCenter, f"{words:,}")
            p.setPen(QColor(theme.SOFT))
            x = max(self.LEFT - 8.0, min(self.width() - 44.0, middle - 22))
            p.drawText(QRectF(x, floor + 5, 44, 16), Qt.AlignCenter, under)


class Saved(QWidget):
    """How much of the typing time one dictation skipped."""

    def __init__(self, share):
        super().__init__()
        self._share = share
        self.setFixedHeight(24)
        self.setAccessibleName(f"{share:.0%} less time than typing")

    def paintEvent(self, _event):
        p = painter(self, 13, True)
        track = QRectF(0, 7, self.width() - 48, 10)
        p.setPen(Qt.NoPen)
        p.setBrush(theme.tint("#FFFFFF", 0.18))
        p.drawRoundedRect(track, 5, 5)
        p.setBrush(QColor(theme.PALE))
        p.drawRoundedRect(QRectF(0, 7, max(10.0, track.width() * self._share), 10), 5, 5)
        p.setPen(QColor(theme.SNOW))
        p.drawText(self.rect(), Qt.AlignRight | Qt.AlignVCenter, f"{self._share:.0%}")


def round_button(on_click, accessible):
    out = QPushButton()
    out.setObjectName("round")
    out.setIconSize(QSize(18, 18))
    out.setCursor(Qt.PointingHandCursor)
    out.setFocusPolicy(Qt.TabFocus)
    out.setAccessibleName(accessible)
    out.setToolTip(accessible)
    out.clicked.connect(lambda: on_click())
    return out


class Entry(Panel):
    """One dictation. Click it to open it."""

    def __init__(self, row, on_toggle, on_delete):
        super().__init__(14)
        self.id, at, self.text, app, self.words, self.seconds, self.fillers = row
        spoken = datetime.fromtimestamp(at)
        when = stats.clock(spoken.hour, spoken.minute)
        self._on_toggle, self._more = on_toggle, None
        self.setCursor(Qt.PointingHandCursor)
        head = QHBoxLayout()
        head.setSpacing(8)
        self.title = button(f"{app_name(app)} at {when}" if app else when,
                            lambda: on_toggle(self), "entry")
        self.title.setCheckable(True)
        self.copy = round_button(self._copy, "Copy")
        self.bin = round_button(lambda: on_delete(self), "Delete")
        head.addWidget(self.title)
        head.addWidget(label(plural(self.words, "word"), "quiet"))
        head.addStretch()
        head.addWidget(self.copy)
        head.addWidget(self.bin)
        self.column.addLayout(head)
        self.body = label("", wrap=True)
        self.column.addWidget(self.body)
        self.set_open(False)

    def mousePressEvent(self, _event):
        self._on_toggle(self)

    def set_open(self, on):
        self.set_look("lit" if on else "card")
        self._draw_icons()
        self.title.setChecked(on)
        text = self.text
        if not on and len(text) > PREVIEW:
            text = text[:PREVIEW].rsplit(" ", 1)[0] + "…"
        self.body.setText(text)
        self.body.setTextInteractionFlags(Qt.TextSelectableByMouse if on else Qt.NoTextInteraction)
        self.body.setCursor(Qt.IBeamCursor if on else Qt.PointingHandCursor)
        # Room at the foot of an open card for its light.
        self.column.setContentsMargins(16, 12, 14, 26 if on else 14)
        if on and self._more is None:
            self._more = self._details()
            self.column.addWidget(self._more)
        if self._more:
            self._more.setVisible(on)

    def _draw_icons(self, copied=False):
        ink = theme.SNOW if self.look == "lit" else theme.TEXT
        self.copy.setIcon(QIcon(icon("check" if copied else "copy", 18, ink, 2)))
        self.bin.setIcon(QIcon(icon("delete", 18, ink, 2)))

    def _details(self):
        out = QWidget()
        column = QVBoxLayout(out)
        column.setContentsMargins(0, 6, 0, 0)
        column.setSpacing(10)
        row = QHBoxLayout()
        row.setSpacing(8)
        tags = ["Turned into a list"] if stats.kind(self.text, self.words) == "Lists" else []
        if self.fillers:
            tags.append(f"{plural(self.fillers, 'filler')} removed")
        if self.seconds >= 3:
            tags.append(f"{self.words / self.seconds * 60:.0f} words a minute")
        for text in tags:
            row.addWidget(label(text, "tag"))
        row.addStretch()
        if tags:
            column.addLayout(row)
        share = stats.share_saved(self.words, self.seconds)
        # Two or three words are too short a sample for a fair percentage.
        if share > 0 and self.seconds >= 3:
            row = QHBoxLayout()
            row.setSpacing(12)
            row.addWidget(label("Time saved"))
            row.addWidget(Saved(share), 1)
            column.addLayout(row)
        return out

    def _copy(self):
        QGuiApplication.clipboard().setText(self.text)
        self._draw_icons(copied=True)
        QTimer.singleShot(1200, self.copy, self._draw_icons)


class Dashboard(QWidget):
    def __init__(self, store):
        super().__init__()
        self.store = store
        self.setObjectName("page")
        self._open, self._entry = None, None
        self._newest, self._by_week = True, False
        self._summary = stats.Summary([], date.today())
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 22)
        root.setSpacing(6)

        top = QHBoxLayout()
        top.setSpacing(10)
        self.headline = Headline()
        self.status = label("", "pill")
        self.status.setToolTip("Tap the key twice to keep recording with your hands free. Esc cancels.")
        self.streak = label("", "pill")
        top.addWidget(self.headline, 1)
        top.addWidget(self.status)
        top.addWidget(self.streak)
        root.addLayout(top)

        halves = QHBoxLayout()
        halves.setSpacing(18)
        root.addLayout(halves, 1)
        halves.addLayout(self._left(), 1)
        halves.addWidget(self._right())

    def _left(self):
        column = QVBoxLayout()
        column.setSpacing(4)
        self.detail = label("", "quiet", wrap=True)
        self.problem = label("", "problem", wrap=True)
        self.problem.hide()
        for item in (self.detail, self.problem):
            column.addWidget(item)
        column.addSpacing(10)
        tools = QHBoxLayout()
        tools.setSpacing(10)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search what you said")
        self.search.setClearButtonEnabled(True)
        self.search.setAccessibleName("Search what you said")
        self.search.textChanged.connect(self.refresh)
        self.kinds = Choice()
        self.kinds.addItem("All types", "")
        for name in stats.KINDS:
            self.kinds.addItem(name, name)
        self.kinds.setCursor(Qt.PointingHandCursor)
        self.kinds.setAccessibleName("Type of dictation")
        self.kinds.setMinimumWidth(168)
        self.kinds.activated.connect(lambda _i: self.refresh())
        self.order = button("Newest first", self._flip_order)
        tools.addWidget(self.search, 1)
        tools.addWidget(self.kinds)
        tools.addWidget(self.order)
        column.addLayout(tools)
        column.addSpacing(6)
        tray = Panel(18, (12, 12, 6, 12), "tray")
        self.area, self.rows = scroller("Transcripts")
        self.rows.setSpacing(10)
        tray.column.addWidget(self.area)
        column.addWidget(tray, 1)
        return column

    def _right(self):
        self.side = QWidget()
        self.side.setFixedWidth(312)
        column = QVBoxLayout(self.side)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(14)

        self.pad = Panel(look="sage")
        copy = button("Copy", lambda: self._copy_note(copy), "small", "Copy the scratchpad")
        self.note = QPlainTextEdit(self.store.get("scratchpad"))
        self.note.setObjectName("note")
        self.note.setPlaceholderText("Click here and talk. It stays until you clear it.")
        self.note.setAccessibleName("Scratchpad")
        self.note.setTabChangesFocus(True)
        self.note.document().setDocumentMargin(0)
        self._save_note = QTimer(self)
        self._save_note.setSingleShot(True)
        self._save_note.setInterval(400)
        self._save_note.timeout.connect(
            lambda: self.store.set("scratchpad", self.note.toPlainText()))
        self.note.textChanged.connect(self._save_note.start)
        self.note.textChanged.connect(lambda: copy.setEnabled(bool(self.note.toPlainText())))
        copy.setEnabled(bool(self.note.toPlainText()))
        self.pad.column.addLayout(self._heading("Scratchpad", copy))
        self.pad.column.addWidget(self.note)
        column.addWidget(self.pad, 1)

        mix = Panel(look="deep")
        self.pie = Pie()
        mix.column.addWidget(label("What you dictate", "day"))
        mix.column.addWidget(self.pie, 1)
        column.addWidget(mix, 1)

        busy = Panel()
        self.span = button("Show the week", self._flip_span, "small")
        self.when = label("", "quiet")
        self.activity = Bars()
        busy.column.addLayout(self._heading("Activity", self.span))
        busy.column.addWidget(self.when)
        busy.column.addWidget(self.activity)
        column.addWidget(busy)
        return self.side

    def _heading(self, text, action):
        row = QHBoxLayout()
        row.addWidget(label(text, "day"))
        row.addStretch()
        row.addWidget(action)
        return row

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.side.setVisible(self.width() >= 800)
        self.pad.setVisible(self.height() >= 600)
        self.streak.setVisible(self._summary.streak > 0 and self.width() >= 800)

    def set_state(self, state, detail=""):
        hotkey = self.store.get("hotkey")
        self.status.setText({
            "loading": "Loading the speech model",
            "ready": f"Hold {hotkey} to talk",
            "listening": "Listening",
            "handsfree": f"Press {hotkey} to finish",
            "working": "Writing it down",
            "error": "Can't listen yet",
        }[state])
        self.status.setProperty("live", state in ("listening", "handsfree"))
        self.status.style().unpolish(self.status)
        self.status.style().polish(self.status)
        self.problem.setText(detail)
        self.problem.setVisible(state == "error" and bool(detail))

    def refresh(self):
        if not self.isVisible():
            return
        today = stats.local_now().date()
        self._summary = s = stats.Summary(self.store.rows(), today)
        self.streak.setText(f"{plural(s.streak, 'day')} in a row")
        self.streak.setVisible(s.streak > 0 and self.width() >= 800)
        self.headline.set_text(f"{plural(s.today_words, 'word')} today")
        if s.today_count:
            text = (f"{plural(s.today_count, 'dictation')}, "
                    f"{stats.duration(s.today_seconds / 60)} of talking.")
            saved = stats.minutes_saved(s.today_words, s.today_seconds)
            if saved >= 1:
                text += f" Typing it would have taken {stats.duration(saved)} longer."
            self.detail.setText(text)
        else:
            self.detail.setText(f"Hold {self.store.get('hotkey')} in any text box and say something.")
        self.pie.set_kinds(s.kinds, s.count)
        self._show_activity()
        self._fill()

    def _fill(self):
        query, kind = self.search.text().strip(), self.kinds.currentData()
        rows = [r for r in self.store.history(query) if not kind or stats.kind(r[2], r[4]) == kind]
        if not self._newest:
            rows.sort(key=lambda r: -r[4])
        place = self.area.verticalScrollBar().value()
        clear(self.rows)
        self._entry = None
        if not rows:
            if query or kind:
                text = "Nothing matches. Try another word, or set the type back to All types."
            elif not self.store.get("keep_history"):
                text = "History is off. Turn it on in Settings to keep transcripts here."
            else:
                text = "Your dictations will show up here."
            self.rows.addWidget(label(text, "quiet", wrap=True))
        day = None
        for row in rows:
            when = datetime.fromtimestamp(row[1]).date()
            if self._newest and when != day:
                day = when
                self.rows.addWidget(label(day_name(day), "day"))
            entry = Entry(row, self._toggle, self._delete)
            self.rows.addWidget(entry)
            # Until you pick one, the first card is the open one.
            if row[0] == self._open or (self._open is None and self._entry is None):
                entry.set_open(True)
                self._entry = entry
        self.rows.addStretch()
        QTimer.singleShot(0, self.area, lambda: self.area.verticalScrollBar().setValue(place))

    def _toggle(self, entry):
        previous, self._entry = self._entry, None
        self._open = -1
        if previous:
            previous.set_open(False)
        if entry is not previous:
            entry.set_open(True)
            self._entry, self._open = entry, entry.id

    def _delete(self, entry):
        self.store.delete_history(entry.id)
        self.refresh()

    def _flip_order(self):
        self._newest = not self._newest
        self.order.setText("Newest first" if self._newest else "Longest first")
        self._fill()

    def _flip_span(self):
        self._by_week = not self._by_week
        self._show_activity()

    def _show_activity(self):
        s = self._summary
        self.span.setText("Show today" if self._by_week else "Show the week")
        self.when.setText("Words you spoke each day" if self._by_week else "Words you spoke each hour today")
        if self._by_week:
            bars = [(f"{day_name(day)}: {plural(words, 'word')}", words, f"{day:%a}") for day, words in s.week]
        else:
            used = [h for h, words in enumerate(s.hours) if words]
            first, last = min(used + [8]), max(used + [20])
            every = 4 if last - first < 16 else 6
            bars = [(f"{stats.clock(h)} to {stats.clock((h + 1) % 24)}: {plural(s.hours[h], 'word')}",
                     s.hours[h], stats.clock(h) if (h - first) % every == 0 else "")
                    for h in range(first, last + 1)]
        self.activity.set_bars(bars)

    def _copy_note(self, source):
        QGuiApplication.clipboard().setText(self.note.toPlainText())
        source.setText("Copied")
        QTimer.singleShot(1200, source, lambda: source.setText("Copy"))
