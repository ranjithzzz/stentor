"""Transcribes while you talk, committing text only at sentence ends.

Cutting at any pause makes the recogniser guess without context. Instead the open audio is
decoded again as it grows, and a sentence is locked in once speech has continued past it.
The last locked sentence stays in the audio as context, which keeps punctuation steady.
"""
import numpy as np

RATE = 16000
FRAME = 800
SPEECH_FLOOR = 0.003
PAUSE = int(0.35 * RATE)
REFRESH = 8 * RATE
MIN_COMMIT = 3 * RATE
MIN_AFTER = int(2.5 * RATE)
MAX_OPEN = 16 * RATE
MAX_CONTEXT = 6 * RATE
LEAD_IN = RATE // 2
MAX_RETRY = 12 * RATE
JOINERS = set("and but so or because that which when if then to the a of in on it we you they".split())


class LiveTranscript:
    """decode(audio) must return (tokens, start times in seconds)."""

    def __init__(self, decode):
        self._decode = decode
        self._audio = np.zeros(0, np.float32)
        self._levels = []
        self._texts = []
        self._latest = None
        self._decoded_to = 0
        self._locked = 0
        self.samples = 0

    def feed(self, chunk):
        self.samples += len(chunk)
        self._audio = np.concatenate([self._audio, chunk])
        while (len(self._levels) + 1) * FRAME <= len(self._audio):
            i = len(self._levels) * FRAME
            self._levels.append(_rms(self._audio[i : i + FRAME]))

    def _speech_end(self):
        """Sample index where speech last stopped, or 0 if there has been none."""
        if not self._levels:
            return 0
        limit = max(SPEECH_FLOOR, 0.1 * float(np.percentile(self._levels, 95)))
        loud = np.flatnonzero(np.array(self._levels) > limit)
        return (int(loud[-1]) + 1) * FRAME if len(loud) >= 2 else 0

    def work(self):
        """Decode if a pause or enough new audio makes it worthwhile."""
        end, size = self._speech_end(), len(self._audio)
        if end <= self._decoded_to:
            if not end and size > MAX_OPEN:
                self._drop(size - RATE)
            return
        paused = size - end >= PAUSE and end >= RATE
        if paused or size - self._decoded_to >= REFRESH:
            self._refresh()

    def _decode_best(self):
        tokens, times = self._decode(self._audio)
        if len(self._audio) > MAX_RETRY or not _unpunctuated(tokens):
            return tokens, times
        # The model sometimes drops all punctuation. Lead-in silence usually brings it back.
        retry, shifted = self._decode(np.concatenate([np.zeros(LEAD_IN, np.float32), self._audio]))
        if _unpunctuated(retry):
            return tokens, times
        return retry, [max(0.0, t - LEAD_IN / RATE) for t in shifted]

    def _open_tokens(self):
        tokens, times = self._decode_best()
        first = next((i for i, t in enumerate(times) if t * RATE >= self._locked), len(tokens))
        # Leftovers of the locked sentence: its full stop, or the end of its last word.
        while self._locked and first < len(tokens) and not tokens[first].startswith(" "):
            first += 1
        return tokens[first:], times[first:]

    def _refresh(self):
        tokens, times = self._open_tokens()
        self._latest, self._decoded_to = "".join(tokens), len(self._audio)
        cut = self._sentence_cut(tokens, times)
        if cut is None and len(self._audio) - self._locked >= MAX_OPEN:
            cut = self._forced_cut(tokens, times)
        if cut:
            n, sample = cut
            self._texts.append("".join(tokens[:n]))
            self._latest = "".join(tokens[n:])
            keep_from = self._locked if sample - self._locked <= MAX_CONTEXT else sample
            self._locked = sample
            self._drop(keep_from)

    def _sentence_cut(self, tokens, times):
        for n in range(len(tokens) - 1, 0, -1):
            ends = tokens[n - 1].strip()[-1:] in (".", "?", "!") and tokens[n].startswith(" ")
            if not ends:
                continue
            sample = self._quietest(times[n - 1], times[n])
            if sample - self._locked >= MIN_COMMIT and self._decoded_to - sample >= MIN_AFTER:
                return n, sample
        return None

    def _forced_cut(self, tokens, times):
        """Long speech always has a gap somewhere, so split at the widest late one."""
        late = [n for n in range(1, len(times)) if tokens[n].startswith(" ")
                and 8 <= times[n] - self._locked / RATE and times[n] <= times[-1] - 2]
        if not late:
            return None
        n = max(late, key=lambda i: times[i] - times[i - 1])
        return n, self._quietest(times[n - 1], times[n])

    def _quietest(self, start, stop):
        a = int(start * RATE) // FRAME
        b = max(a + 1, int(stop * RATE) // FRAME)
        window = self._levels[a:b] or [0.0]
        return (a + int(np.argmin(window))) * FRAME + FRAME // 2

    def _drop(self, sample):
        frames = sample // FRAME
        self._audio = self._audio[frames * FRAME :]
        self._levels = self._levels[frames:]
        self._decoded_to = max(0, self._decoded_to - frames * FRAME)
        self._locked = max(0, self._locked - frames * FRAME)

    def finish(self):
        end = self._speech_end()
        if end > self._decoded_to:
            self._latest = "".join(self._open_tokens()[0])
        if self._latest:
            self._texts.append(self._latest)
        return join(self._texts)


def join(texts):
    """Join pieces. Where one stops mid-sentence, undo a word heard twice and a false capital."""
    out = []
    for text in texts:
        words = text.split()
        if words and out and out[-1][-1] not in ".?!":
            if words[0].lower().strip(",.?!") == out[-1].lower().strip(","):
                out.pop()
            elif words[0].lower() in JOINERS:
                words[0] = words[0].lower()
        out += words
    return " ".join(out)


def _unpunctuated(tokens):
    text = "".join(tokens)
    return len(text.split()) >= 12 and not any(c in text for c in ".,?!")


def _rms(x):
    return float(np.sqrt(np.mean(x**2)))
