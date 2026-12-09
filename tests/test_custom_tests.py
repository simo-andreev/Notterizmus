"""Custom tests (R37) as files in the notes folder: importing, Replace with the earlier
versions kept, links to a book and its chapters, and telling the kinds of file apart."""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
import time
import unittest
from datetime import datetime, timezone
from pathlib import Path

from notterizmus import assessment_txt, assessments, custom_test_txt as ct, custom_tests as store, library, paths
from notterizmus.assessments import Link
from notterizmus.custom_tests import TestLink

FIXTURES = Path(__file__).resolve().parent / "fixtures"
GOLDEN = FIXTURES / "custom_tests"
TEST = (GOLDEN / "replication.test.txt").read_bytes()
MINI = (GOLDEN / "mini.test.txt").read_bytes()
NOW = datetime(2026, 12, 9, 12, 0, 0, tzinfo=timezone.utc)
FOLDER = "replication_and_partitioning_7f3c9a2e"
BOOK = "Designing Data-Intensive Applications"


def changed(data=TEST):
    """The same test (the same Test ID), changed: question 1 asks differently."""
    return data.replace(b"Which\nguarantee was missing?", b"Which\nguarantee did it lack?")


class StoreTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.notes = Path(tmp.name) / "Notterizmus"
        self.root = self.notes / ".custom-tests"

    def add(self, data=TEST, **kw):
        return store.import_test(self.root, data, source="Replication - test.txt", now=NOW, **kw)

    def stored(self, t):
        return json.loads((t.folder / store.TEST_JSON).read_text(encoding="utf-8"))

    def chapter(self, book, name):
        path = self.notes / book / f"{name}.notz"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"format": "notterizmus/1", "book": book, "content": []}), encoding="utf-8")
        return path


class ImportTest(StoreTest):
    def test_an_imported_test_keeps_its_file_byte_for_byte_and_what_was_read(self):
        link = TestLink(BOOK, [Link(f"{BOOK}/05 Replication.notz", BOOK, 5, "Replication")])
        t = self.add(link=link)
        self.assertEqual(sorted(p.name for p in self.root.iterdir()), [FOLDER])
        self.assertEqual(sorted(p.name for p in t.folder.iterdir()), ["test.json", "test.txt"])
        self.assertEqual((t.folder / "test.txt").read_bytes(), TEST)
        d = self.stored(t)
        self.assertEqual(d["format"], store.FORMAT)
        self.assertEqual(d["test_id"], "replication-and-partitioning-7f3c9a2e")
        self.assertEqual(d["source"], "Replication - test.txt")
        self.assertEqual(datetime.fromisoformat(d["imported"]), NOW)
        self.assertEqual(d["sha256"], hashlib.sha256(TEST).hexdigest())
        self.assertEqual(d["link"], {"book": BOOK, "chapters": [{"file": f"{BOOK}/05 Replication.notz", "book": BOOK,
                                                                 "number": 5, "title": "Replication"}]})
        self.assertEqual(d["test"], {"title": "Replication and Partitioning", "questions": 4, "single": 2,
                                     "multiple": 1, "open": 1, "points": "12", "target": 900, "yellow": 720,
                                     "language": "en", "book": BOOK, "chapters": ["5 Replication", "6 Partitioning"],
                                     "scoring": None,
                                     "instructions": "Answer from memory. Questions 1 and 2 have one right option; "
                                                     "question 3\ncan have several; question 4 wants a couple of "
                                                     "paragraphs."})

    def test_a_listed_test_is_the_one_imported(self):
        t = self.add()
        (found,), broken = store.list_all(self.root)
        self.assertEqual(broken, [])
        self.assertEqual(found, t)
        self.assertEqual((found.title, found.id, found.attempts, found.has_draft),
                         ("Replication and Partitioning", FOLDER, 0, False))
        self.assertIsNone(found.link)

    def test_tests_are_listed_by_title(self):
        self.add()
        self.add(MINI)
        self.assertEqual([t.title for t in store.list_all(self.root)[0]],
                         [ct.parse(MINI).title, "Replication and Partitioning"])

    def test_folder_names_come_from_the_test_id(self):
        self.assertEqual(store.folder_name("replication-and-partitioning-7f3c9a2e"), FOLDER)
        first, second = self.add(), self.add()  # (the window asks first; the store keeps both)
        self.assertEqual((first.folder.name, second.folder.name), (FOLDER, FOLDER + "-2"))

    def test_a_failed_import_leaves_nothing(self):
        with self.assertRaises(ct.TestFileError):
            store.import_test(self.root, b"Not a test\n", now=NOW)
        self.assertEqual(list(self.root.iterdir()) if self.root.exists() else [], [])

    def test_an_import_a_crash_stopped_is_never_listed_and_goes_after_an_hour(self):
        self.root.mkdir(parents=True)
        stale, fresh = self.root / ".importing-aaaa", self.root / ".importing-bbbb"
        for d in (stale, fresh):
            d.mkdir()
            (d / "test.txt").write_bytes(TEST)
        old = time.time() - 2 * store.STALE_IMPORT
        os.utime(stale, (old, old))
        self.assertEqual(store.list_all(self.root), ([], []))
        self.assertFalse(stale.exists())
        self.assertTrue(fresh.exists())

    def test_no_folder_no_tests(self):
        self.assertEqual(store.list_all(self.root), ([], []))

    def test_the_folder_is_in_the_notes_folder(self):
        self.assertEqual(paths.custom_tests_dir(glib_documents="/docs"), Path("/docs/Notterizmus/.custom-tests"))


