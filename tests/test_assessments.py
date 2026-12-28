"""Imported assessment reports and practice attempts, as files in the notes folder."""
from __future__ import annotations

import errno
import json
import os
import tempfile
import time
import unittest
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from unittest import mock

from notterizmus import assessments as store, custom_test_txt as ct, library
from notterizmus.assessment_txt import PARSER_VERSION, Points, Report, ReportError, parse
from notterizmus.assessments import Answer, Attempt, Link

FIXTURES = Path(__file__).resolve().parent / "fixtures"
GRADED = (FIXTURES / "assessment_design_a_rate_limiter.txt").read_bytes()
UNGRADED = (FIXTURES / "assessment_design_a_rate_limiter_ungraded.txt").read_bytes()
NOW = datetime(2026, 11, 25, 12, 0, 0, tzinfo=timezone.utc)
FOLDER = "design_a_rate_limiter_2026-11-23T19-05-51"
PRACTICE_ANSWERS = (FIXTURES / "practice_design_a_rate_limiter_answers.txt").read_bytes()
PRACTICE_RESULTS = (FIXTURES / "practice_design_a_rate_limiter_results.txt").read_bytes()
TZ = timezone(timedelta(hours=2))


def at(hour, minute):
    return datetime(2026, 12, 18, hour, minute, tzinfo=TZ).isoformat()


# The practice attempt the golden files are of (R38): answered, revealed after writing,
# changed after its Reveal, revealed but blank, and 15 not practised.
PRACTICE = {"format": "notterizmus-attempt/1", "started": at(10, 5), "finished": at(10, 40), "answers": {
    "1": {"text": "A rate limiter caps how many requests a client can send in a window of time, to "
                  "protect the service from overload and abuse.", "revealed": False, "edited": at(10, 10)},
    "2": {"text": "On the client, on the server, or in a middleware such as an API gateway.\n\n"
                  "The client can't be trusted, so the server side or a gateway is usual.",
          "revealed": True, "edited": at(10, 20), "revealed_at": at(10, 20)},
    "3": {"text": "Token bucket: tokens refill at a fixed rate up to the bucket's size; each request "
                  "takes one, and a request with none left is dropped.",
          "revealed": True, "edited": at(10, 30), "revealed_at": at(10, 25)},
    "4": {"text": "", "revealed": True, "edited": at(10, 32), "revealed_at": at(10, 32)}}}
PRACTICE_FILE = "2026-12-18T08-40-00Z.json"


def report_text(title="Design a Thing", completed="24.11.2026 г., 10:00:00 ч."):
    return (f"{title} - Online Assessment\n{'=' * 60}\nCompleted: {completed}\nAttempt: 1 of 1\n\n"
            f"Question 1\n{'-' * 60}\nQ: Why?\n\nYour answer:\nBecause.\n\n").encode()


def disk_full(*_args):
    raise OSError(errno.ENOSPC, "No space left on device")


class StoreTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "Notterizmus" / ".assessments"

    def tearDown(self):
        self.tmp.cleanup()

    def add(self, data=GRADED, **kw):
        return store.import_report(self.root, data, source="report.txt", now=NOW, **kw)

    def entries(self, folder=None):
        return sorted(p.name for p in (folder or self.root).iterdir())

    def stored(self, a, name=store.REPORT_JSON):
        return json.loads((a.folder / name).read_text(encoding="utf-8"))

    def write(self, path, data):
        """Write as a sync tool does: a new file put in place, so a new inode."""
        tmp = path.with_name(".synced")
        tmp.write_text(json.dumps(data), encoding="utf-8")
        tmp.replace(path)


class ImportTest(StoreTest):
    def test_an_imported_report_keeps_its_file_byte_for_byte_and_what_was_read(self):
        a = self.add(chapter=Link("Book/03 Design a Rate Limiter.notz", "Book", 3, "Design a Rate Limiter"))
        self.assertEqual(self.entries(), [FOLDER])
        self.assertEqual(self.entries(a.folder), ["report.json", "report.txt"])
        self.assertEqual((a.folder / "report.txt").read_bytes(), GRADED)
        d = self.stored(a)
        self.assertEqual(d["format"], store.FORMAT)
        self.assertEqual(d["parser_version"], PARSER_VERSION)
        self.assertEqual(d["source"], "report.txt")
        self.assertEqual(datetime.fromisoformat(d["imported"]), NOW)
        self.assertEqual(d["chapter"], {"file": "Book/03 Design a Rate Limiter.notz", "book": "Book",
                                        "number": 3, "title": "Design a Rate Limiter"})
        self.assertEqual(d["report"], parse(GRADED).to_json())

    def test_a_listed_report_is_the_one_imported(self):
        a = self.add()
        (found,), broken = store.list_all(self.root)
        self.assertEqual(broken, [])
        self.assertEqual(found.id, FOLDER)
        self.assertEqual(found.report, parse(GRADED))
        self.assertEqual(found.report, a.report)
        self.assertEqual((found.attempts, found.has_draft), (0, False))

    def test_reports_are_listed_the_most_recently_completed_first(self):
        self.add(report_text("Older", "01.11.2026 г., 10:00:00 ч."))
        self.add(report_text("Newer", "20.11.2026 г., 10:00:00 ч."))
        self.add(report_text("Unknown date", "someday"))
        found, _broken = store.list_all(self.root)
        self.assertEqual([a.report.title for a in found], ["Newer", "Older", "Unknown date"])

    def test_folder_names(self):
        self.add(report_text("Design a Key-Value Store!"))
        self.add(report_text("Проектиране на чат"))
        self.add(report_text("???"))
        self.add(report_text("Without a time", "someday"))
        self.assertEqual(self.entries(), [
            "assessment_2026-11-24T10-00-00", "design_a_key_value_store_2026-11-24T10-00-00",
            f"without_a_time_{NOW.astimezone():%Y-%m-%dT%H-%M-%S}", "проектиране_на_чат_2026-11-24T10-00-00"])

    def test_reports_with_the_same_folder_name_get_their_own_folders(self):
        first = self.add(report_text("Design a Thing"))
        second = self.add(report_text("Design a thing?"))
        self.assertNotEqual(first.report.key, second.report.key)
        self.assertEqual(second.folder.name, first.folder.name + "-2")
        self.assertEqual(len(store.list_all(self.root)[0]), 2)

    def test_a_failed_import_leaves_nothing(self):
        with mock.patch("notterizmus.files.os.fsync", side_effect=disk_full):
            with self.assertRaises(OSError):
                self.add()
        self.assertEqual(self.entries(), [])

    def test_an_import_a_crash_stopped_is_never_listed_and_goes_after_an_hour(self):
        self.add()
        for name, age in ((".importing-old", store.STALE_IMPORT + 60), (".importing-new", 60)):
            stage = self.root / name
            stage.mkdir()
            (stage / "report.txt").write_bytes(GRADED)
            when = NOW.timestamp() - age
            os.utime(stage, (when, when))
        found, broken = store.list_all(self.root, now=NOW)
        self.assertEqual(([a.id for a in found], broken), ([FOLDER], []))
        self.assertEqual(self.entries(), [".importing-new", FOLDER])

    def test_reading_a_file_to_import(self):
        path = Path(self.tmp.name) / "download.txt"
        path.write_bytes(GRADED)
        data, report = store.read_import(path)
        self.assertEqual((data, report), (GRADED, parse(GRADED)))
        path.write_bytes(b"not a report\n")
        with self.assertRaises(ReportError):
            store.read_import(path)
        with self.assertRaises(OSError):
            store.read_import(Path(self.tmp.name) / "missing.txt")

    def test_a_huge_file_is_refused_without_reading_all_of_it(self):
        path = Path(self.tmp.name) / "huge.txt"
        with open(path, "wb") as f:
            f.truncate(200 * 1024 * 1024)
        with mock.patch("notterizmus.assessment_txt.parse", wraps=parse) as parsed:
            with self.assertRaisesRegex(ReportError, "larger than 5 MB"):
                store.read_import(path)
        self.assertEqual(len(parsed.call_args.args[0]), store.MAX_BYTES + 1)


