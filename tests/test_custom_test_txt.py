"""Custom test files (R37): tests, answers and results as text.

The golden files in fixtures/custom_tests/ are the contract between the app and the two
Claude skills (R37, F6): the valid ones read and are written again byte for byte, and each
invalid one fails at the line and question, and in the words, that invalid/expected.json
gives. The format doc's examples are the golden files."""
from __future__ import annotations

import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

from notterizmus import custom_test_txt as ct

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures" / "custom_tests"
INVALID = FIXTURES / "invalid"
EXPECTED = json.loads((INVALID / "expected.json").read_text(encoding="utf-8"))
DOC = ROOT / "docs" / "formats" / "custom-tests.md"
GOLDEN = [f"{name}.{kind}.txt" for name in ("replication", "mini") for kind in ("test", "answers", "results")]


def golden(name):
    return (FIXTURES / name).read_bytes()


def read(name):
    return ct.parse(golden(name))


def error(data, against=None):
    """The TestFileError that data raises, read on its own or against an answers file."""
    try:
        doc = ct.parse(data)
        if against is not None:
            ct.check_against(doc, ct.parse(against))
    except ct.TestFileError as e:
        return e
    raise AssertionError("no TestFileError")


def mini_test(changes):
    """mini.test.txt's text, with lines replaced: {line number: new text or None}."""
    lines = golden("mini.test.txt").decode().split("\n")
    for number, text in sorted(changes.items(), reverse=True):
        if text is None:
            del lines[number - 1]
        else:
            lines[number - 1] = text
    return "\n".join(lines)


def doc_examples():
    """The code blocks under the format doc's three "### Example" headings, in order."""
    lines = DOC.read_text(encoding="utf-8").split("\n")
    blocks = []
    for i, line in enumerate(lines):
        if line == "### Example":
            start = lines.index("```", i) + 1
            blocks.append(lines[start:lines.index("```", start)])
    return blocks


class GoldenFilesTest(unittest.TestCase):
    """The six valid files: the format doc's examples in full, and the small test."""

    def test_each_reads_as_its_kind(self):
        for name in GOLDEN:
            with self.subTest(name):
                self.assertEqual(read(name).kind, name.split(".")[1])

    def test_each_is_written_again_byte_for_byte(self):
        for name in GOLDEN:
            with self.subTest(name):
                self.assertEqual(ct.write(read(name)).encode("utf-8"), golden(name))

    def test_the_test(self):
        t = read("replication.test.txt")
        self.assertEqual(t.title, "Replication and Partitioning")
        self.assertEqual(t.test_id, "replication-and-partitioning-7f3c9a2e")
        self.assertEqual((t.language, t.book), ("en", "Designing Data-Intensive Applications"))
        self.assertEqual(t.chapters, [ct.Chapter("5", "Replication"), ct.Chapter("6", "Partitioning")])
        self.assertEqual((t.target_time, t.yellow_from), (15 * 60, 12 * 60))
        self.assertIsNone(t.choice_scoring)
        self.assertEqual(t.created, ct.Stamp(datetime(2026, 12, 8, 14, 30, tzinfo=timezone(timedelta(hours=2))), seconds=False))
        self.assertEqual((t.generator, t.sources), ("notterizmus-test-generator 1.0", "notes: 05 Replication, 06 Partitioning"))
        self.assertEqual(t.instructions, "Answer from memory. Questions 1 and 2 have one right option; question 3\n"
                                         "can have several; question 4 wants a couple of paragraphs.")
        self.assertEqual([(q.number, q.type, q.points, q.suggested_time) for q in t.questions],
                         [(1, "single", 1, 75), (2, "single", 1, 75), (3, "multiple", 2, 120), (4, "open", 8, 600)])
        q1, q3, q4 = t.questions[0], t.questions[2], t.questions[3]
        self.assertEqual((q1.topic, q1.chapter), ("Replication lag", "5"))
        self.assertEqual([o.letter for o in q1.options], list("abcd"))
        self.assertEqual(q1.options[1].text, "Read-after-write consistency")
        self.assertEqual((q1.correct, q3.correct), (("b",), ("b", "c")))
        self.assertTrue(q1.explanation.startswith("Read-after-write (read-your-writes) consistency promises"))
        self.assertTrue(q4.sample_answer.endswith("be restored from one holding an old value."))
        self.assertEqual(len(q4.key_points), 5)
        self.assertEqual(q4.key_points[0], "The read and write sets overlap when w + r > n")
        self.assertEqual((q4.options, q4.correct, q4.explanation), ([], (), None))
        self.assertEqual(t.extra, {})

    def test_the_answers(self):
        a = read("replication.answers.txt")
        self.assertEqual(a.title, "Replication and Partitioning", "the title without “ (answers)”")
        self.assertEqual((a.test_id, a.attempt_id, a.attempt_number),
                         ("replication-and-partitioning-7f3c9a2e", "2026-12-08T13:02:11Z", 2))
        self.assertEqual(a.choice_scoring, ct.DEFAULT_SCORING)
        self.assertEqual(a.started.at, datetime(2026, 12, 8, 13, 2, 11, tzinfo=timezone.utc))
        self.assertEqual((a.time_spent, a.time_bracket, a.time_on_questions), (21 * 60 + 40, "red", 20 * 60 + 25))
        self.assertEqual(a.choice_score, ct.Score(Decimal("1.5"), Decimal(4)))
        self.assertEqual(a.app, "Notterizmus 1.13.0")
        q = a.questions
        self.assertEqual([x.chosen for x in q], [("b",), ("a",), ("b",), None])
        self.assertEqual([x.score for x in q[:3]], [ct.Score(Decimal(1), Decimal(1)), ct.Score(Decimal("-0.5"), Decimal(1)),
                                                    ct.Score(Decimal(1), Decimal(2))])
        self.assertEqual([x.time_on_question for x in q], [72, 58, 150, 945])
        self.assertTrue(q[3].answer.startswith("A write goes to all n replicas"))
        self.assertTrue(q[3].answer.endswith("overlap them."))

    def test_the_results(self):
        r = read("replication.results.txt")
        self.assertEqual(r.total_score, ct.Score(Decimal("7.1"), Decimal(12), Decimal("59.2")))
        self.assertEqual(r.rater, "notterizmus-test-rater 1.0")
        self.assertTrue(r.summary.startswith("Replication lag is solid."))
        self.assertEqual([x.score for x in r.questions],
                         [ct.Score(Decimal(g), Decimal(m)) for g, m in (("1", "1"), ("-0.5", "1"), ("1", "2"), ("5.6", "8"))])
        self.assertEqual([x.feedback is None for x in r.questions], [True, False, False, False])

    def test_the_results_fit_their_answers(self):
        for name in ("replication", "mini"):
            with self.subTest(name):
                ct.check_against(read(f"{name}.results.txt"), read(f"{name}.answers.txt"))