class KindsTest(StoreTest):
    """Import… takes every kind of file and tells them apart by their content (R37, I1)."""

    def read(self, data, name="file.txt"):
        path = Path(self.notes.parent) / name
        path.write_bytes(data)
        return store.read_import(path)

    def test_each_kind(self):
        for name, kind in (("replication.test.txt", "test"), ("replication.answers.txt", "answers"),
                           ("replication.results.txt", "results")):
            with self.subTest(name):
                data = (GOLDEN / name).read_bytes()
                found = self.read(data)
                self.assertEqual((found.kind, found.data), (kind, data))
                self.assertEqual(found.doc, ct.parse(data))
        report = (FIXTURES / "assessment_design_a_rate_limiter.txt").read_bytes()
        found = self.read(report)
        self.assertEqual(found.kind, "report")
        self.assertEqual(found.doc.title, "Design a Rate Limiter")

    def test_text_from_the_clipboard(self):
        found = store.read_import_text(TEST.decode())
        self.assertEqual((found.kind, found.data, found.doc.title), ("test", TEST, "Replication and Partitioning"))

    def test_a_test_file_with_an_error_says_where(self):
        with self.assertRaises(ct.TestFileError) as caught:
            self.read(TEST.replace(b"Correct: b\nExplanation:\nRead-after-write",
                                   b"Correct: e\nExplanation:\nRead-after-write"))
        self.assertIn("question 1", str(caught.exception))
        self.assertIn("“Correct: e”", str(caught.exception))

    def test_a_file_of_neither_kind(self):
        for data in (b"Shopping\n=========\nMilk\n", b"hello\n"):
            with self.subTest(data), self.assertRaises(store.NotImportable) as caught:
                self.read(data)
            message = str(caught.exception)
            self.assertIn("isn't a Notterizmus test, answers or results file", message)
            self.assertIn("TopCoding report", message)

    def test_a_report_with_an_error_keeps_its_own_reason(self):
        """A TopCoding report that breaks inside a question says where, as R35 did."""
        report = (Path(__file__).parent / "fixtures" / "assessment_design_a_rate_limiter.txt").read_text(encoding="utf-8")
        lines = report.split("\n")
        k = lines.index("Question 3")
        broken = "\n".join(lines[:k + 4] + lines[k + 5:]).encode("utf-8")  # without "Your answer:"
        with self.assertRaises(assessment_txt.ReportError) as caught:
            self.read(broken)
        self.assertNotIsInstance(caught.exception, store.NotImportable)
        self.assertEqual(caught.exception.question, 3)

    def test_a_file_that_cant_be_read(self):
        with self.assertRaises(OSError):
            store.read_import(self.notes / "missing.txt")


class ReplaceTest(StoreTest):
    def test_an_identical_file_is_the_same_test(self):
        t = self.add()
        found, _ = store.list_all(self.root)
        self.assertEqual(store.find_duplicate(found, ct.parse(TEST)), t)
        self.assertTrue(store.is_identical(t, TEST))
        self.assertFalse(store.is_identical(t, changed()))
        self.assertIsNone(store.find_duplicate(found, ct.parse(MINI)))

    def test_replace_keeps_the_link_and_the_earlier_version(self):
        link = TestLink(BOOK, [])
        t = self.add(link=link)
        new = store.replace_test(t, changed(), source="again.txt", now=NOW)
        self.assertEqual((new.folder / "test.txt").read_bytes(), changed())
        self.assertEqual((new.folder / "versions" / f"{hashlib.sha256(TEST).hexdigest()}.txt").read_bytes(), TEST)
        self.assertEqual(new.link, link)
        self.assertEqual(new.source, "again.txt")
        self.assertEqual(new.sha256, hashlib.sha256(changed()).hexdigest())
        self.assertEqual(store.load(t.folder), new)

    def test_replace_is_refused_while_an_attempt_is_in_progress(self):
        t = self.add()
        (t.folder / "draft.json").write_text("{}", encoding="utf-8")
        with self.assertRaises(store.InProgress):
            store.replace_test(t, changed(), now=NOW)
        self.assertEqual((t.folder / "test.txt").read_bytes(), TEST)
        self.assertTrue(store.load(t.folder).has_draft)

    def test_only_the_same_test_can_replace_one(self):
        t = self.add()
        with self.assertRaises(ValueError):
            store.replace_test(t, MINI, now=NOW)
        self.assertEqual((t.folder / "test.txt").read_bytes(), TEST)

    def test_a_replace_a_crash_stopped_is_completed_when_the_test_is_next_read(self):
        t = self.add(link=TestLink(BOOK, []))
        (t.folder / "test.txt").write_bytes(changed())  # test.json not written yet
        again = store.load(t.folder)
        self.assertEqual(again.sha256, hashlib.sha256(changed()).hexdigest())
        self.assertEqual(again.link, TestLink(BOOK, []))
        self.assertEqual(self.stored(again)["sha256"], again.sha256)

    def test_an_unreadable_test_json_is_rebuilt_from_the_test(self):
        t = self.add(link=TestLink(BOOK, []))
        (t.folder / "test.json").write_text("{", encoding="utf-8")
        again = store.load(t.folder)
        self.assertEqual((again.title, again.link), (t.title, None))
        self.assertEqual(self.stored(again)["test_id"], t.test_id)

    def test_without_test_txt_test_json_is_enough(self):
        t = self.add()
        (t.folder / "test.txt").unlink()
        self.assertEqual(store.load(t.folder).facts, t.facts)

    def test_a_folder_that_is_not_a_test_is_listed_apart_with_the_reason(self):
        self.add()
        odd = self.root / "something_else"
        odd.mkdir()
        (odd / "test.txt").write_bytes(b"not a test\n")
        found, broken = store.list_all(self.root)
        self.assertEqual(len(found), 1)
        self.assertEqual([f for f, _reason in broken], [odd])
        self.assertIn("can be read", broken[0][1])

    def test_fields_this_version_does_not_know_are_kept(self):
        t = self.add(link=TestLink(BOOK, [Link("a.notz", BOOK, 1, "A", {"later": 1})], {"colour": "blue"}))
        d = self.stored(t)
        d["future"] = {"x": 1}
        d["test"]["later"] = True
        (t.folder / "test.json").write_text(json.dumps(d), encoding="utf-8")
        again = store.set_link(store.load(t.folder), store.load(t.folder).link)
        d2 = self.stored(again)
        self.assertEqual(d2["future"], {"x": 1})
        self.assertEqual(d2["test"]["later"], True)
        self.assertEqual(d2["link"]["colour"], "blue")
        self.assertEqual(d2["link"]["chapters"][0]["later"], 1)