class DuplicateTest(StoreTest):
    def test_a_report_downloaded_again_is_found_graded_or_not(self):
        self.add(UNGRADED)
        found, _broken = store.list_all(self.root)
        self.assertEqual(store.find_duplicate(found, parse(GRADED)).id, FOLDER)
        self.assertIsNone(store.find_duplicate(found, parse(report_text())))

    def test_replacing_an_ungraded_report_with_its_graded_one_keeps_the_practice(self):
        a = self.add(UNGRADED, chapter=Link("Book/03 X.notz", "Book", 3, "X"))
        store.finish(a, Attempt(answers={1: Answer("first try")}), now=NOW)
        store.write_draft(a, Attempt(answers={2: Answer("second try", revealed=True)}), now=NOW)
        new = store.replace_report(a, GRADED, source="graded.txt", now=NOW + timedelta(hours=1))
        self.assertTrue(new.report.graded)
        self.assertEqual(new.folder, a.folder)
        self.assertEqual((a.folder / "report.txt").read_bytes(), GRADED)
        again = store.load(a.folder)
        self.assertEqual(again.report, parse(GRADED))
        self.assertEqual((again.source, again.chapter), ("graded.txt", a.chapter))
        self.assertEqual(again.imported, NOW + timedelta(hours=1))
        self.assertEqual((again.attempts, again.has_draft), (1, True))
        self.assertEqual(store.read_draft(again).answer(2).text, "second try")
        self.assertEqual(len(store.list_all(self.root)[0]), 1)

    def test_only_the_same_report_can_replace_one(self):
        a = self.add()
        with self.assertRaisesRegex(ValueError, "isn't another download"):
            store.replace_report(a, report_text())
        self.assertEqual((a.folder / "report.txt").read_bytes(), GRADED)

    def test_a_failed_replace_leaves_the_report_as_it_was(self):
        a = self.add(UNGRADED)
        before = {name: (a.folder / name).read_bytes() for name in self.entries(a.folder)}
        with mock.patch("notterizmus.files.os.fsync", side_effect=disk_full):
            with self.assertRaises(OSError):
                store.replace_report(a, GRADED)
        self.assertEqual({name: (a.folder / name).read_bytes() for name in self.entries(a.folder)}, before)


class DraftTest(StoreTest):
    def test_there_is_no_draft_until_one_is_saved(self):
        a = self.add()
        draft = store.read_draft(a)
        self.assertEqual(draft, Attempt())
        self.assertTrue(draft.is_empty())
        self.assertFalse((a.folder / "draft.json").exists())

    def test_a_draft_is_read_as_it_was_saved(self):
        a = self.add()
        text = "Token bucket:\n    - refill rate\n\n    - bucket size ’quoted’\n"
        draft = Attempt(answers={2: Answer(text), 5: Answer(revealed=True), 7: Answer("   ")})
        self.assertIsNone(store.write_draft(a, draft, now=NOW))
        self.assertEqual(draft.started, NOW)
        again = store.read_draft(a)
        self.assertEqual(again.started, NOW)
        self.assertEqual(again.answers, {2: Answer(text), 5: Answer(revealed=True)}, "a blank answer isn't kept")
        self.assertEqual((again.drafted(), again.revealed()), ({2}, {5}))
        edited = NOW.astimezone().isoformat(timespec="seconds")
        self.assertEqual(self.stored(a, "draft.json")["answers"], {
            "2": {"text": text, "revealed": False, "edited": edited},
        "5": {"text": "", "revealed": True, "edited": edited, "revealed_at": edited}})
        self.assertTrue(store.load(a.folder).has_draft)

    def test_fields_this_version_does_not_know_are_kept(self):
        a = self.add()
        d = a.to_json()
        d["future"] = {"x": 1}
        d["chapter"] = {"file": "B/01 T.notz", "book": "B", "number": 1, "title": "T", "anchor": "n1"}
        self.write(a.folder / "report.json", d)
        self.write(a.folder / "draft.json", {"format": "notterizmus-attempt/2", "started": "2026-11-25T10:00:00+00:00",
                                             "timer": 300, "answers": {"1": {"text": "a", "revealed": False, "ink": "blue"}}})
        store.set_chapter(a, Link("B/02 U.notz", "B", 2, "U", extra={"anchor": "n1"}))
        draft = store.read_draft(a)
        draft.answers[1].text = "ab"
        store.write_draft(a, draft)
        d = self.stored(a)
        self.assertEqual((d["future"], d["chapter"]["anchor"], d["chapter"]["file"]), ({"x": 1}, "n1", "B/02 U.notz"))
        d = self.stored(a, "draft.json")
        d["answers"]["1"].pop("edited")  # (dated when it changed: R35e)
        self.assertEqual((d["format"], d["timer"], d["answers"]["1"]), (
            "notterizmus-attempt/2", 300, {"text": "ab", "revealed": False, "ink": "blue"}))

    def test_an_unreadable_draft_is_kept_aside_and_a_new_one_begins(self):
        a = self.add()
        (a.folder / "draft.json").write_text("{not json", encoding="utf-8")
        draft = store.read_draft(a, now=NOW)
        self.assertEqual(draft.answers, {})
        self.assertEqual(draft.set_aside.name, "draft-unreadable-2026-11-25T12-00-00Z.json")
        self.assertEqual(draft.set_aside.read_text(encoding="utf-8"), "{not json")
        store.write_draft(a, draft)
        self.assertTrue(draft.set_aside.exists())

    def test_a_failed_save_leaves_the_draft_as_it_was(self):
        a = self.add()
        draft = Attempt(answers={1: Answer("saved")})
        store.write_draft(a, draft)
        before = (a.folder / "draft.json").read_bytes()
        draft.answers[1].text = "not saved"
        with mock.patch("notterizmus.files.os.fsync", side_effect=disk_full):
            with self.assertRaises(OSError):
                store.write_draft(a, draft)
        self.assertEqual((a.folder / "draft.json").read_bytes(), before)
        self.assertEqual(self.entries(a.folder), ["draft.json", "report.json", "report.txt"])

    def test_words(self):
        self.assertEqual([store.count_words(t) for t in ("", "  ", "one", "one two\n\n  three\tfour")], [0, 0, 1, 4])


