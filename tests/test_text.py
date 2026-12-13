import time
import unittest

import numpy as np

from stentor.segmenter import RATE, LiveTranscript
from stentor.store import Store
from stentor.textproc import clean


class Clean(unittest.TestCase):
    def check(self, raw, want, **kw):
        self.assertEqual(clean(raw, **kw), want)

    def test_fillers(self):
        self.check("Um, so I think, uh, we should go.", "So I think, we should go.")
        self.check("The the umbrella is hummus.", "The umbrella is hummus.")
        self.check("Um, yes.", "Um, yes.", remove_fillers=False)

    def test_meaningful_repeats_stay(self):
        self.check("I know that that is very very good.", "I know that that is very very good.")

    def test_line_breaks(self):
        self.check("First point. New line. Second point.", "First point.\nSecond point.")
        self.check("Hi. New paragraph. Thanks", "Hi.\n\nThanks")
        self.check("We sell a new line of shoes.", "We sell a new line of shoes.")

    def test_scratch_that(self):
        self.check("Call Sam. Meet at five. Scratch that. Meet at six.", "Call Sam. Meet at six.")
        self.check("You can scratch that surface.", "You can scratch that surface.")

    def test_dictionary(self):
        self.check("Open get hub now.", "Open GitHub now.", words=[("get hub", "GitHub")])
        self.check("ask priya", "Ask Priya", words=[("", "Priya")])
        self.check("The category is cat.", "The category is dog.", words=[("cat", "dog")])
        self.check("use path", r"Use C:\new\1", words=[("path", r"C:\new\1")])

    def test_snippets(self):
        s = [("my sign off", "Thanks,\nPriya")]
        self.check("My sign off.", "Thanks,\nPriya", snippets=s)
        self.check("Great. my sign off", "Great. Thanks,\nPriya", snippets=s)

    def test_empty(self):
        self.check("", "")
        self.check("Um.", "")


def tone(seconds, level=0.1):
    return np.sin(np.arange(int(seconds * RATE)) * 0.2).astype(np.float32) * level


def silence(seconds):
    return np.zeros(int(seconds * RATE), np.float32)


class FakeDecoder:
    """Each 1 s of sound is a word. A word every `sentence` seconds ends in a full stop."""

    def __init__(self, sentence):
        self.sentence, self.calls = sentence, 0

    def __call__(self, audio):
        self.calls += 1
        tokens, times = [], []
        for i in range(0, len(audio), RATE):
            word = int(round(float(np.max(audio[i : i + RATE])) * 1000))
            if word:
                tokens.append(f" w{word}" + ("." if word % self.sentence == 0 else ""))
                times.append(i / RATE)
        return tokens, times



class Live(unittest.TestCase):
    def run_all(self, audio, sentence=5):
        decoder = FakeDecoder(sentence)
        live = LiveTranscript(decoder)
        for i in range(0, len(audio), 480):
            live.feed(audio[i : i + 480])
            live.work()
        before = decoder.calls
        return live.finish(), decoder.calls - before, live

    def test_silence_gives_nothing(self):
        text, _, live = self.run_all(silence(40))
        self.assertEqual(text, "")
        self.assertLess(len(live._audio), 25 * RATE)

    def test_pause_before_release_needs_no_final_decode(self):
        text, final_calls, _ = self.run_all(np.concatenate([tone(3), silence(0.6)]))
        self.assertTrue(text)
        self.assertEqual(final_calls, 0)

    def test_open_audio_stays_bounded(self):
        for sentence in (5, 10_000):
            live = self.run_all(tone(90), sentence)[2]
            self.assertLess(len(live._audio), 40 * RATE)


class Storage(unittest.TestCase):
    def test_round_trip(self):
        s = Store(":memory:")
        self.assertEqual(s.get("hotkey"), "Ctrl + Win")
        s.set("hotkey", "F9")
        self.assertEqual(s.get("hotkey"), "F9")
        s.add_history("100% Done", "notepad", 2, 1.5)
        self.assertEqual(len(s.history("%")), 1)
        self.assertEqual(len(s.history("zzz")), 0)
        self.assertEqual(s.rows()[0][1:], ("100% Done", 2, 1.5))

    def test_expiry(self):
        s = Store(":memory:")
        now = time.time()
        for days in (0, 2, 4, 40):
            s.db.execute("insert into history(at,text,app,words,seconds) values(?,?,'',5,1)",
                         (now - days * 86400, f"{days} days old"))
        s.db.commit()
        self.assertEqual(s.delete_expired(now), 0)
        s.set("keep_days", 3)
        self.assertEqual(s.delete_expired(now), 2)
        self.assertEqual(sorted(r[2] for r in s.history()), ["0 days old", "2 days old"])


if __name__ == "__main__":
    unittest.main()
