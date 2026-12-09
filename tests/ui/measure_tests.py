"""R37's N5: how fast a long test is, measured rather than guessed. Not a test: it prints a
report, and fails only if something it drives breaks.

    scripts/ui-tests.sh -p 'measure_tests.py'

It runs on the UI tests' private display, so no window appears on your screen and your
notes are never touched. The normal UI test run leaves it out (its file name doesn't
start with test_).

N5 asks that a 200-question test opens in under 0.3 s, and that a clock tick costs under
1 ms. The test is generated: 120 a/b/c/d questions, 50 multiple-choice ones and 30 open
ones, each with a prompt of a few lines. Times are wall-clock milliseconds, "median / max"
where something was repeated."""
from __future__ import annotations

import statistics
import time
from datetime import timedelta

from . import support as ui
from .test_custom_tests import idle
from .test_taking_tests import TakingBase

QUESTIONS = (("single", 120), ("multiple", 50), ("open", 30))
PROMPT = ("In a system with several replicas of each partition, what happens to reads and writes when "
          "one replica falls behind the others for a while, and how does the client notice?")


def long_test():
    out = ["A Long Test", "=" * 60, "Format: notterizmus-test/1", "Test ID: a-long-test-0000aaaa",
           "Target time: 3 h", ""]
    n = 0
    for kind, count in QUESTIONS:
        for _ in range(count):
            n += 1
            out += [f"Question {n}", "-" * 60, f"Type: {kind}"]
            if kind != "single":
                out.append(f"Points: {2 if kind == 'multiple' else 4}")
            out += ["Prompt:", f"{n}. {PROMPT}"]
            if kind == "open":
                out += ["Sample answer:", PROMPT, "Key points:", "- One", "- Two", "- Three", ""]
                continue
            out += ["Options:"] + [f"{letter}) Option {letter} of question {n}, a line of text" for letter in "abcd"]
            out += [f"Correct: {'b' if kind == 'single' else 'a, c'}", "Explanation:", PROMPT, ""]
    return ("\n".join(out).rstrip() + "\n").encode("utf-8")


def ms(seconds):
    return f"{seconds * 1000:.1f}"


class MeasureTests(TakingBase):
    def test_a_200_question_test(self):
        path = self.file(long_test(), "A Long Test - test.txt")
        self.import_file(path)
        self.respond("skip")
        self.shown_page()
        self.to_list()
        row = next(r for r in self.rows() if r.get_title() == "A Long Test")

        t0 = time.perf_counter()
        self.aw.open_test_row(row)
        ui.wait_for(lambda: self.aw.test_page is not None and self.aw.test_page.get_mapped(), "the test page")
        idle()
        opened = time.perf_counter() - t0

        t0 = time.perf_counter()
        self.aw.activate_action("win.start", None)
        ui.wait_for(lambda: self.aw.attempt_page is not None and self.aw.attempt_page.get_mapped(),
                    "the attempt page")
        built = time.perf_counter() - t0
        idle()
        started = time.perf_counter() - t0
        page = self.aw.attempt_page
        self.assertEqual(len(page.rows), 200)

        steps = []
        for _ in range(20):
            t0 = time.perf_counter()
            page.step(1)
            steps.append(time.perf_counter() - t0)

        ticks = []
        for _ in range(300):
            self.now += timedelta(seconds=1)
            t0 = time.perf_counter()
            page.tick()
            ticks.append(time.perf_counter() - t0)
        ui.frames(2)

        print("\nN5: a test of 200 questions (120 a/b/c/d, 50 multiple choice, 30 open), in ms")
        print(f"  the test page shown                      {ms(opened)}")
        print(f"  Start Attempt until the page is mapped   {ms(built)}  (N5: under 300)")
        print(f"  … and settled                            {ms(started)}")
        print(f"  the next question                        {ms(statistics.median(steps))} / {ms(max(steps))}")
        print(f"  a clock tick                             {ms(statistics.median(ticks))} / {ms(max(ticks))}"
              "  (N5: under 1)")