class FinishTest(StoreTest):
    def test_a_finished_attempt_is_kept_and_the_next_one_starts_blank(self):
        a = self.add()
        draft = Attempt(answers={1: Answer("mine", revealed=True)})
        store.write_draft(a, draft, now=NOW - timedelta(minutes=30))
        path, kept = store.finish(a, draft, now=NOW)
        self.assertIsNone(kept)
        self.assertEqual(path, a.folder / "attempts" / "2026-11-25T12-00-00Z.json")
        self.assertFalse((a.folder / "draft.json").exists())
        self.assertEqual(store.read_draft(a), Attempt())
        done = store.read_attempt(path)
        self.assertEqual((done.started, done.finished), (NOW - timedelta(minutes=30), NOW))
        self.assertEqual(done.answers, {1: Answer("mine", revealed=True)})
        self.assertEqual((store.load(a.folder).attempts, store.load(a.folder).has_draft), (1, False))

    def test_attempts_are_listed_newest_first_by_name_only(self):
        a = self.add()
        for minutes in (0, 10, 5):
            store.finish(a, Attempt(answers={1: Answer(str(minutes))}), now=NOW + timedelta(minutes=minutes))
        (a.folder / "attempts" / "2026-11-25T13-00-00Z.json").write_text("{broken", encoding="utf-8")
        (a.folder / "attempts" / ".hidden.tmp").write_text("x", encoding="utf-8")
        (a.folder / "attempts" / "notes.txt").write_text("x", encoding="utf-8")
        listed = store.list_attempts(a)
        self.assertEqual([f.path.name for f in listed], [
            "2026-11-25T13-00-00Z.json", "2026-11-25T12-10-00Z.json", "2026-11-25T12-05-00Z.json",
            "2026-11-25T12-00-00Z.json"])
        self.assertEqual(listed[1].when, NOW + timedelta(minutes=10))
        with self.assertRaises(ValueError):
            store.read_attempt(listed[0].path)
        self.assertEqual(store.read_attempt(listed[1].path).answer(1).text, "10")

    def test_the_last_attempt_is_the_newest_you_finished_that_can_be_read(self):
        """For the question list's "Last time" line (R35b)."""
        a = self.add()
        self.assertIsNone(store.last_attempt(a))
        store.finish(a, Attempt(answers={1: Answer("older")}), now=NOW)
        store.finish(a, Attempt(answers={1: Answer("newer"), 2: Answer(revealed=True)}), now=NOW + timedelta(minutes=5))
        theirs = Attempt(answers={1: Answer("from the laptop")}, origin=store.ELSEWHERE, finished=NOW + timedelta(minutes=8))
        (a.folder / "attempts" / "2026-11-25T12-08-00Z.json").write_text(json.dumps(theirs.to_json()), encoding="utf-8")
        (a.folder / "attempts" / "2026-11-25T12-09-00Z.json").write_text("{broken", encoding="utf-8")
        last = store.last_attempt(a)
        self.assertEqual(last.answers, {1: Answer("newer"), 2: Answer(revealed=True)})
        self.assertEqual(last.finished, NOW + timedelta(minutes=5))

    def test_two_attempts_finished_in_the_same_second_are_both_kept(self):
        a = self.add()
        first, _ = store.finish(a, Attempt(answers={1: Answer("one")}), now=NOW)
        second, _ = store.finish(a, Attempt(answers={1: Answer("two")}), now=NOW)
        self.assertEqual((first.name, second.name), ("2026-11-25T12-00-00Z.json", "2026-11-25T12-00-01Z.json"))

    def test_a_finish_a_crash_stopped_is_completed_when_the_draft_is_next_read(self):
        a = self.add()
        draft = Attempt(answers={1: Answer("almost")})
        draft.finished = NOW
        store.write_draft(a, draft)  # finish() stopped here, before draft.json was moved
        self.assertEqual(store.read_draft(a), Attempt())
        (done,) = store.list_attempts(a)
        self.assertEqual(store.read_attempt(done.path).answer(1).text, "almost")
        self.assertFalse((a.folder / "draft.json").exists())

    def test_a_failed_finish_leaves_the_draft_unfinished(self):
        a = self.add()
        draft = Attempt(answers={1: Answer("mine")})
        store.write_draft(a, draft)
        with mock.patch("notterizmus.files.os.fsync", side_effect=disk_full):
            with self.assertRaises(OSError):
                store.finish(a, draft, now=NOW)
        self.assertIsNone(draft.finished)
        self.assertEqual(store.read_draft(a).answer(1).text, "mine")
        self.assertEqual(store.list_attempts(a), [])