class LinkTest(StoreTest):
    def setUp(self):
        super().setUp()
        self.ch5 = self.chapter(BOOK, "05 Replication")
        self.ch6 = self.chapter(BOOK, "06 Partitioning")
        self.other = self.chapter("Test Book 1", "03 Design a Rate Limiter")

    def books(self):
        return library.scan(self.notes)

    def test_a_link_to_a_book_and_its_chapters(self):
        link = store.link_for(self.ch5.parent, [self.ch5, self.ch6], self.notes)
        self.assertEqual(link, TestLink(BOOK, [Link(f"{BOOK}/05 Replication.notz", BOOK, 5, "Replication"),
                                              Link(f"{BOOK}/06 Partitioning.notz", BOOK, 6, "Partitioning")]))
        self.assertEqual(store.link_for(self.ch5.parent, [], self.notes), TestLink(BOOK, []))

    def test_the_book_most_like_the_book_field_is_suggested(self):
        for name in (BOOK, "designing data intensive applications", "Designing Data-Intensive Aplications"):
            with self.subTest(name):
                self.assertEqual(store.suggest_book(name, self.books()).name, BOOK)
        self.assertIsNone(store.suggest_book("Database Internals", self.books()))
        self.assertIsNone(store.suggest_book(None, self.books()))

    def test_the_chapters_named_in_the_chapters_field_are_suggested(self):
        book = store.suggest_book(BOOK, self.books())
        for text, want in (("5 Replication; 6 Partitioning", [self.ch5, self.ch6]),
                           ("5; 6", [self.ch5, self.ch6]),
                           ("Partitioning", [self.ch6]),
                           ("6 Partitionning", [self.ch6]),
                           ("9 Consistency and Consensus", [])):
            with self.subTest(text):
                got = store.suggest_chapters(ct.parse_chapters(text), book)
                self.assertEqual([c.path for c in got], want)

    def test_a_link_finds_its_book_and_chapters(self):
        link = store.link_for(self.ch5.parent, [self.ch5], self.notes)
        book, chapters = store.resolve(link, self.books(), self.notes)
        self.assertEqual((book.name, [c.path for c in chapters]), (BOOK, [self.ch5]))
        self.assertEqual(store.resolve(None, self.books(), self.notes), (None, []))

    def test_a_link_finds_them_after_another_program_renamed_them(self):
        link = store.link_for(self.ch5.parent, [self.ch5, self.ch6], self.notes)
        self.ch5.rename(self.ch5.with_name("05 Replication and Lag.notz"))  # its title changed...
        new_book = self.notes / "DDIA"
        self.ch5.parent.rename(new_book)  # ...and its book's name: it can't be told any more
        # The other chapter is found by its title, and the book by it.
        book, chapters = store.resolve(link, self.books(), self.notes)
        self.assertEqual(book.name, "DDIA")
        self.assertEqual([c.path.name for c in chapters], ["06 Partitioning.notz"])

    def test_a_book_that_is_gone_finds_nothing(self):
        link = store.link_for(self.ch5.parent, [self.ch5], self.notes)
        for f in self.ch5.parent.iterdir():
            f.unlink()
        self.ch5.parent.rmdir()
        self.assertEqual(store.resolve(link, self.books(), self.notes), (None, []))

    def test_a_link_found_by_other_means_is_brought_up_to_date(self):
        t = self.add(link=store.link_for(self.ch5.parent, [self.ch5], self.notes))
        moved = self.ch5.with_name("07 Replication.notz")
        self.ch5.rename(moved)  # renumbered: found by its title
        [(found, book, chapters)] = store.resolve_links([t], self.books(), self.notes)
        self.assertEqual((book.name, [c.path for c in chapters]), (BOOK, [moved]))
        self.assertEqual(found.link.chapters[0].file, f"{BOOK}/07 Replication.notz")
        self.assertEqual(store.load(t.folder).link, found.link)

    def test_links_follow_the_apps_own_renames_and_moves(self):
        t = self.add(link=store.link_for(self.ch5.parent, [self.ch5, self.ch6], self.notes))
        untouched = self.add(MINI, link=store.link_for(self.other.parent, [self.other], self.notes))
        # a chapter renamed, then the book renamed, as library returns them
        renamed = self.ch5.with_name("05 Leaders and Followers.notz")
        self.ch5.rename(renamed)
        store.follow_moves(self.root, {self.ch5: renamed}, self.notes)
        new_book = self.notes / "DDIA"
        self.ch5.parent.rename(new_book)
        moved = {self.ch5.parent / n: new_book / n for n in ("05 Leaders and Followers.notz", "06 Partitioning.notz")}
        changed = store.follow_moves(self.root, moved, self.notes)
        self.assertEqual([c.folder for c in changed], [t.folder])
        link = store.load(t.folder).link
        self.assertEqual(link.book, "DDIA")
        self.assertEqual([c.file for c in link.chapters],
                         ["DDIA/05 Leaders and Followers.notz", "DDIA/06 Partitioning.notz"])
        self.assertEqual(store.load(untouched.folder).link, untouched.link)

    def test_a_chapter_moved_to_another_book_leaves_the_book_as_it_was(self):
        t = self.add(link=store.link_for(self.ch5.parent, [self.ch5, self.ch6], self.notes))
        target = self.other.parent / "05 Replication.notz"
        self.ch5.rename(target)
        store.follow_moves(self.root, {self.ch5: target}, self.notes)
        link = store.load(t.folder).link
        self.assertEqual(link.book, BOOK)
        self.assertEqual([c.file for c in link.chapters], ["Test Book 1/05 Replication.notz", f"{BOOK}/06 Partitioning.notz"])