class InvalidFilesTest(unittest.TestCase):
    """One file per rule a reader checks, each with the error it must raise."""

    def assertFails(self, e, case):
        self.assertEqual((e.reason, e.line, e.question), (case["reason"], case["line"], case["question"]))
        self.assertEqual(str(e), case["message"])

    def test_each_fails_where_and_how_expected_json_says(self):
        for case in EXPECTED["cases"]:
            with self.subTest(case["file"]):
                against = golden(case["against"]) if "against" in case else None
                if against is not None:
                    ct.parse((INVALID / case["file"]).read_bytes())  # valid on its own
                self.assertFails(error((INVALID / case["file"]).read_bytes(), against), case)

    def test_every_invalid_file_has_its_case(self):
        files = {p.name for p in INVALID.glob("*.txt")}
        cases = [c["file"] for c in EXPECTED["cases"]]
        self.assertEqual(sorted(cases), sorted(set(cases)), "a file listed twice")
        self.assertEqual(files, set(cases))

    def test_a_file_over_5_mb(self):
        text = golden("mini.test.txt")
        line = "A, E, I, O or U.\n".encode()
        data = text + line * ((5 * 1024 * 1024 - len(text)) // len(line) + 1)
        self.assertGreater(len(data), 5 * 1024 * 1024)
        self.assertFails(error(data), EXPECTED["made_by_the_test"][0])
        self.assertFails(error(data.decode()), EXPECTED["made_by_the_test"][0])

    def test_a_file_of_201_questions(self):
        text = golden("mini.test.txt").decode()
        third = text[text.index("Question 3"):]
        data = text + "".join("\n" + third.replace("Question 3", f"Question {n}") for n in range(4, 202))
        self.assertFails(error(data), EXPECTED["made_by_the_test"][1])
        self.assertEqual(len(ct.parse(data[:data.index("\nQuestion 201")]).questions), 200)


def edited(name, *changes):
    """A golden file's text with each (old, new) replaced; old must be there once."""
    text = golden(name).decode()
    for old, new in changes:
        assert text.count(old) == 1, old
        text = text.replace(old, new)
    return text


class WordingTest(unittest.TestCase):
    """Rules whose words depend on the kind of question or file: each form besides the one
    in expected.json. Among them, the format doc's Errors example of a results file."""

    def test_each_form(self):
        wrong_q2 = edited("replication.results.txt", ("Total score: 7.1 / 12 (59.2%)", "Total score: 8.6 / 12 (71.7%)"),
                          ("Score: -0.5 / 1", "Score: 1 / 1"))
        more_q3 = edited("replication.results.txt", ("Total score: 7.1 / 12 (59.2%)", "Total score: 8.1 / 12 (67.5%)"),
                         ("Score: 1 / 2", "Score: 2 / 2"))
        none_q1 = edited("mini.answers.txt", ("Choice score: 2 / 3", "Choice score: 1 / 3"),
                         ("Your choice: b\nCorrect: b\nScore: 1 / 1", "Your choice: none\nCorrect: b\nScore: 0 / 1"))
        for data, against, message in (
                (wrong_q2, golden("replication.answers.txt"),
                 "Line 29, question 2: the results give 1 / 1, but your choice a was wrong (the answer is b), "
                 "which scores -0.5 / 1"),
                (more_q3, golden("replication.answers.txt"),
                 "Line 38, question 3: the results give 2 / 2, but your choices b (the answer is b, c) score 1 / 2"),
                (golden("mini.results.txt"), none_q1,
                 "Line 13, question 1: the results give 1 / 1, but you chose none (the answer is b), which scores 0 / 1"),
                (edited("mini.test.txt", ("Format: notterizmus-test/1", "Format:")), None, "Line 3: “Format:” has no value"),
                (edited("mini.test.txt", ("a) A\nb) B\nCorrect: b", "b) A\nc) B\nCorrect: c")), None,
                 "Line 13, question 1: “b)” comes first: options are lettered in order, a), b), c)…"),
                (edited("mini.test.txt", ("Correct: b", "Correct: none")), None,
                 "Line 15, question 1: “Correct: none”, but an a/b/c/d question has one right option"),
                (edited("mini.test.txt", ("Test ID: mini-test", "Test ID: mini-test\nChapters: 5;")), None,
                 "Line 5: “Chapters:” has an empty item after the last “;”"),
                (edited("mini.test.txt", ("Target time: 5 min\n", "Target time: 5 min\nInstructions:\nGo.\n")), None,
                 "Line 6: the header needs a blank line after it, before “Instructions:”"),
                (edited("mini.answers.txt", ("Target time: 5 min\n", "")), None,
                 "Line 11: “Time bracket: yellow”, but the test has no target time, so it is none"),
                (edited("mini.answers.txt", ("Attempt number: 1", "Attempt number: 0")), None,
                 "Line 6: “Attempt number: 0” must be above 0"),
                (edited("mini.answers.txt", ("Started: 2026-12-09 12:00:00 +02:00\n", "")), None,
                 "Line 3: the header needs a “Started:”"),
                (edited("mini.answers.txt", ("Choice score: 2 / 3\n", "")), None,
                 "Line 3: the header needs a “Choice score:”, because the test has choice questions"),
                (edited("mini.answers.txt", ("Your choice: b", "Your choices: b")), None,
                 "Line 23, question 1: an a/b/c/d question takes “Your choice:”, not “Your choices:”"),
                (edited("mini.answers.txt", ("Choice score: 2 / 3", "Choice score: 1 / 3"), ("Score: 1 / 1", "Score: 0 / 1")),
                 None, "Line 25, question 1: “Score: 0 / 1”, but “Your choice: b” scores 1 / 1 by the rule "
                       "“right 2, wrong -1, floor -1”"),
                (edited("mini.answers.txt", ("Type: single\n", "Type: single\nHint:\n")), None,
                 "Line 18, question 1: “Hint:” isn't a label of a question in an answers file: they are “Prompt:”, "
                 "“Options:”, “Explanation:”, “Your answer:”, “Sample answer:” and “Key points:”"),
                (edited("mini.results.txt", ("Score: 1 / 1\n", "Score: 1 / 1\nHint:\n")), None,
                 "Line 14, question 1: “Hint:” isn't a label of a question in a results file: the only one is “Feedback:”"),
                (edited("mini.results.txt", ("Score: 1 / 1\n", "Score: 1 / 1\nWell done.\n")), None,
                 "Line 14, question 1: “Well done.” is neither a “Name: value” field nor a label such as “Feedback:”"),
                (edited("mini.results.txt", ("Summary:\nQuestion 2 missed that E is a vowel too.", "Summary:")), None,
                 "Line 8: “Summary:” has no text: write it, or remove the label"),
                (edited("mini.test.txt", ("Type: single", "Type: open")), None,
                 "Line 12, question 1: an open question can't have “Options:”"),
                (edited("mini.test.txt", ("Correct: a, c", "Correct: a, c\nExplanation:\nBecause.\nTarget: x")), None,
                 None)):
            with self.subTest(message):
                if message is None:
                    self.assertEqual(ct.parse(data).questions[1].explanation, "Because.\nTarget: x")
                    continue
                self.assertEqual(str(error(data, against)), message)


class DamageTest(unittest.TestCase):
    """Any one line of a golden file taken out, doubled or emptied: the file reads, or
    TestFileError says why not; nothing else is raised. What reads is written back as read."""

    def test_any_line(self):
        for name in GOLDEN:
            lines = golden(name).decode().split("\n")
            for n in range(len(lines)):
                for how, damaged in (("without", lines[:n] + lines[n + 1:]), ("doubled", lines[:n + 1] + lines[n:]),
                                     ("emptied", lines[:n] + [""] + lines[n + 1:])):
                    with self.subTest(name=name, line=n + 1, how=how):
                        try:
                            doc = ct.parse("\n".join(damaged))
                        except ct.TestFileError as e:
                            self.assertTrue(e.reason)
                            continue
                        self.assertEqual(ct.parse(ct.write(doc)), doc)


class FormatDocTest(unittest.TestCase):
    """The format doc's three examples are the golden files: the test and the results byte
    for byte, and the answers line for line wherever the doc doesn't cut them to "…"."""

    def test_the_test_example(self):
        self.assertEqual("\n".join(doc_examples()[0]) + "\n", golden("replication.test.txt").decode())

    def test_the_results_example(self):
        self.assertEqual("\n".join(doc_examples()[2]) + "\n", golden("replication.results.txt").decode())

    def test_the_answers_example(self):
        shown, full = doc_examples()[1], golden("replication.answers.txt").decode().rstrip("\n").split("\n")
        i = 0
        for n, line in enumerate(shown):
            if line.endswith("…"):  # "…" alone stands for lines, "text …" for the rest of a text
                if line != "…":
                    self.assertTrue(full[i].startswith(line[:-1].rstrip()), f"doc line {line!r}, file line {full[i]!r}")
                    i += 1
                following = shown[n + 1] if n + 1 < len(shown) else None
                while i < len(full) and full[i] != following:
                    i += 1
            else:
                self.assertEqual(line, full[i])
                i += 1
        self.assertEqual(i, len(full))


class RoundTripTest(unittest.TestCase):
    """Parsing what was written gives back the same data (F3), with unknown fields kept
    (F4) and texts as written: blank lines inside, indentation, any language."""

    def tricky_test(self):
        return ct.Test(
            title="Кратък тест: репликация", test_id="kratak-test-0a1b2c3d", language="bg",
            chapters=[ct.Chapter("5", "Репликация"), ct.Chapter(None, "Partitioning")],
            target_time=600, choice_scoring=ct.ChoiceScoring(Decimal(1), Decimal(-1), Decimal(0)),
            instructions="Отговаряйте по памет.\n\nInstructions:\n  indented",
            extra={"Difficulty": "hard"},
            questions=[
                ct.Question(1, "single", "Which line is the answer?\nCorrect: b\n\\Correct: b\n\\d+ matches digits\n"
                            "Question 2\n" + "-" * 12 + "\nOptions:", points=Decimal("1.5"), chapter="Репликация",
                            options=[ct.Option("a", "def f():\n    return 1\nb) not an option\n\nCorrect: a"),
                                     ct.Option("b", "Второ")],
                            correct=("b",), explanation="Because.\n\n  - see the notes", extra={"Bloom": "recall"}),
                ct.Question(2, "multiple", "Select all that apply.", points=Decimal(2), suggested_time=125,
                            options=[ct.Option(x, x.upper()) for x in "abc"], correct=("a", "c")),
                ct.Question(3, "open", "Explain.\nSample answer:", points=Decimal(8), suggested_time=600,
                            sample_answer="Because:\n\n    code\nKey points:", key_points=["One", "Two: three"]),
            ])

    def test_a_test(self):
        test = self.tricky_test()
        text = ct.write(test)
        self.assertEqual(ct.parse(text), test)
        self.assertEqual(ct.write(ct.parse(text)), text)
        self.assertIn("\n\\Correct: b\n\\\\Correct: b\n\\d+ matches digits\n\\Question 2\n", text)
        self.assertIn("\n    return 1\n\\b) not an option\n\n\\Correct: a\nb) Второ\n", text)
        self.assertIn("\n\\Instructions:\n", text)
        self.assertIn("Choice scoring: right 1, wrong -1, floor 0\n", text)
        self.assertIn("Difficulty: hard\n\nInstructions:\n", text)
        self.assertIn("Chapter: Репликация\nBloom: recall\nPrompt:\n", text)

    def test_answers_and_results(self):
        for name in ("replication.answers.txt", "replication.results.txt", "mini.answers.txt"):
            with self.subTest(name):
                doc = read(name)
                self.assertEqual(ct.parse(ct.write(doc)), doc)

    def test_a_blank_answer_and_an_answer_that_says_none(self):
        a = read("mini.answers.txt")
        a.questions[2].answer = None
        self.assertIn("\nYour answer: none\nSample answer:\n", ct.write(a))
        self.assertIsNone(ct.parse(ct.write(a)).questions[2].answer)
        a.questions[2].answer = "none"
        self.assertIn("\nYour answer:\nnone\nSample answer:\n", ct.write(a))
        self.assertEqual(ct.parse(ct.write(a)).questions[2].answer, "none")
        a.questions[2].answer = "  \n\n "
        self.assertIn("\nYour answer: none\n", ct.write(a), "a blank answer")

    def test_writers_drop_spaces_at_line_ends_and_blank_lines_around_texts(self):
        t = read("mini.test.txt")
        t.questions[0].prompt = "\n\nWhich letter   \ncomes second?\t\n\n"
        self.assertIn("\nPrompt:\nWhich letter\ncomes second?\nOptions:\n", ct.write(t))


class ReadingTest(unittest.TestCase):
    """What readers accept besides what writers write."""

    def same(self, data, name="mini.test.txt"):
        self.assertEqual(ct.parse(data), read(name))

    def test_crlf_a_byte_order_mark_and_no_last_line_break(self):
        text = golden("mini.test.txt")
        self.same(text.replace(b"\n", b"\r\n"))
        self.same(b"\xef\xbb\xbf" + text)
        self.same(text.rstrip(b"\n"))
        self.same(text.decode())
        self.same("﻿" + text.decode().replace("\n", "\r\n").rstrip())

    def test_spaces_at_line_ends_and_blank_lines_between_parts(self):
        text = golden("mini.test.txt").decode()
        self.same("\n\n" + text.replace("\n", "  \t\n").replace("Prompt:", "\nPrompt:").replace("Correct:", "\n\nCorrect:"))

    def test_names_labels_types_and_keywords_in_any_case(self):
        text = golden("mini.test.txt").decode()
        for old, new in (("Type: single", "TYPE: Single"), ("Prompt:", "PROMPT:"), ("Correct: a, c", "correct: A,C"),
                         ("Question 2\n", "QUESTION 2\n"), ("Target time: 5 min", "target  time: 5MIN")):
            text = text.replace(old, new)
        self.same(text)

    def test_unknown_fields_are_kept_in_the_header_and_in_questions(self):
        t = ct.parse(mini_test({5: "Target time: 5 min\nDifficulty: hard", 9: "Type: single\nBloom: recall"}))
        self.assertEqual(t.extra, {"Difficulty": "hard"})
        self.assertEqual(t.questions[0].extra, {"Bloom": "recall"})
        self.assertIn("Target time: 5 min\nDifficulty: hard\n", ct.write(t))
        self.assertIn("Type: single\nBloom: recall\nPrompt:\n", ct.write(t))

    def test_a_backslash_is_removed_only_before_a_shape_of_structure_there(self):
        t = ct.parse(mini_test({11: "\\Correct: b\n\\\\Correct: b\n\\d+\n\\a) A\n\\Prompt:\n\\Hint:\nHint:",
                                  13: "a) A\n\\b) more of a"}))
        self.assertEqual(t.questions[0].prompt, "Correct: b\n\\Correct: b\n\\d+\n\\a) A\nPrompt:\n\\Hint:\nHint:")
        self.assertEqual(t.questions[0].options[0].text, "A\nb) more of a")

    def test_indented_lines_are_text(self):
        t = ct.parse(mini_test({11: "Which letter?\n  Correct: a\n  Options:"}))
        self.assertEqual(t.questions[0].prompt, "Which letter?\n  Correct: a\n  Options:")

    def test_a_label_that_is_not_the_kinds_is_text_inside_a_block(self):
        t = ct.parse(mini_test({11: "Example:\nFeedback:\nInstructions:"}))
        self.assertEqual(t.questions[0].prompt, "Example:\nFeedback:\nInstructions:")

    def test_an_option_runs_on_over_lines(self):
        t = ct.parse(mini_test({13: "a) def f():\n       return 1\n\n   # done"}))
        self.assertEqual(t.questions[0].options[0].text, "def f():\n       return 1\n\n   # done")

    def test_a_test_s_own_scoring_rule(self):
        t = ct.parse(mini_test({5: "Target time: 5 min\nChoice scoring: Floor None, WRONG −1, right 1,5"}))
        self.assertEqual(t.choice_scoring, ct.ChoiceScoring(Decimal("1.5"), Decimal(-1), None))
        self.assertIn("Choice scoring: right 1.5, wrong -1, floor none\n", ct.write(t))


class ValuesTest(unittest.TestCase):
    def test_durations(self):
        for text, seconds in (("30 min", 1800), ("1 h 15 min", 4500), ("21 min 40 s", 1300), ("45 s", 45),
                              ("1h15min", 4500), ("2 hours", 7200), ("1 hr 5 mins", 3900), ("90 m", 5400),
                              ("10 minutes 3 seconds", 603), ("4 sec", 4), ("0 min", 0)):
            with self.subTest(text):
                self.assertEqual(ct.parse_duration(text), seconds)
        for text in ("soon", "", "15", "1.5 min", "15 min 1 h", "1 h 1 h", "-5 min", "5 ms"):
            with self.subTest(text), self.assertRaises(ValueError):
                ct.parse_duration(text)
        self.assertEqual([ct.format_duration(s) for s in (0, 45, 75, 900, 4500, 3600, 3661)],
                         ["0 s", "45 s", "1 min 15 s", "15 min", "1 h 15 min", "1 h", "1 h 1 min 1 s"])

    def test_dates_and_times(self):
        plus2 = timezone(timedelta(hours=2))
        for text, at, seconds, shown in (
                ("2026-12-08 15:02:11 +02:00", datetime(2026, 12, 8, 15, 2, 11, tzinfo=plus2), True, None),
                ("2026-12-08 14:30 +02:00", datetime(2026, 12, 8, 14, 30, tzinfo=plus2), False, None),
                ("2026-12-08T13:02:11Z", datetime(2026, 12, 8, 13, 2, 11, tzinfo=timezone.utc), True,
                 "2026-12-08 13:02:11 +00:00"),
                ("2026-12-08 15:02 +0200", datetime(2026, 12, 8, 15, 2, tzinfo=plus2), False, "2026-12-08 15:02 +02:00"),
                ("2026-12-08 9:05 −05:30", datetime(2026, 12, 8, 9, 5, tzinfo=timezone(-timedelta(hours=5, minutes=30))),
                 False, "2026-12-08 09:05 -05:30"),
                ("2026-12-08 15:02", datetime(2026, 12, 8, 15, 2), False, None)):
            with self.subTest(text):
                stamp = ct.parse_stamp(text)
                self.assertEqual((stamp.at, stamp.seconds), (at, seconds))
                self.assertEqual(str(stamp), shown or text)
        for text in ("yesterday", "2026-12-08", "2026-13-08 10:00", "2026-12-08 25:00", "08.12.2026 10:00"):
            with self.subTest(text), self.assertRaises(ValueError):
                ct.parse_stamp(text)

    def test_test_ids(self):
        self.assertEqual(ct.parse_test_id("Replication-7F3C9A2E"), "replication-7f3c9a2e")
        for text in ("ab", "-abc", "a" * 81, "mini test", "тест-1", "mini_test"):
            with self.subTest(text), self.assertRaises(ValueError):
                ct.parse_test_id(text)
        self.assertEqual(len(ct.parse_test_id("a" * 80)), 80)

    def test_new_ids(self):
        id1, id2 = ct.new_id("Replication and Partitioning"), ct.new_id("Replication and Partitioning")
        self.assertRegex(id1, r"^replication-and-partitioning-[0-9a-f]{8}$")
        self.assertNotEqual(id1, id2)
        self.assertRegex(ct.new_id("Репликация и щадене"), r"^replikatsiya-i-shtadene-[0-9a-f]{8}$")
        self.assertRegex(ct.new_id("Café: naïve façade!"), r"^cafe-naive-facade-[0-9a-f]{8}$")
        self.assertRegex(ct.new_id("日本語"), r"^test-[0-9a-f]{8}$")
        long = ct.new_id("word " * 40)
        self.assertLessEqual(len(long), 80)
        self.assertEqual(ct.parse_test_id(long), long)

    def test_attempt_ids(self):
        self.assertEqual(ct.attempt_id(datetime(2026, 12, 8, 15, 2, 11, 500, tzinfo=timezone(timedelta(hours=2)))),
                         "2026-12-08T13:02:11Z")
        self.assertEqual(ct.parse_attempt_id("2026-12-08T13:02:11Z"), "2026-12-08T13:02:11Z")
        for text in ("2026-12-08 13:02:11Z", "2026-12-08T13:02Z", "2026-12-32T13:02:11Z", "2026-12-08T13:02:11+00:00"):
            with self.subTest(text), self.assertRaises(ValueError):
                ct.parse_attempt_id(text)

    def test_numbers(self):
        for text, value in (("2", 2), ("1.5", Decimal("1.5")), ("-0.5", Decimal("-0.5")), ("1,25", Decimal("1.25")),
                            ("−1", -1), ("0.10", Decimal("0.1"))):
            with self.subTest(text):
                self.assertEqual(ct.parse_number(text), value)
        for text in ("two", "1.125", "+1", ".5", "1e3", ""):
            with self.subTest(text), self.assertRaises(ValueError):
                ct.parse_number(text)
        self.assertEqual([ct.format_number(Decimal(t)) for t in ("2.00", "1.50", "-0.5", "100", "-0", "0.05")],
                         ["2", "1.5", "-0.5", "100", "0", "0.05"])

    def test_letters(self):
        for text, letters in (("b", ("b",)), ("a, c", ("a", "c")), ("A,C", ("a", "c")), ("none", ()), ("None", ())):
            with self.subTest(text):
                self.assertEqual(ct.parse_letters(text), letters)
        for text in ("a and c", "a c", "ac", "a,", "1", "aa"):
            with self.subTest(text), self.assertRaises(ValueError):
                ct.parse_letters(text)

    def test_languages(self):
        for text, tag in (("en", "en"), ("bg_BG", "bg-BG"), ("EN-gb", "en-GB"), ("zh-hant-tw", "zh-Hant-TW")):
            with self.subTest(text):
                self.assertEqual(ct.parse_language(text), tag)
        for text in ("English", "e", "en GB"):
            with self.subTest(text), self.assertRaises(ValueError):
                ct.parse_language(text)

    def test_chapters(self):
        self.assertEqual(ct.parse_chapters("5 Replication; 6 Partitioning;Indexes ; 7.2"),
                         [ct.Chapter("5", "Replication"), ct.Chapter("6", "Partitioning"), ct.Chapter(None, "Indexes"),
                          ct.Chapter("7.2", None)])
        for text, where in (("5;; 6", "between two “;”"), ("; 6", "before the first “;”"), ("5;", "after the last “;”")):
            with self.subTest(text), self.assertRaisesRegex(ValueError, where):
                ct.parse_chapters(text)
        t = ct.parse(mini_test({4: "Test ID: mini-test\nChapters: 05 Replication; 6 Partitioning",
                                  9: "Type: single\nChapter: replication"}))
        self.assertEqual(t.questions[0].chapter, "replication")
        ct.parse(mini_test({4: "Test ID: mini-test\nChapters: 05 Replication", 9: "Type: single\nChapter: 5"}))

    def test_time_brackets(self):
        self.assertEqual([ct.bracket(s, 300) for s in (0, 239, 240, 300, 301)], ["green", "green", "yellow", "yellow", "red"])
        self.assertEqual([ct.bracket(s, 300, 100) for s in (99, 100)], ["green", "yellow"])
        self.assertEqual(ct.bracket(5000, None), "none")
        self.assertEqual(ct.default_yellow(75), 60)
        self.assertEqual(ct.default_yellow(7), 6, "80% of 7 s, rounded")


class ScoringTest(unittest.TestCase):
    """The format doc's scoring tables."""

    def score(self, rule, points, correct, chosen):
        return ct.parse_choice_scoring(rule).score(Decimal(points), tuple(correct), tuple(chosen))

    def test_the_default_rule(self):
        rule = "right 2, wrong -1, floor -1"
        self.assertEqual(ct.parse_choice_scoring(rule), ct.DEFAULT_SCORING)
        self.assertEqual(str(ct.DEFAULT_SCORING), rule)
        for points, correct, chosen, score in (
                (2, "ac", "ac", "2"), (2, "ac", "a", "1"), (2, "ac", "acd", "1.5"), (2, "ac", "abcd", "1"),
                (2, "ac", "ab", "0.5"), (2, "ac", "", "0"), (2, "ac", "b", "-0.5"), (2, "ac", "bd", "-1"),
                (2, "a", "bcdef", "-2"), (2, "abc", "ab", "1.33"), (1, "b", "b", "1"), (1, "b", "a", "-0.5"),
                (1, "b", "", "0")):
            with self.subTest(correct=correct, chosen=chosen):
                self.assertEqual(self.score(rule, points, correct, chosen), Decimal(score))

    def test_other_rules(self):
        self.assertEqual(self.score("right 2, wrong -1, floor none", 2, "a", "bcdef"), -5)
        self.assertEqual(self.score("right 2, wrong -1, floor 0", 1, "b", "a"), 0)
        self.assertEqual(self.score("right 1, wrong -1, floor 0", 1, "b", "a"), 0)
        self.assertEqual(self.score("right 1, wrong -1, floor 0", 2, "ac", "abc"), 1)
        self.assertEqual(self.score("right 1, wrong 0, floor 0", 2, "ac", "abcd"), 2)

    def test_halves_are_rounded_away_from_zero(self):
        self.assertEqual(self.score("right 2, wrong -1, floor -1", "0.25", "b", "b") / 2, Decimal("0.125"))
        self.assertEqual(self.score("right 2, wrong -1, floor -1", "0.25", "ab", "a"), Decimal("0.13"))
        self.assertEqual(self.score("right 2, wrong -1, floor -1", "0.25", "b", "a"), Decimal("-0.13"))
        self.assertEqual(self.score("right 1, wrong -1, floor none", "0.05", "abcd", "abc"), Decimal("0.04"))
        self.assertEqual(ct.round_half_away(Decimal("2.675")), Decimal("2.68"), "decimal, not binary floating point")
        self.assertEqual(ct.percent(Decimal(6), Decimal(7)), Decimal("85.7"))
        self.assertEqual(ct.percent(Decimal(1), Decimal(16)), Decimal("6.3"))

    def test_rule_texts(self):
        self.assertEqual(str(ct.ChoiceScoring(Decimal("1.5"), Decimal(0), None)), "right 1.5, wrong 0, floor none")
        for text in ("right 2, wrong -1", "right 2, wrong -1, floor -1, bonus 1", "right two, wrong -1, floor -1",
                     "right 0, wrong -1, floor -1", "right 2, wrong 1, floor -1", "right 2, wrong -1, floor 1"):
            with self.subTest(text), self.assertRaises(ValueError):
                ct.parse_choice_scoring(text)


class CommandLineTest(unittest.TestCase):
    """ntest.py, as the skills run it (python3 -m notterizmus.custom_test_txt in the app)."""

    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.folder)

    def run_main(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            try:
                status = ct.main([str(a) for a in args])
            except SystemExit as e:
                status = e.code
        return status, out.getvalue(), err.getvalue()

    def copy(self, name, text=None):
        path = self.folder / name
        path.write_bytes(golden(name) if text is None else text.encode())
        return path

    def test_check(self):
        for name, said in (
                ("replication.test.txt", "OK: test, 4 questions (2 single, 1 multiple, 1 open), 12 points, target 15 min"),
                ("mini.test.txt", "OK: test, 3 questions (1 single, 1 multiple, 1 open), 7 points, target 5 min"),
                ("replication.answers.txt", "OK: answers, 4 questions (2 single, 1 multiple, 1 open), 12 points, "
                                            "21 min 40 s against a 15 min target (red), choices 1.5 / 4"),
                ("replication.results.txt", "OK: results, 4 questions, 7.1 / 12 (59.2%)")):
            with self.subTest(name):
                self.assertEqual(self.run_main("check", FIXTURES / name), (0, said + "\n", ""))

    def test_check_finds_an_error(self):
        case = EXPECTED["cases"][-1]
        self.assertEqual(self.run_main("check", INVALID / "test-no-correct.txt"),
                         (1, "", "Line 7, question 1: an a/b/c/d question needs “Correct:”, its right option\n"))
        self.assertEqual(self.run_main("check", INVALID / case["file"], "--against", FIXTURES / case["against"]),
                         (1, "", case["message"] + "\n"))

    def test_check_against(self):
        self.assertEqual(self.run_main("check", FIXTURES / "replication.results.txt", "--against",
                                       FIXTURES / "replication.answers.txt"),
                         (0, "OK: results, 4 questions, 7.1 / 12 (59.2%), and they fit the answers\n", ""))
        status, out, err = self.run_main("check", FIXTURES / "mini.results.txt", "--against",
                                         INVALID / "answers-no-score.txt")
        self.assertEqual((status, out), (1, ""))
        self.assertEqual(err, "The answers file has an error: Line 15, question 1: an a/b/c/d question needs a “Score:”\n")

    def test_bad_arguments(self):
        for args in ((), ("check",), ("frobnicate", "x"), ("check", self.folder / "missing.txt"),
                     ("check", FIXTURES / "mini.test.txt", "--against", FIXTURES / "mini.answers.txt"),
                     ("check", FIXTURES / "mini.results.txt", "--against", FIXTURES / "mini.test.txt"),
                     ("score", FIXTURES / "mini.test.txt"), ("template", FIXTURES / "mini.results.txt"),
                     ("finalize", FIXTURES / "mini.answers.txt"), ("stats", FIXTURES / "mini.results.txt")):
            with self.subTest(args):
                status, out, err = self.run_main(*args)
                self.assertEqual((status, out), (2, ""))
                self.assertTrue(err)

    def test_score(self):
        status, out, err = self.run_main("score", FIXTURES / "replication.answers.txt")
        self.assertEqual((status, err), (0, ""))
        self.assertEqual(out, "By the rule “right 2, wrong -1, floor -1”:\n"
                              "Question 1, single: chose b, the answer is b: 1 / 1\n"
                              "Question 2, single: chose a, the answer is b: -0.5 / 1\n"
                              "Question 3, multiple: chose b, the answer is b, c: 1 / 2\n"
                              "Question 4, open: for the rater, out of 8\n"
                              "Choice score: 1.5 / 4\n")

    def test_score_of_an_open_question(self):
        """score POINTS FRACTION, which a run from the app uses in place of python3 -c (R38, S2)."""
        for args, said in ((("8", "0.7"), "5.6"), (("1", "0.85"), "0.85"), (("3", "0.73"), "2.25"),
                           (("4", "0.025"), "0.2"), (("8", "1"), "8"), (("2", "0"), "0"), (("1", "0,65"), "0.65")):
            with self.subTest(args):
                self.assertEqual(self.run_main("score", *args), (0, said + "\n", ""))
        for args in (("8", "1.2"), ("0", "0.5"), ("x", "0.5"), ("8", "y"), ("1", "2", "3")):
            with self.subTest(args):
                status, out, err = self.run_main("score", *args)
                self.assertEqual((status, out), (2, ""))
                self.assertIn("score", err)

    def test_template_then_finalize_then_check_against(self):
        answers = FIXTURES / "replication.answers.txt"
        status, out, err = self.run_main("template", answers)
        self.assertEqual((status, err), (0, ""))
        self.assertEqual(out, "Replication and Partitioning (results)\n" + "=" * 60 + "\n"
                              "Format: notterizmus-results/1\nTest ID: replication-and-partitioning-7f3c9a2e\n"
                              "Attempt ID: 2026-12-08T13:02:11Z\nTotal score: ? / 12\n\nSummary:\n\n"
                              "Question 1\n" + "-" * 60 + "\nScore: 1 / 1\n\n"
                              "Question 2\n" + "-" * 60 + "\nScore: -0.5 / 1\nFeedback:\n\n"
                              "Question 3\n" + "-" * 60 + "\nScore: 1 / 2\nFeedback:\n\n"
                              "Question 4\n" + "-" * 60 + "\nScore: ? / 8\nFeedback:\n")
        results = self.copy("results.txt", out)
        status, _out, err = self.run_main("check", results)
        self.assertEqual((status, err), (1, "Line 8: “Summary:” has no text: write it, or remove the label\n"))
        filled = golden("replication.results.txt").decode().replace("Total score: 7.1 / 12 (59.2%)", "Total score: ? / 12")
        results.write_text(filled.replace("Score: 5.6 / 8", "Score: ? / 8"), encoding="utf-8")
        self.assertEqual(self.run_main("finalize", results)[0], 1, "a question still to score")
        results.write_text(filled, encoding="utf-8")
        self.assertEqual(self.run_main("finalize", results), (0, "Total score: 7.1 / 12 (59.2%)\n", ""))
        self.assertEqual(results.read_bytes(), golden("replication.results.txt"))
        self.assertEqual(self.run_main("check", results, "--against", answers)[0], 0)

    def test_a_template_of_choice_questions_only_has_its_total(self):
        answers = golden("mini.answers.txt").decode()
        answers = answers[:answers.index("\nQuestion 3")] + "\n"
        status, out, _err = self.run_main("template", self.copy("mini.answers.txt", answers))
        self.assertEqual(status, 0)
        self.assertIn("\nTotal score: 2 / 3 (66.7%)\n", out)

    def test_new_id(self):
        status, out, err = self.run_main("new-id", "Mini Test")
        self.assertEqual((status, err), (0, ""))
        self.assertRegex(out, r"^mini-test-[0-9a-f]{8}\n$")

    def test_stats(self):
        status, out, err = self.run_main("stats", FIXTURES / "replication.test.txt")
        self.assertEqual((status, err), (0, ""))
        self.assertEqual(out, "Replication and Partitioning\n"
                              "4 questions: 2 single, 1 multiple, 1 open\n"
                              "12 points: 2 single, 2 multiple, 8 open\n"
                              "Suggested times: 14 min 30 s, 97% of the target, 15 min\n"
                              "Right letters of the single questions: a 0, b 2, c 0, d 0\n"
                              "Right letters of the multiple questions: a 0, b 1, c 1, d 0\n")

    def test_it_runs_as_a_module_and_as_a_copy_on_its_own(self):
        run = subprocess.run([sys.executable, "-m", "notterizmus.custom_test_txt", "check",
                              str(FIXTURES / "mini.answers.txt")], cwd=ROOT, capture_output=True, text=True, timeout=60)
        self.assertEqual((run.returncode, run.stderr), (0, ""))
        copy = self.folder / "ntest.py"
        shutil.copy(ROOT / "notterizmus" / "custom_test_txt.py", copy)
        run = subprocess.run([sys.executable, "-I", str(copy), "check", str(INVALID / "empty.txt")],
                             cwd=self.folder, capture_output=True, text=True, timeout=60,
                             env={k: v for k, v in os.environ.items() if k != "PYTHONPATH"})
        self.assertEqual((run.returncode, run.stdout, run.stderr), (1, "", "The file is empty\n"))
        self.assertIn("usage: ntest.py", subprocess.run([sys.executable, "-I", str(copy)], capture_output=True,
                                                        text=True, timeout=60).stderr)


if __name__ == "__main__":
    unittest.main()