class ConflictTest(StoreTest):
    """A draft another computer changed (through a sync tool) is merged with this one
    question by question (R35e)."""

    def theirs(self, a, answers):
        """draft.json as the other computer wrote it: {number: (text, revealed, edited)}."""
        self.write(a.folder / "draft.json", Attempt(started=NOW - timedelta(hours=2), answers={
            n: Answer(text, revealed, edited=edited) for n, (text, revealed, edited) in answers.items()}).to_json())

    def test_changed_answers_are_dated_when_saved_and_the_others_keep_their_date(self):
        a = self.add()
        mine = Attempt(answers={1: Answer("one"), 2: Answer("two")})
        store.write_draft(a, mine, now=NOW)
        mine.answers[2].text = "two, more"
        mine.answers[3] = Answer(revealed=True)
        store.write_draft(a, mine, now=NOW + timedelta(minutes=5))
        again = store.read_draft(a)
        self.assertEqual({n: x.edited for n, x in again.answers.items()},
                         {1: NOW, 2: NOW + timedelta(minutes=5), 3: NOW + timedelta(minutes=5)})

    def test_drafts_from_two_computers_are_merged_question_by_question(self):
        """Each question takes the answer of the side that changed it; one both changed
        takes the newer edit, and the other answer is kept as an attempt."""
        a = self.add()
        base = {1: "q1", 2: "q2", 3: "q3", 4: "q4"}
        mine = Attempt(answers={n: Answer(t) for n, t in base.items()})
        store.write_draft(a, mine, now=NOW - timedelta(hours=1))
        early, late = NOW - timedelta(minutes=10), NOW - timedelta(minutes=5)
        self.theirs(a, {1: ("q1", False, NOW - timedelta(hours=1)),       # unchanged there
                        2: ("q2 from the laptop", False, early),           # changed only there
                        3: ("q3 from the laptop", False, late),            # changed on both, newer there
                        4: ("q4 from the laptop", False, early),           # changed on both, newer here
                        5: ("", True, early)})                             # revealed only there
        mine.answers[1].text = "q1 here"
        mine.answers[3].text = "q3 here"
        mine.answers[4].text = "q4 here"
        mine.answers[6] = Answer("q6 here")
        mine.answers[3].edited = mine.answers[4].edited = None
        kept = self.write_at(a, mine, {3: early, 4: late})

        merged = store.read_draft(a)
        self.assertEqual({n: (x.text, x.revealed) for n, x in merged.answers.items()}, {
            1: ("q1 here", False), 2: ("q2 from the laptop", False), 3: ("q3 from the laptop", False),
            4: ("q4 here", False), 5: ("", True), 6: ("q6 here", False)})
        self.assertEqual(sorted(mine.merged_in), [2, 3, 5], "the answers the page has to show")
        self.assertEqual(mine.answers, merged.answers)
        lost = store.read_attempt(kept)
        self.assertEqual((lost.origin, lost.finished), (store.MERGED, NOW))
        self.assertEqual({n: x.text for n, x in lost.answers.items()}, {3: "q3 here", 4: "q4 from the laptop"})
        self.assertIsNone(store.write_draft(a, mine, now=NOW), "once merged, the draft is ours again")
        self.assertEqual(len(store.list_attempts(a)), 1)
        self.assertIsNone(store.last_attempt(a), "set aside in a merge, not finished")

    def write_at(self, a, mine, edited):
        """write_draft at NOW, as if the answers in `edited` ({number: time}) had been saved
        here at that time (one write can date answers only now)."""
        real = store._date_changes

        def dated(attempt, now):
            real(attempt, now)
            for n, when in edited.items():
                attempt.answers[n].edited = when
        with mock.patch.object(store, "_date_changes", dated):
            return store.write_draft(a, mine, now=NOW)

    def test_an_answer_without_a_date_loses_to_a_dated_one(self):
        """Written before R35e, by an older version: the other side's dated edit wins."""
        a = self.add()
        mine = Attempt(answers={1: Answer("base")})
        store.write_draft(a, mine, now=NOW - timedelta(hours=1))
        self.theirs(a, {1: ("from the laptop", False, None)})
        mine.answers[1].text = "mine"
        kept = store.write_draft(a, mine, now=NOW)
        self.assertEqual(store.read_draft(a).answer(1).text, "mine")
        self.assertEqual(store.read_attempt(kept).answer(1).text, "from the laptop")

    def test_a_draft_another_computer_started_is_merged_in(self):
        a = self.add()
        mine = store.read_draft(a)
        self.theirs(a, {3: ("theirs", False, NOW - timedelta(minutes=1))})
        mine.answers[1] = Answer("mine")
        self.assertIsNone(store.write_draft(a, mine, now=NOW), "nothing lost: each changed its own question")
        self.assertEqual({n: x.text for n, x in store.read_draft(a).answers.items()}, {1: "mine", 3: "theirs"})

    def test_nothing_is_kept_when_the_other_draft_has_the_same_answers(self):
        a = self.add()
        mine = Attempt(answers={1: Answer("same")})
        store.write_draft(a, mine)
        self.write(a.folder / "draft.json", Attempt(answers={1: Answer("same")}, started=NOW).to_json())
        self.assertIsNone(store.write_draft(a, mine))
        self.assertEqual((mine.merged_in, store.list_attempts(a)), ({}, []))

    def test_an_answer_cleared_on_the_other_computer_is_cleared_here_and_kept(self):
        """It finished the attempt there and began another, say: this one's answer stays
        in the attempts, not lost."""
        a = self.add()
        mine = Attempt(answers={1: Answer("old"), 2: Answer("mine")})
        store.write_draft(a, mine, now=NOW - timedelta(hours=1))
        self.theirs(a, {2: ("mine", False, NOW - timedelta(hours=1))})
        kept = store.write_draft(a, mine, now=NOW)
        self.assertEqual({n: x.text for n, x in store.read_draft(a).answers.items() if x.text}, {2: "mine"})
        self.assertEqual(store.read_attempt(kept).answer(1).text, "old")

    def test_finishing_merges_first(self):
        a = self.add()
        mine = Attempt(answers={1: Answer("mine")})
        store.write_draft(a, mine, now=NOW - timedelta(hours=1))
        self.theirs(a, {1: ("mine", False, NOW - timedelta(hours=1)), 2: ("theirs", False, NOW - timedelta(minutes=1))})
        done, kept = store.finish(a, mine, now=NOW)
        self.assertIsNone(kept)
        self.assertEqual({n: x.text for n, x in store.read_attempt(done).answers.items()}, {1: "mine", 2: "theirs"})

    def test_an_unreadable_draft_from_another_computer_is_kept_aside(self):
        a = self.add()
        mine = Attempt(answers={1: Answer("mine")})
        store.write_draft(a, mine)
        (a.folder / "draft.json").write_text("{conflict", encoding="utf-8")
        self.assertIsNone(store.write_draft(a, mine, now=NOW))
        self.assertEqual(mine.set_aside.read_text(encoding="utf-8"), "{conflict")
        self.assertEqual(store.read_draft(a).answer(1).text, "mine")


