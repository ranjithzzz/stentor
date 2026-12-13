import unittest

from stentor.textproc import clean, word_count


class Lists(unittest.TestCase):
    def check(self, said, want):
        self.assertEqual(clean(said, lists=True), want)

    def test_things_you_gotta_do(self):
        self.check("Okay, the first thing you gotta do is boil some water. And the second thing or "
                   "add the pasta. As a third thing, your sauce goes in.",
                   "1. Boil some water.\n2. Add the pasta.\n3. Your sauce goes in.")

    def test_run_on(self):
        self.check("the first thing is open the app and the second thing is click login and the last step is "
                   "check your email", "1. Open the app.\n2. Click login.\n3. Check your email.")

    def test_lead_in_and_rest(self):
        self.check("Here is the plan. First, fix the menu. Second, test it on a phone. Does that work for you?",
                   "Here is the plan.\n1. Fix the menu.\n2. Test it on a phone.\n\nDoes that work for you?")

    def test_steps_and_numbers(self):
        self.check("Step one, open settings. Step two, pick a mic.", "1. Open settings.\n2. Pick a mic.")
        self.check("Step 1 open settings step 2 pick a mic", "1. Open settings.\n2. Pick a mic.")
        self.check("Number one, speed. Number two, price.", "1. Speed.\n2. Price.")

    def test_loose_wording_after_a_clear_start(self):
        self.check("Well, the first step we have to do is paint the wall second wait for it to dry "
                   "overnight. And the third is hang the picture.",
                   "1. Paint the wall.\n2. Wait for it to dry overnight.\n3. Hang the picture.")
        self.check("First open the app, second click login and third check your email.",
                   "1. Open the app.\n2. Click login.\n3. Check your email.")
        self.check("The first thing is the menu. The second one is the footer. The last one is the logo.",
                   "1. The menu.\n2. The footer.\n3. The logo.")

    def test_more_ways_to_say_points(self):
        three = "1. Fix the header.\n2. Change the colour.\n3. Remove the button."
        self.check("There are three things. One, fix the header. Two, change the colour. Three, remove the "
                   "button.", "There are three things.\n" + three)
        self.check("First fix the header. Then change the colour. After that remove the button.", three)
        self.check("My first point is fix the header, next point is change the colour, and the last point is "
                   "remove the button", three)
        self.check("First I want you to fix it, second I want the colour to be green, and third remove the button",
                   "1. I want you to fix it.\n2. I want the colour to be green.\n3. Remove the button.")

    def test_bullets(self):
        self.check("We need a few things. Bullet point milk. Bullet point eggs, next bullet point bread.",
                   "We need a few things.\n\u2022 Milk.\n\u2022 Eggs.\n\u2022 Bread.")
        self.check("Bullet one, call the vendor, bullet two, send the invoice.",
                   "\u2022 Call the vendor.\n\u2022 Send the invoice.")
        self.assertEqual(word_count("\u2022 Call Sam.\n\u2022 Rest."), 3)

    def test_ordinary_talk_is_left_alone(self):
        for text in ("The first thing I saw was the sea, and the second thing I saw was a boat.",
                     "Give me a second, I will be right back.", "The first time was better than the second time.",
                     "First, let me say thank you for coming.", "He came second, and she came first.",
                     "The second thing is the price.",
                     "The first image is blue and the second image is green.",
                     "I bit the bullet and bought a bullet train ticket.",
                     "The first thing is speed, so wait a second before you click.",
                     "First call was good, second call was bad.", "I like a bullet point, and this bullet point is good.", "First open the app, then click login.", "One, two, three, go.",
                     "One day I will go. Two days later I came back.", "First, we ate. Then we left.",
                     "The first thing is speed. Then we can talk.", "Make that point again at one point.", "The first thing was bad and the second thing was worse."):
            self.check(text, text)

    def test_off_by_default_and_word_count(self):
        text = "First, fix it now. Second, test it now."
        self.assertEqual(clean(text), text)
        self.assertEqual(word_count("1. Fix it.\n2. Test it."), 4)


if __name__ == "__main__":
    unittest.main()