class AttemptTest(StoreTest):
    """Taking a test (R37, A2–A9, C1, C6): the draft, its merge, finishing and the attempts."""

    def setUp(self):
        super().setUp()
        self.t = self.add()

    def start(self, at=NOW, scoring=ct.DEFAULT_SCORING):
        return store.start_attempt(self.t, scoring, now=at)

    def draft(self):
        return json.loads((self.t.folder / store.DRAFT).read_text(encoding="utf-8"))

    def answer(self, attempt, chosen=None, text=""):
        return store.TestAnswer(tuple(chosen) if chosen is not None else None, text)

    def test_start_writes_the_draft_with_the_start_time_and_the_rule_first(self):
        a = self.start()
        d = self.draft()
        self.assertEqual(d["format"], store.ATTEMPT_FORMAT)
        self.assertEqual(datetime.fromisoformat(d["started"]), NOW)
        self.assertEqual(d["scoring"], "right 2, wrong -1, floor -1")
        self.assertEqual(d["test_sha256"], hashlib.sha256(TEST).hexdigest())
        self.assertEqual(a.attempt_id, "2026-12-09T12:00:00Z")
        self.assertTrue(store.load(self.t.folder).has_draft)
        self.assertEqual(store.load(self.t.folder).draft_started, NOW)
        with self.assertRaises(store.InProgress):
            self.start()

    def test_a_test_with_its_own_rule_keeps_it(self):
        own = TEST.replace(b"Yellow from: 12 min\n", b"Yellow from: 12 min\nChoice scoring: right 1, wrong 0, floor 0\n")
        t = store.import_test(self.root / "own", own)
        a = store.start_attempt(t, ct.DEFAULT_SCORING, now=NOW)
        self.assertEqual(a.scoring, "right 1, wrong 0, floor 0")

    def test_answers_of_each_kind_and_time_per_question_are_saved_and_read_back(self):
        a = self.start()
        a.answers = {1: self.answer(a, "b"), 3: self.answer(a, "bc"), 4: self.answer(a, text="Quorums.")}
        a.times = {1: 72, 4: 945}
        store.write_draft(self.t, a, now=NOW)
        d = self.draft()
        self.assertEqual(d["answers"]["1"]["chosen"], ["b"])
        self.assertEqual(d["answers"]["3"]["chosen"], ["b", "c"])
        self.assertEqual(d["answers"]["4"]["text"], "Quorums.")
        self.assertEqual(d["times"], {"1": 72, "4": 945})
        again = store.read_draft(self.t)
        self.assertEqual(again.answers, a.answers)
        self.assertEqual(again.times, {1: 72, 4: 945})
        self.assertEqual(again.answered(), {1, 3, 4})

    def test_a_draft_changed_on_another_computer_is_merged_and_the_earlier_start_wins(self):
        a = self.start()
        a.answers = {1: self.answer(a, "b")}
        a.times = {1: 30}
        store.write_draft(self.t, a, now=NOW)
        theirs = store.read_draft(self.t)  # the other computer reads it, and changes question 4
        theirs.answers[4] = self.answer(theirs, text="Sloppy quorums.")
        theirs.times = {1: 50, 4: 300}
        theirs.started = NOW.replace(hour=11)  # it began an hour earlier there
        store.write_draft(self.t, theirs, now=NOW)
        time.sleep(0.01)
        os.utime(self.t.folder / store.DRAFT)  # (a write in the same instant would look unchanged)
        a.answers[3] = self.answer(a, "c")
        store.write_draft(self.t, a, now=NOW)
        self.assertEqual(set(a.merged_in), {4})
        self.assertEqual(a.started, NOW.replace(hour=11))
        self.assertEqual(a.times, {1: 50, 4: 300})
        merged = store.read_draft(self.t)
        self.assertEqual({n: (x.chosen, x.text) for n, x in merged.answers.items()},
                         {1: (("b",), ""), 3: (("c",), ""), 4: (None, "Sloppy quorums.")})

    def test_both_changed_the_newer_wins_and_the_other_is_kept(self):
        a = self.start()
        store.write_draft(self.t, a, now=NOW)
        theirs = store.read_draft(self.t)
        theirs.answers[1] = self.answer(theirs, "a")
        store.write_draft(self.t, theirs, now=NOW.replace(minute=5))
        time.sleep(0.01)
        os.utime(self.t.folder / store.DRAFT)
        a.answers[1] = self.answer(a, "b")
        store.write_draft(self.t, a, now=NOW.replace(minute=9))
        self.assertEqual(a.answers[1].chosen, ("b",))
        self.assertEqual([(x["question"], x["chosen"]) for x in self.draft()["lost"]], [(1, ["a"])])

    def test_finish_scores_the_choice_questions_and_keeps_the_attempt(self):
        a = self.start()
        a.answers = {1: self.answer(a, "b"), 2: self.answer(a, "a"), 3: self.answer(a, "b"),
                     4: self.answer(a, text="Quorums.")}
        a.times = {1: 72, 2: 58, 3: 150, 4: 945}
        test = store.read_test(self.t)
        done = store.finish(self.t, a, test, now=NOW.replace(minute=21, second=40))
        self.assertFalse((self.t.folder / store.DRAFT).exists())
        self.assertEqual(done.path.name, "2026-12-09T12-00-00Z.json")
        self.assertEqual(done.scores, {1: "1", 2: "-0.5", 3: "1"})
        self.assertEqual(done.choice_score, "1.5 / 4")
        self.assertEqual(done.time_spent(), 1300)
        (listed,) = store.list_attempts(self.t)
        self.assertEqual((listed.number, listed.scores, listed.finished), (1, done.scores, done.finished))
        t = store.load(self.t.folder)
        self.assertEqual((t.attempts, t.has_draft, t.draft_started), (1, False, None))

    def test_the_rule_of_the_start_scores_it_whatever_the_default_is_now(self):
        a = self.start(scoring=ct.parse_choice_scoring("right 1, wrong 0, floor 0"))
        a.answers = {2: self.answer(a, "a")}
        done = store.finish(self.t, a, store.read_test(self.t), now=NOW.replace(minute=5))
        self.assertEqual(done.scores[2], "0")
        self.assertEqual(done.scores[1], "0", "a question left unanswered scores 0")

    def test_a_finish_that_stopped_halfway_is_completed_when_the_draft_is_read(self):
        a = self.start()
        a.finished = NOW.replace(minute=5)
        a.scores, a.choice_score = {1: "0", 2: "0", 3: "0"}, "0 / 4"
        store.write_draft(self.t, a, now=NOW)
        self.assertIsNone(store.read_draft(self.t))
        self.assertEqual(len(store.list_attempts(self.t)), 1)
        self.assertFalse((self.t.folder / store.DRAFT).exists())

    def test_attempts_are_numbered_by_their_start_and_listed_newest_first(self):
        for minute in (0, 30):
            a = self.start(at=NOW.replace(minute=minute))
            store.finish(self.t, a, store.read_test(self.t), now=NOW.replace(minute=minute + 10))
        attempts = store.list_attempts(self.t)
        self.assertEqual([(x.number, x.started.minute) for x in attempts], [(2, 30), (1, 0)])

    def test_an_attempt_is_reviewed_against_the_version_it_was_taken_on(self):
        a = self.start()
        done = store.finish(self.t, a, store.read_test(self.t), now=NOW.replace(minute=5))
        new = store.replace_test(self.t, changed())
        self.assertIn(b"did it lack", (new.folder / "test.txt").read_bytes())
        self.assertIn("was missing", store.test_version(new, done.test_sha256).questions[0].prompt)

    def test_a_draft_that_cant_be_read_is_set_aside(self):
        (self.t.folder / store.DRAFT).write_text("{", encoding="utf-8")
        self.assertIsNone(store.read_draft(self.t))
        self.assertFalse((self.t.folder / store.DRAFT).exists())
        self.assertEqual(len(list(self.t.folder.glob("draft-unreadable-*.json"))), 1)

    def test_unknown_fields_are_kept(self):
        a = self.start()
        data = self.draft()
        data["future"] = 1
        data["answers"] = {"1": {"chosen": ["b"], "confidence": "high"}}
        (self.t.folder / store.DRAFT).write_text(json.dumps(data), encoding="utf-8")
        a = store.read_draft(self.t)
        store.write_draft(self.t, a, now=NOW)
        self.assertEqual((self.draft()["future"], self.draft()["answers"]["1"]["confidence"]), (1, "high"))