class RevealTimeTest(StoreTest):
    """When an answer was revealed, to tell an answer changed after its Reveal (R38's P7)."""

    def test_a_reveal_is_dated_by_its_save_and_only_a_later_change_counts(self):
        a = self.add()
        draft = Attempt(answers={1: Answer("written first"), 2: Answer("typed before the Reveal")})
        store.write_draft(a, draft, now=NOW)
        draft.answers[1].revealed = True                      # revealed after writing it, to compare
        draft.answers[2].revealed = True
        draft.answers[2].text = "typed before the Reveal, saved with it"
        store.write_draft(a, draft, now=NOW + timedelta(minutes=1))
        again = store.read_draft(a)
        self.assertEqual({n: x.revealed_at for n, x in again.answers.items()},
                         {1: NOW + timedelta(minutes=1), 2: NOW + timedelta(minutes=1)})
        self.assertFalse(any(x.changed_after_reveal for x in again.answers.values()))

        again.answers[2].text = "changed after seeing the sample"
        store.write_draft(a, again, now=NOW + timedelta(minutes=3))
        again = store.read_draft(a)
        self.assertEqual((again.answer(1).changed_after_reveal, again.answer(2).changed_after_reveal), (False, True))
        self.assertEqual(again.answer(2).revealed_at, NOW + timedelta(minutes=1), "a Reveal keeps its date")

    def test_a_change_in_the_second_of_the_reveal_still_counts(self):
        a = self.add()
        draft = Attempt(answers={1: Answer("x", revealed=True)})
        store.write_draft(a, draft, now=NOW + timedelta(microseconds=100))
        draft.answers[1].text = "x, and more"
        store.write_draft(a, draft, now=NOW + timedelta(microseconds=900_000))
        again = store.read_draft(a)
        self.assertTrue(again.answer(1).changed_after_reveal)
        self.assertEqual(again.answer(1).edited, NOW + timedelta(seconds=1))

    def test_an_answer_an_older_version_revealed_is_marked_once_its_text_changes(self):
        a = self.add()
        edited = (NOW - timedelta(hours=1)).astimezone().isoformat(timespec="seconds")
        self.write(a.folder / "draft.json", {"format": "notterizmus-attempt/1", "started": "2026-11-25T09:00:00+00:00",
                                             "answers": {"1": {"text": "a", "revealed": True, "edited": edited},
                                                         "2": {"text": "", "revealed": True}}})
        draft = store.read_draft(a)
        self.assertEqual((draft.answer(1).revealed_at, draft.answer(1).changed_after_reveal), (None, False))
        draft.answers[1].text = "ab"
        draft.answers[2].text = "b"
        store.write_draft(a, draft, now=NOW)
        again = store.read_draft(a)
        self.assertEqual(again.answer(1).revealed_at, NOW - timedelta(hours=1), "its last edit before the change")
        self.assertEqual(again.answer(2).revealed_at, datetime(2026, 11, 25, 9, 0, tzinfo=timezone.utc),
                         "no edit date: the attempt's start")
        self.assertTrue(again.answer(1).changed_after_reveal and again.answer(2).changed_after_reveal)

    def test_finished_attempts_made_before_this_are_not_marked(self):
        a = self.add()
        attempts = a.folder / "attempts"
        attempts.mkdir()
        self.write(attempts / "2026-11-25T10-00-00Z.json", {
            "format": "notterizmus-attempt/1", "started": "2026-11-25T09:00:00+00:00",
            "finished": "2026-11-25T10:00:00+00:00",
            "answers": {"1": {"text": "a", "revealed": True, "edited": "2026-11-25T09:30:00+00:00"}}})
        self.assertFalse(store.last_attempt(a).answer(1).changed_after_reveal)

    def test_an_older_version_keeps_the_date_and_its_change_counts(self):
        """An older version keeps revealed_at among the fields it doesn't know, and dates
        its own change to the text: that change came after the Reveal."""
        a = self.add()
        draft = Attempt(answers={1: Answer("a", revealed=True)})
        store.write_draft(a, draft, now=NOW)
        d = self.stored(a, "draft.json")
        d["answers"]["1"].update(text="changed by an older version",
                                 edited=(NOW + timedelta(minutes=2)).isoformat(timespec="seconds"))
        self.write(a.folder / "draft.json", d)
        again = store.read_draft(a)
        self.assertEqual((again.answer(1).revealed_at, again.answer(1).extra), (NOW, {}))
        self.assertTrue(again.answer(1).changed_after_reveal)

    def test_a_merge_carries_the_reveal_date_with_its_answer(self):
        a = self.add()
        mine = Attempt(answers={1: Answer("one")})
        store.write_draft(a, mine, now=NOW - timedelta(hours=1))
        theirs = store.read_draft(a)
        theirs.answers[1].revealed = True
        store.write_draft(a, theirs, now=NOW - timedelta(minutes=30))     # the other computer revealed it
        theirs.answers[1].text = "one, changed after"
        store.write_draft(a, theirs, now=NOW - timedelta(minutes=20))
        mine.answers[2] = Answer("two")
        self.assertIsNone(store.write_draft(a, mine, now=NOW))
        self.assertEqual(sorted(mine.merged_in), [1])
        again = store.read_draft(a)
        self.assertEqual(again.answer(1).revealed_at, NOW - timedelta(minutes=30))
        self.assertTrue(again.answer(1).changed_after_reveal)


