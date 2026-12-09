"""The exam clock of a custom test's attempt (R37, C1–C3, C7): given the time, never reading it."""
import unittest
from datetime import datetime, timedelta, timezone

from notterizmus.exam_clock import ExamClock, clock_text, spoken, time_spent

START = datetime(2026, 12, 8, 13, 2, 11, tzinfo=timezone.utc)


def at(seconds):
    return START + timedelta(seconds=seconds)


class ClockTextTest(unittest.TestCase):
    def test_minutes_and_seconds_then_hours(self):
        self.assertEqual(clock_text(0), "0:00")
        self.assertEqual(clock_text(754), "12:34")
        self.assertEqual(clock_text(3599), "59:59")
        self.assertEqual(clock_text(3723), "1:02:03")

    def test_spoken(self):
        self.assertEqual(spoken(754), "12 minutes 34 seconds")
        self.assertEqual(spoken(180), "3 minutes")
        self.assertEqual(spoken(61), "1 minute 1 second")
        self.assertEqual(spoken(3723), "1 hour 2 minutes 3 seconds")
        self.assertEqual(spoken(0), "0 seconds")


class ExamClockTest(unittest.TestCase):
    def setUp(self):
        self.clock = ExamClock(START, target=900, yellow=720)

    def test_counts_down_to_the_target_then_over(self):
        self.assertEqual(self.clock.text(at(0)), "15:00 left")
        self.assertEqual(self.clock.text(at(0.9)), "15:00 left")
        self.assertEqual(self.clock.text(at(146)), "12:34 left")
        self.assertEqual(self.clock.text(at(900)), "0:00 left")
        self.assertEqual(self.clock.text(at(1000)), "+1:40 over")

    def test_the_brackets(self):
        self.assertEqual([self.clock.bracket(at(s)) for s in (0, 719, 720, 900, 901)],
                         ["green", "green", "yellow", "yellow", "red"])

    def test_the_default_yellow_is_80_percent_of_the_target(self):
        clock = ExamClock(START, target=600)
        self.assertEqual([clock.bracket(at(s)) for s in (479, 480)], ["green", "yellow"])

    def test_no_target_counts_up_without_a_bracket(self):
        clock = ExamClock(START)
        self.assertEqual(clock.text(at(754)), "12:34")
        self.assertEqual(clock.bracket(at(754)), "none")
        self.assertIsNone(clock.next_change(at(754)))
        self.assertEqual(clock.description(at(754)), "12 minutes 34 seconds")

    def test_a_clock_set_back_counts_as_zero(self):
        self.assertEqual(self.clock.elapsed(at(-30)), 0)
        self.assertEqual(self.clock.text(at(-30)), "15:00 left")
        self.assertEqual(time_spent(START, at(-30)), 0)
        self.assertEqual(time_spent(START, at(1300.7)), 1300)

    def test_a_long_overtime(self):
        self.assertEqual(self.clock.text(at(900 + 3723)), "+1:02:03 over")
        self.assertEqual(self.clock.description(at(900 + 3723)), "1 hour 2 minutes 3 seconds over, red")

    def test_the_description_names_the_bracket(self):
        self.assertEqual(self.clock.description(at(146)), "12 minutes 34 seconds left, green")
        self.assertEqual(self.clock.description(at(780)), "2 minutes left, yellow")

    def test_it_ticks_on_the_second_of_the_start(self):
        self.assertAlmostEqual(self.clock.next_tick(at(10.25)), 0.75)
        self.assertAlmostEqual(self.clock.next_tick(at(10)), 1)
        self.assertAlmostEqual(self.clock.next_tick(at(-5)), 5)

    def test_when_the_bracket_next_changes(self):
        self.assertEqual(self.clock.next_change(at(700)), 20)
        self.assertEqual(self.clock.next_change(at(720)), 181)  # red once past the target
        self.assertIsNone(self.clock.next_change(at(901)))

    def test_the_messages_when_it_turns(self):
        self.assertEqual(self.clock.message("yellow"), "3 minutes left")
        self.assertEqual(self.clock.message("red"), "Time's up; the clock keeps counting")
        self.assertIsNone(self.clock.message("green"))


if __name__ == "__main__":
    unittest.main()
