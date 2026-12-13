"""Numbers for the dashboard, worked out from saved transcripts."""
import ctypes
import re
from datetime import datetime, timedelta

TYPING = 40  # words a minute, a common average for typing
LONG = 40
KINDS = ("Long dictations", "Short notes", "Questions", "Lists")


def local_now():
    """The laptop's time now. Windows programs keep their first time zone unless told to look again."""
    ctypes.cdll.ucrtbase._tzset()
    return datetime.now().astimezone()


def clock(hour, minute=None):
    """3 PM, or 3:07 PM."""
    minutes = "" if minute is None else f":{minute:02d}"
    return f"{hour % 12 or 12}{minutes} {'AM' if hour < 12 else 'PM'}"


def scale(most):
    """A round step for the side of the graph, giving two to four lines."""
    step = 1
    while True:
        for size in (1, 2, 5):
            if most <= step * size * 4:
                return step * size
        step *= 10


def kind(text, words):
    if re.search(r"^(?:1\. .*\n2\. |\u2022 )", text, re.M):
        return "Lists"
    if words >= LONG:
        return "Long dictations"
    return "Questions" if text.rstrip().endswith("?") else "Short notes"


def minutes_saved(words, seconds):
    return max(0.0, words / TYPING - seconds / 60)


def share_saved(words, seconds):
    """How much of the typing time was skipped, 0 to 1."""
    return minutes_saved(words, seconds) / (words / TYPING) if words else 0.0


def duration(minutes):
    whole = round(minutes)
    if whole < 1:
        return "under a minute"
    if whole < 60:
        return f"{whole} min"
    return f"{whole // 60} h {whole % 60} min" if whole % 60 else f"{whole // 60} h"


def streak(days, today):
    """Days in a row with words. A day still in progress does not break it."""
    day = today if today in days else today - timedelta(days=1)
    count = 0
    while day in days:
        count += 1
        day -= timedelta(days=1)
    return count


class Summary:
    """rows: (at, text, words, seconds) of every saved transcript."""

    def __init__(self, rows, today):
        self.days, self.hours = {}, [0] * 24
        self.kinds = dict.fromkeys(KINDS, 0)
        self.count = self.today_count = 0
        self.today_seconds = 0.0
        for at, text, words, seconds in rows:
            when = datetime.fromtimestamp(at)
            self.count += 1
            self.days[when.date()] = self.days.get(when.date(), 0) + words
            self.kinds[kind(text, words)] += 1
            if when.date() == today:
                self.hours[when.hour] += words
                self.today_count += 1
                self.today_seconds += seconds
        self.today_words = self.days.get(today, 0)
        self.streak = streak(self.days, today)
        self.week = [(day, self.days.get(day, 0))
                     for day in (today - timedelta(days=n) for n in range(6, -1, -1))]