class PracticeFileTest(StoreTest):
    """A practice attempt as an answers file to rate, and its results kept (R38's P and K)."""

    def practised(self, attempts=((PRACTICE_FILE, PRACTICE),), **kw):
        a = self.add(chapter=Link("Book/03 Design a Rate Limiter.notz", "System Design Interview", 3,
                                  "Design a Rate Limiter"), **kw)
        (a.folder / "attempts").mkdir()
        for name, d in attempts:
            self.write(a.folder / "attempts" / name, d)
        return a

    def doc(self, a, practice):
        return store.answers_doc(a, practice, exported=datetime(2026, 12, 18, 10, 41, 7, tzinfo=TZ),
                                 app="Notterizmus 1.14.0", language="en", tz=TZ)

    def test_the_answers_file_is_written_byte_for_byte(self):
        a = self.practised()
        [practice] = store.practice_attempts(a)
        self.assertEqual(ct.write(self.doc(a, practice)).encode(), PRACTICE_ANSWERS)
        doc = ct.parse(PRACTICE_ANSWERS)
        self.assertEqual([q.number for q in doc.questions if q.revealed], [3], "changed after its Reveal (P7)")
        self.assertEqual([q.number for q in doc.questions if q.answer], [1, 2, 3])
        self.assertEqual(doc.assessment, "Design a Rate Limiter, completed 2026-11-23 19:05:51")
        self.assertEqual(ct.write(doc).encode(), PRACTICE_ANSWERS, "read and written back alike")

    def test_test_ids(self):
        a = self.practised()
        self.assertEqual(store.test_id(a), "topcoding-design-a-rate-limiter-0b400717")
        bulgarian = self.add(report_text("Проектиране на ограничител на заявки"))
        self.assertRegex(store.test_id(bulgarian), r"^topcoding-[0-9a-f]{8}$")
        long = self.add(report_text("Design " + "a very long title " * 12))
        self.assertIn(len(store.test_id(long)), (79, 80), "cut to 80, without a “-” at the cut")
        self.assertRegex(store.test_id(long), r"^topcoding-design-a-very-long-title-.*[a-z]-[0-9a-f]{8}$")
        for t in (a, bulgarian, long):
            self.assertEqual(ct.parse_test_id(store.test_id(t)), store.test_id(t))
        again = store.replace_report(a, UNGRADED)
        self.assertEqual(store.test_id(again), store.test_id(a), "Replace keeps the folder, so the ID")

    def test_attempt_ids_and_numbers_count_only_your_finished_attempts(self):
        same = dict(PRACTICE, finished=at(11, 0))
        merged = dict(PRACTICE, origin=store.MERGED, finished=at(10, 50))
        a = self.practised(((PRACTICE_FILE, PRACTICE), ("2026-12-18T08-50-00Z.json", merged),
                            ("2026-12-18T09-00-00Z.json", same), ("2026-12-18T09-10-00Z.json", {"broken": 1})))
        practices = store.practice_attempts(a)
        self.assertEqual([(p.path.name, p.number, p.attempt_id) for p in practices], [
            ("2026-12-18T09-00-00Z.json", 2, "2026-12-18T08:05:01Z"),
            (PRACTICE_FILE, 1, "2026-12-18T08:05:00Z")], "newest first; a second more for the same start")

    def test_a_question_without_a_sample_answer_cant_be_rated(self):
        a = self.add(report_text())
        (a.folder / "attempts").mkdir()
        self.write(a.folder / "attempts" / PRACTICE_FILE, PRACTICE)
        [practice] = store.practice_attempts(a)
        with self.assertRaises(store.NoSample) as cm:
            self.doc(a, practice)
        self.assertEqual(cm.exception.number, 1)

    def test_the_attempt_score_leaves_out_blank_answers_and_ones_changed_after_their_reveal(self):
        a = self.practised()
        [practice] = store.practice_attempts(a)
        score = store.practice_score(practice.attempt, ct.parse(PRACTICE_RESULTS))
        self.assertEqual((score.got, score.counted, score.questions, score.changed), (Decimal("1.55"), 2, 19, (3,)))
        self.assertEqual(str(score), "1.55 / 2 (77.5%) on 2 of 19 questions")
        none = store.practice_score(Attempt(), ct.parse(PRACTICE_RESULTS))
        self.assertEqual((none.score, str(none)), (None, "no questions practised"))

    def test_results_are_found_checked_and_kept_in_the_assessments_folder(self):
        a = self.practised()
        found = store.find_results_practice(self.root, ct.parse(PRACTICE_RESULTS))
        self.assertEqual((found.assessment.folder, found.practice.path.name, found.earlier),
                         (a.folder, PRACTICE_FILE, None))
        store.store_results(found.assessment, found.practice, PRACTICE_RESULTS, ct.parse(PRACTICE_RESULTS),
                            source="results.txt", now=NOW)
        kept = a.folder / "results" / "2026-12-18T08-40-00Z.txt"
        self.assertEqual(kept.read_bytes(), PRACTICE_RESULTS)
        self.assertEqual(json.loads(kept.with_suffix(".json").read_text(encoding="utf-8"))["source"], "results.txt")
        self.assertEqual(store.read_results(a, found.practice).doc, ct.parse(PRACTICE_RESULTS))

        again = store.find_results_practice(self.root, ct.parse(PRACTICE_RESULTS))
        self.assertEqual(str(again.earlier), "1.55 / 2 (77.5%) on 2 of 19 questions", "rated already: Replace")
        store.store_results(a, again.practice, PRACTICE_RESULTS, ct.parse(PRACTICE_RESULTS), now=NOW + timedelta(hours=1))
        self.assertEqual(self.entries(a.folder / "results" / "earlier"), [
            "2026-12-18T08-40-00Z replaced 2026-11-25T13-00-00Z.json", "2026-12-18T08-40-00Z replaced 2026-11-25T13-00-00Z.txt"])
        self.assertEqual(store.load(a.folder).attempts, 1, "an older version ignores results/")

    def test_results_that_dont_fit_or_whose_attempt_is_gone_are_refused(self):
        self.addCleanup(time.tzset)  # runs last, once the patch has put TZ back
        zone = mock.patch.dict(os.environ, TZ="Europe/Sofia")  # the message gives local time; Launchpad builds in UTC
        zone.start()
        self.addCleanup(zone.stop)
        time.tzset()
        self.practised()
        text = PRACTICE_RESULTS.decode()
        with self.assertRaises(ct.TestFileError) as cm:
            store.find_results_practice(self.root, ct.parse(text.replace("Score: 0.85 / 1", "Score: 0.85 / 2", 1)
                                                            .replace("2.45 / 19 (12.9%)", "2.45 / 20 (12.3%)").encode()))
        self.assertEqual(cm.exception.question, 1)
        with self.assertRaises(store.Gone) as cm:
            store.find_results_practice(self.root, ct.parse(text.replace("08:05:00Z", "08:06:00Z").encode()))
        self.assertIn("a practice attempt at “Design a Rate Limiter” started 18 Dec, 10:06, which isn't there",
                      str(cm.exception))
        other = text.replace("0b400717", "00000000").encode()
        self.assertIsNone(store.find_results_practice(self.root, ct.parse(other)), "no assessment has that ID")


