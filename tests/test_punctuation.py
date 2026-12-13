import unittest

import numpy as np

from stentor import punctuate
from stentor.segmenter import RATE, LiveTranscript, join
from stentor.textproc import clean, split_tags


class Tidy(unittest.TestCase):
    def check(self, raw, want):
        self.assertEqual(clean(raw), want)

    def test_double_marks(self):
        self.check("Private or public? . You tell me.", "Private or public? You tell me.")
        self.check("A few things to change. . Yeah, so go.", "A few things to change. Yeah, so go.")
        self.check("Wait.. What?.", "Wait. What?")
        self.check("One more thing:. Is it ready?", "One more thing. Is it ready?")
        self.check("Yes ,. please do it now.", "Yes. Please do it now.")

    def test_numbers_and_names_survive(self):
        self.check("Version 3.5 costs 1,200 at example.com today.",
                   "Version 3.5 costs 1,200 at example.com today.")

    def test_questions(self):
        self.check("Can you send me the file.", "Can you send me the file?")
        self.check("So what does that mean.", "So what does that mean?")
        self.check("Where are you going tomorrow.", "Where are you going tomorrow?")
        self.check("Is it ready. I need it.", "Is it ready? I need it.")

    def test_statements_stay_statements(self):
        for text in ("Do this now.", "Have it ready by five.", "What you did is great.",
                     "When it is done, tell me.", "Should you need help, call me.",
                     "You are right.", "Turn to the right.", "I think that's all right."):
            self.check(text, text)

    def test_tag_question(self):
        self.check("Everything is pinpoint perfect right.", "Everything is pinpoint perfect, right?")
        self.check("Everything works now right?", "Everything works now, right?")
        self.check("Everything works now, right.", "Everything works now, right?")

    def test_tag_inside_a_run(self):
        self.assertEqual(split_tags("it looks perfect right so we go"), "it looks perfect, right? So we go")
        self.assertEqual(split_tags("turn right so you see it"), "turn right so you see it")

    def test_missing_final_stop(self):
        self.check("I will call you later today", "I will call you later today.")
        self.check("GitHub", "GitHub")


class Gaps(unittest.TestCase):
    def fake(self, text):
        marks = {"one": ".", "tuesday": ",", "does": ".", "there": "?"}
        return " ".join(w + marks.get(w, "") for w in text.split())

    def test_only_bare_runs_change(self):
        short = "Meet me there on Tuesday."
        self.assertEqual(punctuate.fill_gaps(short, self.fake), short)

    def test_words_and_capitals_are_kept(self):
        raw = "we met Sam on Tuesday and he said GitHub does work for that one so we will go ahead now."
        want = "we met Sam on Tuesday, and he said GitHub does work for that one. so we will go ahead now."
        self.assertEqual(punctuate.fill_gaps(raw, self.fake), want)

    def test_model_that_changes_words_is_ignored(self):
        raw = " ".join(["word"] * 20)
        self.assertEqual(punctuate.fill_gaps(raw, lambda t: "something else"), raw)


class Joins(unittest.TestCase):
    def test_mid_sentence_join(self):
        self.assertEqual(join(["a lot of time", " time. And"]), "a lot of time. And")
        self.assertEqual(join(["I do not want that", "Because I write"]), "I do not want that because I write")
        self.assertEqual(join(["Ask for Sam.", "Sam knows."]), "Ask for Sam. Sam knows.")
        self.assertEqual(join(["we met", "Sam"]), "we met Sam")

    def test_locked_sentence_is_not_repeated(self):
        live = LiveTranscript(lambda audio: ([".", "ge", " Next", " one", "."], [0.0, 0.1, 0.5, 0.9, 1.2]))
        live.feed(np.full(2 * RATE, 0.1, np.float32))
        live._texts, live._locked = ["Few things to change."], 1
        self.assertEqual(live.finish(), "Few things to change. Next one.")


if __name__ == "__main__":
    unittest.main()