class GoldenAttempt:
    """The attempt the golden answers file is of."""

    def golden_attempt(self):
        """The attempt the golden answers file is of, as the app keeps it."""
        golden = ct.parse((GOLDEN / "replication.answers.txt").read_bytes())
        attempt = store.TestAttempt(
            started=golden.started.at.astimezone(timezone.utc), finished=golden.finished.at.astimezone(timezone.utc),
            scoring=str(golden.choice_scoring), test_sha256=hashlib.sha256(TEST).hexdigest(),
            answers={q.number: store.TestAnswer(q.chosen if q.is_choice else None, q.answer or "")
                     for q in golden.questions},
            times={q.number: q.time_on_question for q in golden.questions},
            scores={q.number: ct.format_number(q.score.got) for q in golden.questions if q.is_choice},
            choice_score=str(golden.choice_score))
        attempt.number = golden.attempt_number
        return golden, attempt


class ExportTest(GoldenAttempt, StoreTest):
    """Export Answers (R37, E1–E3): an attempt written as an answers file."""

    def test_the_writer_reproduces_the_golden_answers_file(self):
        golden, attempt = self.golden_attempt()
        doc = store.answers_doc(ct.parse(TEST), attempt, exported=golden.exported.at, app="Notterizmus 1.13.0",
                                tz=golden.started.at.tzinfo)
        self.assertEqual(ct.write(doc).encode("utf-8"), (GOLDEN / "replication.answers.txt").read_bytes())

    def test_an_unanswered_attempt_still_passes_the_checker(self):
        t = self.add()
        a = store.start_attempt(t, ct.DEFAULT_SCORING, now=NOW)
        done = store.finish(t, a, store.read_test(t), now=NOW.replace(minute=3))
        done.number = 1
        text = ct.write(store.answers_doc(store.read_test(t), done, exported=NOW, app="Notterizmus"))
        again = ct.parse(text.encode("utf-8"))
        self.assertEqual((again.kind, again.choice_score, again.time_bracket), ("answers", ct.Score(0, 4), "green"))
        self.assertEqual(again.questions[3].answer, None)

    def test_the_file_name(self):
        _golden, attempt = self.golden_attempt()
        tz = attempt.started.astimezone(ct.parse_stamp("2026-12-08 15:02 +02:00").at.tzinfo).tzinfo
        self.assertEqual(store.answers_name("Replication: and / Partitioning", attempt, tz),
                         "Replication: and - Partitioning - answers 2026-12-08 1502.txt")