class RecoveryTest(StoreTest):
    def test_a_replace_a_crash_stopped_is_completed_when_the_report_is_next_read(self):
        a = self.add(UNGRADED)
        (a.folder / "report.txt").write_bytes(GRADED)  # Replace stopped before report.json
        again = store.load(a.folder)
        self.assertTrue(again.report.graded)
        self.assertEqual(self.stored(a)["report"], parse(GRADED).to_json())

    def test_a_report_an_older_parser_read_is_read_again(self):
        a = self.add()
        d = self.stored(a)
        d["parser_version"], d["report"]["title"] = PARSER_VERSION - 1, "As an older version read it"
        self.write(a.folder / "report.json", d)
        self.assertEqual(store.load(a.folder).report.title, "Design a Rate Limiter")
        self.assertEqual(self.stored(a)["parser_version"], PARSER_VERSION)

    def test_a_report_a_newer_parser_read_is_kept_as_it_read_it(self):
        a = self.add()
        d = self.stored(a)
        d["parser_version"], d["report"]["title"] = PARSER_VERSION + 1, "As a newer version read it"
        self.write(a.folder / "report.json", d)
        self.assertEqual(store.load(a.folder).report.title, "As a newer version read it")

    def test_an_unreadable_report_json_is_rebuilt_from_the_report(self):
        a = self.add(chapter=Link("B/01 T.notz"))
        (a.folder / "report.json").write_text("{", encoding="utf-8")
        again = store.load(a.folder)
        self.assertEqual((again.report, again.chapter), (parse(GRADED), None))
        self.assertEqual(self.stored(a)["report"], parse(GRADED).to_json())

    def test_without_report_txt_report_json_is_enough(self):
        a = self.add()
        (a.folder / "report.txt").unlink()
        self.assertEqual(store.load(a.folder).report, parse(GRADED))

    def test_a_folder_that_is_not_an_assessment_is_listed_apart_with_the_reason(self):
        self.add()
        junk = self.root / "junk"
        junk.mkdir()
        (junk / "report.json").write_text("[]", encoding="utf-8")
        (junk / "report.txt").write_text("hello\n", encoding="utf-8")
        (self.root / "stray.txt").write_text("x", encoding="utf-8")
        found, broken = store.list_all(self.root)
        self.assertEqual([a.id for a in found], [FOLDER])
        ((folder, reason),) = broken
        self.assertEqual(folder, junk)
        self.assertIn("doesn't look like a TopCoding assessment report", reason)

    def test_no_folder_no_assessments(self):
        self.assertEqual(store.list_all(self.root), ([], []))


class ChapterTest(StoreTest):
    def setUp(self):
        super().setUp()
        self.notes = self.root.parent

    def books(self, layout):
        for book, chapters in layout.items():
            (self.notes / book).mkdir(parents=True, exist_ok=True)
            for name in chapters:
                (self.notes / book / f"{name}.notz").write_text("{}", encoding="utf-8")
        return library.scan(self.notes)

    def chapter(self, book, name):
        return self.notes / book / f"{name}.notz"

    def test_a_link_to_a_chapter(self):
        self.assertEqual(store.link_for(self.chapter("Test Book 1", "03 Design a Rate Limiter"), self.notes),
                         Link("Test Book 1/03 Design a Rate Limiter.notz", "Test Book 1", 3, "Design a Rate Limiter"))

    def test_the_chapter_most_like_the_title_is_suggested(self):
        books = self.books({"Test Book 1": [
            "03 Design a Rate Limiter", "06 Design a Key-Value store", "08 Design A URL Shortner",
            "09 Design a web cralwer", "10 Design a notification system", "12 Design A Chat System"],
            "Other": ["01 URL shortening"]})
        expect = {"Design a Rate Limiter": "03 Design a Rate Limiter",
                  "Design a Key-value Store": "06 Design a Key-Value store",
                  "Design a URL Shortener": "08 Design A URL Shortner",
                  "Design a Web Crawler": "09 Design a web cralwer",
                  "Chat System": "12 Design A Chat System",
                  "Design YouTube": None, "Design a News Feed System": None, "": None}
        for title, name in expect.items():
            with self.subTest(title):
                found = store.suggest(title, books)
                self.assertEqual(found and found.path.stem, name)

    def test_a_link_finds_its_chapter_after_another_program_changed_it(self):
        self.books({"Book": ["03 Rate Limiter", "04 Other"], "Elsewhere": []})
        link = store.link_for(self.chapter("Book", "03 Rate Limiter"), self.notes)
        cases = [  # (what another program did to the chapter, where it is now)
            ("nothing", "Book/03 Rate Limiter"),
            ("renamed it", "Book/03 Limiting Rates"),
            ("renumbered it", "Book/07 Rate Limiter"),
            ("moved it to another book", "Elsewhere/01 Rate Limiter"),
            ("deleted it", None),
        ]
        current = self.chapter("Book", "03 Rate Limiter")
        for what, where in cases:
            with self.subTest(what):
                if where is None:
                    current.unlink()
                else:
                    target = self.notes / f"{where}.notz"
                    current.rename(target)
                    current = target
                ch = store.resolve(link, library.scan(self.notes), self.notes)
                self.assertEqual(ch and ch.path, None if where is None else current)

    def test_an_ambiguous_match_is_no_match(self):
        books = self.books({"Book": ["03 Same", "04 Same"], "Other": ["03 Same"]})
        gone = Link("Gone/03 Same.notz", "Gone", 3, "Same")
        self.assertIsNone(store.resolve(gone, books, self.notes))
        renamed = Link("Book/03 Old.notz", "Book", 3, "Old")
        self.assertEqual(store.resolve(renamed, books, self.notes).path.name, "03 Same.notz")

    def test_a_link_found_by_other_means_is_brought_up_to_date(self):
        self.books({"Book": ["03 Renamed"]})
        a = self.add(chapter=Link("Book/03 Before.notz", "Book", 3, "Before"))
        ((again, ch),) = store.resolve_links([a], library.scan(self.notes), self.notes)
        self.assertEqual(ch.path, self.chapter("Book", "03 Renamed"))
        self.assertEqual(again.chapter.file, "Book/03 Renamed.notz")
        self.assertEqual(store.load(a.folder).chapter.file, "Book/03 Renamed.notz")

    def test_links_follow_chapters_the_app_renamed_moved_or_swapped(self):
        self.books({"Book": ["01 One", "02 Two", "03 Three"]})
        one, two, three = (self.add(report_text(t), chapter=store.link_for(self.chapter("Book", n), self.notes))
                           for t, n in (("A", "01 One"), ("B", "02 Two"), ("C", "03 Three")))
        moved = {self.chapter("Book", "01 One"): self.chapter("Book", "02 One"),
                 self.chapter("Book", "02 Two"): self.chapter("Book", "01 Two"),
                 self.chapter("Book", "03 Three"): self.chapter("New Book", "01 Three")}
        changed = store.follow_moves(self.root, moved, self.notes)
        self.assertEqual(len(changed), 3)
        self.assertEqual([store.load(a.folder).chapter for a in (one, two, three)], [
            Link("Book/02 One.notz", "Book", 2, "One"), Link("Book/01 Two.notz", "Book", 1, "Two"),
            Link("New Book/01 Three.notz", "New Book", 1, "Three")])
        self.assertEqual(store.follow_moves(self.root, {self.chapter("Book", "09 X"): self.chapter("Book", "10 X")},
                                            self.notes), [])


