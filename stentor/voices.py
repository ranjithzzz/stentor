"""Fifty voices: the light that answers when you talk.

Stentor was said to be as loud as fifty men, so there are fifty lights. Each follows one pitch
band of the live microphone, low notes in the middle and high ones at the edges. While text is
being written they leave the line and gather into a turning ring.
"""
import math

import numpy as np
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QLinearGradient, QPainterPath, QPen

from . import theme
from .segmenter import RATE

COUNT = 50
HALF = COUNT // 2
WINDOW = 1024
QUIET_DB = -58.0
RANGE_DB = 30.0

_EDGES = np.geomspace(90, 5200, HALF + 1) * WINDOW / RATE
_HANN = np.hanning(WINDOW)


def spectrum(wave):
    """Loudness of each band in dB."""
    power = np.abs(np.fft.rfft(wave * _HANN)) ** 2 / (WINDOW * WINDOW / 16)
    out = np.empty(HALF)
    for i in range(HALF):
        a = int(_EDGES[i])
        b = max(a + 1, int(math.ceil(_EDGES[i + 1])))
        out[i] = power[a:b].max()
    return 10 * np.log10(out + 1e-12)


class Voices:
    def __init__(self):
        self.reset()

    def reset(self):
        self.rise = np.zeros(HALF)
        self.sparks = np.zeros(HALF)
        self._fall = np.zeros(HALF)
        self._peak = QUIET_DB + RANGE_DB
        self.ring = 0.0
        self.turn = 0.0

    @property
    def energy(self):
        return float(self.rise.mean())

    def step(self, dt, wave=None, gather=False, calm=False):
        """Advance one frame. wave is the newest audio, or None when the mic is off."""
        goal = np.zeros(HALF)
        if wave is not None:
            db = spectrum(wave)
            # Follow the speaker's own loudness, so quiet laptop mics still fill the bar.
            self._peak = max(QUIET_DB + RANGE_DB, float(db.max()), self._peak - 9 * dt)
            goal = np.clip((db - self._peak + RANGE_DB) / RANGE_DB, 0, 1) ** 1.35
            # High voices have no very low notes, so fill the middle from the bands outside it.
            goal = np.maximum(goal, 0.6 * np.maximum.accumulate(goal[::-1])[::-1])
            edge = np.pad(goal, 1, mode="edge")
            goal = 0.25 * edge[:-2] + 0.5 * goal + 0.25 * edge[2:]
        speed = np.where(goal > self.rise, 30.0, 9.0)
        self.rise += (goal - self.rise) * np.minimum(1.0, dt * speed)

        # Sparks are thrown up by a blade, then fall back under gravity.
        self._fall += 2.6 * dt
        self.sparks = np.maximum(0.0, self.sparks - self._fall * dt)
        hit = self.rise >= self.sparks
        self.sparks[hit] = self.rise[hit]
        self._fall[hit] = 0.0

        self.ring += (float(gather) - self.ring) * (1.0 if calm else min(1.0, dt * 16))
        if not calm:
            self.turn += dt * 7.5
        return self.energy > 0.002 or self.ring > 0.01

    def paint(self, p, rect, radius, lit=1.0, rest=0.0):
        """Draw into rect. radius sizes the gathered ring, lit dims, rest is the silent height."""
        center, pitch = rect.center(), rect.width() / COUNT
        reach = rect.height() / 2
        if self.ring < 0.5 and lit > 0.5:
            self._paint_veil(p, rect, pitch, reach)
        blade = min(pitch * 0.56, 4.0)
        for i in range(COUNT):
            side = -1 if i < HALF else 1
            band = HALF - 1 - i if i < HALF else i - HALF
            from_middle = band / (HALF - 1)
            taper = 1 - 0.55 * from_middle**2
            x = center.x() + side * (band + 0.5) * pitch
            still = rest * (0.5 + 0.5 * math.cos(math.pi * from_middle)) ** 2
            height = max(float(self.rise[band]) * taper, still) * reach * (1 - self.ring)
            angle = math.tau * i / COUNT
            px = x + (center.x() + radius * math.cos(angle) - x) * self.ring
            py = center.y() + radius * math.sin(angle) * self.ring
            color = self._color(i, band, from_middle, lit)
            width = blade + (max(1.6, radius * 0.2) - blade) * self.ring
            p.setPen(QPen(color, width, Qt.SolidLine, Qt.RoundCap))
            if height < 0.4:
                p.drawPoint(QPointF(px, py))
            else:
                p.drawLine(QPointF(px, py - height), QPointF(px, py + height))
            spark = float(self.sparks[band]) * reach * taper
            if blade >= 4 and self.ring < 0.3 and spark > height + 1.5:
                p.setPen(QPen(theme.tint(theme.MINT, 0.75 * lit), max(1.0, blade * 0.6),
                              Qt.SolidLine, Qt.RoundCap))
                p.drawPoint(QPointF(x, center.y() - spark))
                p.drawPoint(QPointF(x, center.y() + spark))

    def _color(self, i, band, from_middle, lit):
        strength = float(self.rise[band])
        line = _mix(theme.EMERALD, theme.MINT, 0.35 + 0.65 * (1 - from_middle))
        alpha = (0.45 + 0.55 * min(1.0, strength * 2.2)) * lit
        # On the ring, brightness trails behind a turning head.
        tail = ((i / COUNT - self.turn / math.tau) % 1.0) ** 1.8
        alpha += (0.12 + 0.88 * tail - alpha) * self.ring
        return theme.tint(_mix(line, theme.MINT, tail * self.ring), alpha)

    def _paint_veil(self, p, rect, pitch, reach):
        """The shared glow behind the blades."""
        if self.energy < 0.01:
            return
        c = rect.center()
        tops = [(c.x() + s * (b + 0.5) * pitch,
                 float(self.sparks[b]) * reach * (1 - 0.55 * (b / (HALF - 1)) ** 2))
                for s, order in ((-1, range(HALF - 1, -1, -1)), (1, range(HALF))) for b in order]
        path = QPainterPath(QPointF(rect.left(), c.y()))
        for x, h in tops:
            path.lineTo(x, c.y() - h)
        path.lineTo(rect.right(), c.y())
        for x, h in reversed(tops):
            path.lineTo(x, c.y() + h)
        path.closeSubpath()
        fill = QLinearGradient(0, c.y() - reach, 0, c.y() + reach)
        fill.setColorAt(0, theme.tint(theme.MINT, 0))
        fill.setColorAt(0.5, theme.tint(theme.MINT, 0.34 * (1 - self.ring)))
        fill.setColorAt(1, theme.tint(theme.MINT, 0))
        p.setPen(Qt.NoPen)
        p.setBrush(fill)
        p.drawPath(path)


def _mix(a, b, t):
    a, b = QColor(a), QColor(b)
    t = max(0.0, min(1.0, t))
    return QColor(*(round(x + (y - x) * t) for x, y in zip(a.getRgb()[:3], b.getRgb()[:3])))
