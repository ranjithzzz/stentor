import unittest

from stentor.grammar import fix


class Grammar(unittest.TestCase):
    def test_slips(self):
        for said, want in (
            ("Create a account.", "Create an account."),
            ("It took a hour for an user.", "It took an hour for a user."),
            ("An button and a image.", "A button and an image."),
            ("They was ready and we was late.", "They were ready and we were late."),
            ("It don't work.", "It doesn't work."),
            ("There is few changes to do.", "There are few changes to do."),
            ("There's two full stops.", "There are two full stops."),
            ("How much words have I spoken?", "How many words have I spoken?"),
            ("It looks much more cooler.", "It looks much cooler."),
            ("Something more cooler.", "Something cooler."),
            ("You should of called.", "You should have called."),
            ("This is better then the old one.", "This is better than the old one."),
            ("The alignment is need to be changed.", "The alignment needs to be changed."),
            ("All those kind of stuffs.", "All those kinds of stuff."),
            ("Check all of those stuffs.", "Check all of that stuff."),
            ("It doesn't always has to be blue.", "It doesn't always have to be blue."),
            ("I didn't went there.", "I didn't go there."),
            ("But i want it and i'm sure.", "But I want it and I'm sure."),
        ):
            self.assertEqual(fix(said), want)

    def test_good_english_is_left_alone(self):
        for text in (
            "A user joined a university for one year.", "An hour is an honest amount.",
            "He has a European phone and a one-time code.", "There is one change and there are two bugs.",
            "It is much more useful and much better.", "What I did made sense.",
            "Better then, worse now.", "That kind of thing is more common.",
            "The car needs to be washed.",
            "She would, of course, agree.", "I had more words than time.", "It was an unusual use of a uniform.",
            "An HTML page.", "What I told you was wrong.",
            "One of these was broken.", "Does it have a button?", "Plan a and plan b are ready.",
            "An unimportant detail.", "A ubiquitous app.", "So much changes in a day.",
            "An FBI agent.", "She stuffs the bag.", "Let it have a rest.", "It got better then we left.", "It was I who called.", "Did you see what they had?", "It was an MRI scan.",
        ):
            self.assertEqual(fix(text), text)


if __name__ == "__main__":
    unittest.main()