class ResultCategoryTest(unittest.TestCase):
    """A question's score in TopCoding's colors, as its report page gives them (read from
    report 24 on 2026-11-26): 0.8 and up good, 0.5 and up partial, below that poor, which
    includes an unanswered question (scored 0); an ungraded question has none."""

    def category(self, got, out_of="1"):
        return store.result_category(Points(got, out_of))

    def check(self, cases):
        for got, out_of, expected in cases:
            with self.subTest(score=f"{got} / {out_of}"):
                self.assertEqual(self.category(got, out_of), expected)

    def test_a_score_on_a_boundary_takes_the_better_color(self):
        self.check([("0.8", "1", store.GOOD), ("0.80", "1", store.GOOD), ("0.5", "1", store.PARTIAL),
                    ("0.50", "1", store.PARTIAL)])

    def test_a_score_just_below_a_boundary_takes_the_lower_one(self):
        self.check([("0.79", "1", store.PARTIAL), ("0.7999", "1", store.PARTIAL), ("0.49", "1", store.POOR),
                    ("0.4999", "1", store.POOR)])

    def test_whole_and_fractional_scores(self):
        self.check([("1", "1", store.GOOD), ("1.0", "1", store.GOOD), ("0.95", "1", store.GOOD),
                    ("0.85", "1", store.GOOD), ("0.75", "1", store.PARTIAL), ("0.6", "1", store.PARTIAL),
                    ("0.25", "1", store.POOR), ("0.05", "1", store.POOR), ("0", "1", store.POOR),
                    ("0.00", "1", store.POOR)])

    def test_a_decimal_comma_and_scores_out_of_more_than_one(self):
        # 2.4 / 3 is 0.8 exactly, which binary floating point makes 0.7999999999999999
        self.check([("0,8", "1", store.GOOD), ("0,45", "1", store.POOR), ("1.6", "2", store.GOOD),
                    ("2.4", "3", store.GOOD), ("1.5", "3", store.PARTIAL), ("1.4", "3", store.POOR)])

    def test_an_ungraded_question_or_a_score_no_report_has_gets_no_color(self):
        self.assertIsNone(store.result_category(None))
        self.check([("1", "0", None), ("n/a", "1", None), ("", "1", None)])

    def test_an_unanswered_question_is_poor_once_graded_and_has_no_color_before(self):
        graded, ungraded = parse(GRADED).questions[7], parse(UNGRADED).questions[7]
        self.assertEqual((graded.number, graded.answer, str(graded.score)), (8, None, "0 / 1"))
        self.assertEqual(store.result_category(graded.score), store.POOR)
        self.assertEqual((ungraded.number, ungraded.answer, ungraded.score), (8, None, None))
        self.assertIsNone(store.result_category(ungraded.score))


class FinalCategoryTest(unittest.TestCase):
    """A report's final result in TopCoding's colors: by its percentage to one decimal, as
    the page shows it, 80 and up good, 65 and up partial, below that poor; none while it is
    ungraded (the page's blue)."""

    def check(self, cases):
        for got, out_of, percent, expected in cases:
            with self.subTest(result=f"{got} / {out_of} ({percent}%)"):
                report = Report("A Report", final_result=Points(got, out_of), final_percent=percent)
                self.assertEqual(store.final_category(report), expected)

    def test_the_files_percentage_on_and_just_below_each_boundary(self):
        self.check([("15.20", "19", "80.0", store.GOOD), ("15.18", "19", "79.9", store.PARTIAL),
                    ("12.35", "19", "65.0", store.PARTIAL), ("12.33", "19", "64.9", store.POOR),
                    ("19", "19", "100.0", store.GOOD), ("0", "19", "0.0", store.POOR), ("0,00", "19", "0,0", store.POOR)])

    def test_without_the_files_percentage_it_is_worked_out_and_rounded_as_the_page_does(self):
        # 15.195 / 19 is 79.97 %, which the page shows and colors as 80.0
        self.check([("15.195", "19", None, store.GOOD), ("15.19", "19", None, store.PARTIAL),
                    ("12.34", "19", None, store.POOR), ("13", "20", None, store.PARTIAL)])

    def test_the_fixtures_result_and_an_ungraded_report(self):
        self.assertEqual(store.final_category(parse(GRADED)), store.POOR)  # 7.10 / 19 (37.4%)
        self.assertIsNone(store.final_category(parse(UNGRADED)))
        self.check([("1", "0", None, None), ("7.10", "19", "n/a", None)])


if __name__ == "__main__":
    unittest.main()
