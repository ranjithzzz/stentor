import unittest
from datetime import date, datetime, timedelta

from stentor.stats import Summary, clock, duration, kind, scale, share_saved, streak
from stentor.textproc import count_fillers

TODAY = date(2026, 12, 13)


class Stats(unittest.TestCase):
    def test_kinds(self):
        self.assertEqual(kind("1. Create an account.\n2. Log in.", 6), "Lists")
        self.assertEqual(kind("Do this:\n1. Create an account.\n2. Log in.", 8), "Lists")
        self.assertEqual(kind("word " * 40, 40), "Long dictations")
        self.assertEqual(kind("Is it ready?", 3), "Questions")
        self.assertEqual(kind("Yes, it is.", 3), "Short notes")

    def test_streak_survives_until_the_day_is_over(self):
        days = {TODAY - timedelta(days=n) for n in (1, 2, 4)}
        self.assertEqual(streak(days, TODAY), 2)
        self.assertEqual(streak(days | {TODAY}, TODAY), 3)
        self.assertEqual(streak(set(), TODAY), 0)

    def test_summary(self):
        at = datetime(2026, 12, 13, 10, 5).timestamp()
        s = Summary([(at, "Is it ready?", 3, 2.0), (at - 86400, "Yes.", 1, 1.0)], TODAY)
        self.assertEqual((s.today_words, s.today_count, s.hours[10], s.streak, s.count), (3, 1, 3, 2, 2))
        self.assertEqual([words for _day, words in s.week], [0, 0, 0, 0, 0, 1, 3])

    def test_time_saved(self):
        self.assertAlmostEqual(share_saved(40, 15), 0.75)
        self.assertEqual(share_saved(1, 60), 0)
        self.assertEqual(share_saved(0, 5), 0)
        self.assertEqual([duration(m) for m in (0.2, 9, 60, 155)],
                         ["under a minute", "9 min", "1 h", "2 h 35 min"])

    def test_clock_and_scale(self):
        self.assertEqual([clock(0), clock(12), clock(15), clock(9, 5)], ["12 AM", "12 PM", "3 PM", "9:05 AM"])
        self.assertEqual([scale(n) for n in (0, 4, 90, 1295)], [1, 1, 50, 500])

    def test_fillers(self):
        self.assertEqual(count_fillers("Um, I I think uh it is is ready"), 4)
        self.assertEqual(count_fillers("The umbrella is here"), 0)