RESULTS = (GOLDEN / "replication.results.txt").read_bytes()


class ResultsTest(GoldenAttempt, StoreTest):
    """Importing results (R37, G1–G4, G6): found by their test and attempt, checked
    against the attempt, stored byte for byte, Replace keeping the earlier ones."""

    def taken(self):
        """The test, with the golden answers file's attempt finished on it."""
        t = self.add()
        _golden, attempt = self.golden_attempt()
        path = t.folder / store.ATTEMPTS / "2026-12-08T13-02-11Z.json"
        path.parent.mkdir()
        path.write_text(json.dumps(attempt.to_json()), encoding="utf-8")
        return store.load(t.folder)

    def found(self, data=RESULTS):
        return store.find_results_attempt(self.root, ct.parse(data))

    def test_results_find_their_test_and_attempt_and_are_stored_byte_for_byte(self):
        t = self.taken()
        found = self.found()
        self.assertEqual((found.test.folder, found.attempt.attempt_id, found.earlier), (t.folder, "2026-12-08T13:02:11Z",
                                                                                         None))
        kept = store.store_results(found.test, found.attempt, RESULTS, ct.parse(RESULTS), source="r.txt", now=NOW)
        results = t.folder / "results"
        self.assertEqual(sorted(p.name for p in results.iterdir()),
                         ["2026-12-08T13-02-11Z.json", "2026-12-08T13-02-11Z.txt"])
        self.assertEqual((results / "2026-12-08T13-02-11Z.txt").read_bytes(), RESULTS)
        d = json.loads((results / "2026-12-08T13-02-11Z.json").read_text(encoding="utf-8"))
        self.assertEqual((d["format"], d["attempt_id"], d["total"], d["source"], d["sha256"]),
                         ("notterizmus-test-results/1", "2026-12-08T13:02:11Z", "7.1 / 12 (59.2%)", "r.txt",
                          hashlib.sha256(RESULTS).hexdigest()))
        self.assertEqual(str(kept.total), "7.1 / 12 (59.2%)")
        [attempt] = store.list_attempts(store.load(t.folder))
        self.assertEqual(str(attempt.rated), "7.1 / 12 (59.2%)")
        self.assertEqual(str(store.load(t.folder).last_result), "7.1 / 12 (59.2%)")
        again = store.read_results(t, attempt)
        self.assertEqual([str(q.score) for q in again.doc.questions], ["1 / 1", "-0.5 / 1", "1 / 2", "5.6 / 8"])
        self.assertTrue(again.doc.summary.startswith("Replication lag is solid."))
        self.assertEqual(str(self.found().earlier), "7.1 / 12 (59.2%)")

    def test_replace_keeps_the_earlier_results(self):
        t = self.taken()
        found = self.found()
        store.store_results(found.test, found.attempt, RESULTS, ct.parse(RESULTS), now=NOW)
        other = RESULTS.replace(b"Score: 5.6 / 8", b"Score: 6 / 8").replace(b"7.1 / 12 (59.2%)", b"7.5 / 12 (62.5%)")
        store.store_results(found.test, found.attempt, other, ct.parse(other), now=NOW.replace(hour=13))
        results = t.folder / "results"
        self.assertEqual((results / "2026-12-08T13-02-11Z.txt").read_bytes(), other)
        self.assertEqual(sorted(p.name for p in (results / "earlier").iterdir()),
                         ["2026-12-08T13-02-11Z replaced 2026-12-09T13-00-00Z.json",
                          "2026-12-08T13-02-11Z replaced 2026-12-09T13-00-00Z.txt"])
        self.assertEqual((results / "earlier" / "2026-12-08T13-02-11Z replaced 2026-12-09T13-00-00Z.txt").read_bytes(),
                         RESULTS)
        self.assertEqual(str(store.load(t.folder).last_result), "7.5 / 12 (62.5%)")

    def test_a_lost_json_is_read_again_from_the_results(self):
        t = self.taken()
        found = self.found()
        store.store_results(found.test, found.attempt, RESULTS, ct.parse(RESULTS), now=NOW)
        (t.folder / "results" / "2026-12-08T13-02-11Z.json").unlink()  # removed, then the .txt put back by Undo
        self.assertEqual(str(store.list_attempts(store.load(t.folder))[0].rated), "7.1 / 12 (59.2%)")
        self.assertTrue((t.folder / "results" / "2026-12-08T13-02-11Z.json").exists())
        self.assertEqual(store.results_file(t, found.attempt), t.folder / "results" / "2026-12-08T13-02-11Z.txt")

    def test_results_of_a_test_or_attempt_that_is_gone_say_which(self):
        self.taken()
        with self.assertRaises(store.Gone) as e:
            self.found(RESULTS.replace(b"Test ID: replication-and-partitioning-7f3c9a2e", b"Test ID: other-test"))
        self.assertEqual(str(e.exception), "these results are for the test “Replication and Partitioning” "
                         "(other-test), which isn't imported")
        with self.assertRaises(store.Gone) as e:
            self.found(RESULTS.replace(b"Attempt ID: 2026-12-08T13:02:11Z", b"Attempt ID: 2026-12-07T09:00:00Z"))
        self.assertRegex(str(e.exception), r"^these results are for an attempt at “Replication and Partitioning” "
                         r"started \d+ Dec \d\d:\d\d, which isn't there: it was moved to the Trash, or taken on "
                         r"another computer$")

    def test_results_that_dont_fit_the_attempt_are_refused_naming_the_question(self):
        self.taken()
        cases = {
            "a question left out": (RESULTS[:RESULTS.index(b"Question 4")].rstrip() + b"\n").replace(
                b"7.1 / 12 (59.2%)", b"1.5 / 4 (37.5%)"),
            "a question out of other points": RESULTS.replace(b"Score: 5.6 / 8", b"Score: 5.6 / 9").replace(
                b"7.1 / 12 (59.2%)", b"7.1 / 13 (54.6%)"),
            "an open question below 0": RESULTS.replace(b"Score: 5.6 / 8", b"Score: -1 / 8").replace(
                b"7.1 / 12 (59.2%)", b"0.5 / 12 (4.2%)"),
            "a choice score that isn't the app's": RESULTS.replace(b"Score: -0.5 / 1", b"Score: 0 / 1").replace(
                b"7.1 / 12 (59.2%)", b"7.6 / 12 (63.3%)"),
        }
        reasons = {
            "a question left out": "The results have 3 questions, but the answers have 4",
            "a question out of other points": "Line 46, question 4: “Score: 5.6 / 9” is out of 9, but the question "
                                              "has 8 points",
            "an open question below 0": "Line 46, question 4: “Score: -1 / 8”, but an open question scores from 0 "
                                        "to its points",
            "a choice score that isn't the app's": "Line 29, question 2: the results give 0 / 1, but your choice a "
                                                   "was wrong (the answer is b), which scores -0.5 / 1",
        }
        for name, data in cases.items():
            with self.subTest(name):
                with self.assertRaises(ct.TestFileError) as e:
                    self.found(data)
                self.assertEqual(str(e.exception), reasons[name])
        with self.assertRaises(ct.TestFileError):  # totals that don't add up: the file alone refuses it
            self.found(RESULTS.replace(b"7.1 / 12 (59.2%)", b"8 / 12 (66.7%)"))

    def test_results_for_an_attempt_on_an_earlier_version_of_the_test(self):
        t = self.taken()
        store.replace_test(t, changed(), ct.parse(changed()), source="new.txt", now=NOW)
        self.assertEqual(self.found().attempt.attempt_id, "2026-12-08T13:02:11Z")

    def test_dates_are_in_english_whatever_the_locale(self):
        import locale
        saved = locale.setlocale(locale.LC_TIME)
        self.addCleanup(locale.setlocale, locale.LC_TIME, saved)
        try:
            locale.setlocale(locale.LC_TIME, "bg_BG.UTF-8")
        except locale.Error:
            pass  # (the words are the same without it)
        when = datetime(2026, 12, 8, 15, 2, 11)
        self.assertEqual(store.day_and_time(when), "8 Dec 15:02")
        self.assertEqual(store.day_and_time(when, time=False), "8 Dec")
        self.assertEqual(store.day_and_time(when, comma=True), "8 Dec, 15:02")

    def test_the_colors_of_scores(self):
        self.assertEqual([store.score_category(ct.parse_score(s)) for s in ("4 / 5", "3.9 / 5", "1 / 2", "-0.5 / 1")],
                         ["good", "partial", "partial", "poor"])
        self.assertEqual([store.total_category(ct.parse_score(s, total=True, name="Total score"))
                          for s in ("8 / 10 (80.0%)", "7.1 / 12 (59.2%)", "13 / 20", "12.9 / 20")],
                         ["good", "poor", "partial", "poor"])


class WordsTest(unittest.TestCase):
    """What the list and the test page say about a test (R37, A1 and I6)."""

    def facts(self, data=TEST):
        return store.Facts.of(ct.parse(data))

    def test_the_questions_by_kind_and_their_points(self):
        self.assertEqual(store.describe_questions(self.facts()),
                         "4 questions: 2 a/b/c/d, 1 multiple choice, 1 open · 12 points")
        one = store.Facts("One", questions=1, open=1, points="8")
        self.assertEqual(store.describe_questions(one), "1 question: 1 open · 8 points")

    def test_the_time(self):
        self.assertEqual(store.describe_time(self.facts()), "15 min, yellow from 12")
        f = self.facts()
        f.yellow = None  # 80% of the target
        self.assertEqual(store.describe_time(f), "15 min, yellow from 12")
        f.target, f.yellow = 600, 450
        self.assertEqual(store.describe_time(f), "10 min, yellow from 7 min 30 s")
        f.target = None
        self.assertEqual(store.describe_time(f), "no target time")

    def test_the_scoring_rule_in_words(self):
        for rule, words in (
                ("right 2, wrong -1, floor -1", "Wrong picks cost half what right ones earn, down to minus a "
                                                "question's points."),
                ("right 2, wrong -1, floor 0", "Wrong picks cost half what right ones earn, but no question scores "
                                               "below 0."),
                ("right 2, wrong -1, floor none", "Wrong picks cost half what right ones earn, with no lower limit."),
                ("right 1, wrong -1, floor 0", "Wrong picks cost as much as right ones earn, but no question scores "
                                               "below 0."),
                ("right 2, wrong 0, floor 0", "Wrong picks cost nothing."),
                ("right 3, wrong -1, floor -0.5", "Wrong picks cost a third of what right ones earn, down to minus "
                                                  "half a question's points."),
                ("right 1, wrong -2, floor -2", "Wrong picks cost twice what right ones earn, down to minus 2 times "
                                                "a question's points."),
                ("right 4, wrong -3, floor -1", "Wrong picks cost 0.75 times what right ones earn, down to minus a "
                                                "question's points.")):
            with self.subTest(rule):
                self.assertEqual(store.describe_scoring(ct.parse_choice_scoring(rule)), words)

    def test_the_line_under_a_choice_question(self):
        rule = ct.DEFAULT_SCORING
        self.assertEqual(store.describe_wrong(rule, "multiple"), "A wrong tick costs half what a right one earns.")
        self.assertEqual(store.describe_wrong(rule, "single"), "A wrong pick costs half the question's points.")
        free = ct.parse_choice_scoring("right 2, wrong 0, floor 0")
        self.assertIsNone(store.describe_wrong(free, "single"))

    def test_chapters(self):
        ch = [library.Chapter(5, "Replication", Path("b/05 Replication.notz")),
              library.Chapter(6, "Partitioning", Path("b/06 Partitioning.notz")),
              library.Chapter(None, "Notes", Path("b/Notes.notz"))]
        self.assertEqual(store.describe_chapters(ch[:1]), "chapter 5")
        self.assertEqual(store.describe_chapters(ch[:2]), "chapters 5, 6")
        self.assertEqual(store.describe_chapters(ch), "chapters 5, 6, Notes")
        self.assertEqual(store.describe_chapters([]), "")


if __name__ == "__main__":
    unittest.main()
