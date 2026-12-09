"""notz_text.py: the generator skill's script that turns chapters into outlines (R37, S3).

It lives in the skill (claude/notterizmus-tests/skills/notterizmus-test-generator/scripts/),
imports nothing from the app and only reads chapters. The outline it prints for
fixtures/notz/05 Replication.notz is fixtures/notz/05 Replication.txt, byte for byte."""
from __future__ import annotations

import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "claude" / "notterizmus-tests" / "skills" / "notterizmus-test-generator" / "scripts" / "notz_text.py"
FIXTURES = ROOT / "tests" / "fixtures" / "notz"
CHAPTER = FIXTURES / "05 Replication.notz"
OUTLINE = FIXTURES / "05 Replication.txt"
BOOK = "Designing Data-Intensive Applications"

_spec = importlib.util.spec_from_file_location("notz_text", SCRIPT)
nt = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(nt)


def chapter(content=None, **fields):
    d = {"format": "notterizmus/1", "book": BOOK, "chapter": {"number": 6, "title": "Partitioning"},
         "content": content if content is not None else [{"kind": "heading", "id": "a", "runs": [{"t": "Keys"}]}]}
    d.update(fields)
    return d


def run(*args, env=None):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        try:
            code = nt.main(list(args), env=env)
        except SystemExit as e:
            code = e.code
    return code, out.getvalue(), err.getvalue()


class OutlineTest(unittest.TestCase):
    def test_the_fixture_chapter(self):
        self.assertEqual(nt.outline(nt.load(CHAPTER)), OUTLINE.read_text(encoding="utf-8"))

    def test_labels_follow_the_apps_default_numbering(self):
        for numbers, label in (([1], "Ⅰ)"), ([2, 3], "Ⅱ.3)"), ([1, 1, 1], "Ⅰ.1.a)"), ([1, 1, 1, 4], "Ⅰ.1.a.ⅳ)"),
                               ([1, 1, 1, 1, 2], "Ⅰ.1.a.ⅰ.ⅱ)"), ([13], "ⅩⅢ)"), ([1, 1, 27], "Ⅰ.1.aa)")):
            with self.subTest(numbers):
                self.assertEqual(nt.label(numbers), label)

    def test_the_title_line_without_a_book_or_a_number(self):
        self.assertTrue(nt.outline(chapter(book="")).startswith("Chapter 6: Partitioning\n" + "=" * 60 + "\n\n"))
        d = chapter()
        d["chapter"] = {"title": "Partitioning"}
        self.assertTrue(nt.outline(d).startswith(f"{BOOK}: Partitioning\n"))

    def test_spaces_at_the_end_of_a_line_are_dropped(self):
        content = [{"kind": "bullet", "runs": [{"t": "Refill lazily \nat submit "}], "marker": "dot"}]
        self.assertTrue(nt.outline(chapter(content)).endswith("\n• Refill lazily\n  at submit\n"))

    def test_no_language_line_without_one(self):
        self.assertNotIn("Language:", nt.outline(chapter()))

    def test_a_chapter_with_nothing_in_it(self):
        self.assertEqual(nt.outline(chapter([])), f"{BOOK}, chapter 6: Partitioning\n{'=' * 60}\n\n(no notes)\n")

    def test_parts_of_the_wrong_type_are_left_out(self):
        content = ["text", {"kind": "bullet", "runs": "not runs"}, {"kind": "table", "data": {"rows": "x"}},
                   {"kind": "drawing", "data": [1]}, {"kind": "heading", "runs": [{"t": "Kept"}], "children": {}}]
        text = nt.outline(chapter(content))
        self.assertIn("Ⅰ) Kept", text)
        self.assertIn("Drawing, with no text", text)


class LoadTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)

    def write(self, text, name="x.notz"):
        path = self.tmp / name
        path.write_text(text, encoding="utf-8")
        return path

    def test_not_a_chapter(self):
        for text in ("not json", "[1, 2]", json.dumps({"format": "notterizmus-test/1", "content": []}),
                     json.dumps({"format": "notterizmus/1", "content": "text"})):
            with self.subTest(text), self.assertRaises(nt.NotAChapter):
                nt.load(self.write(text))

    def test_a_byte_order_mark_and_a_missing_format_are_fine(self):
        d = chapter()
        del d["format"]
        path = self.tmp / "bom.notz"
        path.write_bytes(b"\xef\xbb\xbf" + json.dumps(d).encode())
        self.assertIn("Ⅰ) Keys", nt.outline(nt.load(path)))


class CommandLineTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)

    def notes(self):
        """A notes folder: a book with two chapters, one broken file and one hidden, an empty
        book, a hidden folder that isn't a book, and earlier tests and reports."""
        root = self.tmp / "Документи" / "Notterizmus"
        book = root / BOOK
        book.mkdir(parents=True)
        shutil.copy(CHAPTER, book / "05 Replication.notz")
        (book / "06 Partitioning.notz").write_text(json.dumps(chapter()), encoding="utf-8")
        (book / "07 Broken.notz").write_text("{", encoding="utf-8")
        (book / ".moving-1234abcd.notz").write_text(json.dumps(chapter()), encoding="utf-8")
        (root / "Empty Book").mkdir()
        for folder in (".custom-tests/replication_7f3c9a2e", ".custom-tests/.importing-1", ".assessments/a_1",
                       ".assessments/b_2"):
            (root / folder).mkdir(parents=True)
        return root

    def test_prints_each_chapter(self):
        other = self.tmp / "06.notz"
        other.write_text(json.dumps(chapter()), encoding="utf-8")
        code, out, err = run(str(CHAPTER), str(other))
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(out, OUTLINE.read_text(encoding="utf-8") + "\n" + nt.outline(chapter()))

    def test_a_file_it_cant_read_or_that_isnt_a_chapter(self):
        bad = self.tmp / "bad.notz"
        bad.write_text("[]", encoding="utf-8")
        code, out, err = run(str(self.tmp / "missing.notz"), str(bad), str(CHAPTER))
        self.assertEqual(code, 1)
        self.assertEqual(out, OUTLINE.read_text(encoding="utf-8"))
        self.assertIn("missing.notz: can't read it", err)
        self.assertIn("bad.notz: this isn't a Notterizmus chapter file", err)

    def test_list(self):
        root = self.notes()
        code, out, err = run("--list", str(root))
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(out, f"Notes folder: {root}\n\n"
                              f"{BOOK}/\n"
                              "  05 Replication.notz: chapter 5, Replication, en_US\n"
                              "  06 Partitioning.notz: chapter 6, Partitioning\n"
                              "  07 Broken.notz: this isn't a Notterizmus chapter file\n"
                              "Empty Book/\n"
                              "  (no chapters)\n\n"
                              "Custom tests: 1 in .custom-tests/\n"
                              "TopCoding reports: 2 in .assessments/\n")

    def test_list_finds_the_localized_documents_folder(self):
        root = self.notes()
        (self.tmp / ".config").mkdir()
        (self.tmp / ".config" / "user-dirs.dirs").write_text('# a comment\nXDG_DOCUMENTS_DIR="$HOME/Документи"\n',
                                                              encoding="utf-8")
        code, out, _ = run("--list", env={"HOME": str(self.tmp)})
        self.assertEqual(code, 0)
        self.assertTrue(out.startswith(f"Notes folder: {root}\n"), out)
        self.assertEqual(nt.notes_folder({"HOME": str(self.tmp), "XDG_CONFIG_HOME": str(self.tmp / "none")}),
                         self.tmp / "Documents" / "Notterizmus")

    def test_list_of_a_folder_that_isnt_there(self):
        code, out, err = run("--list", str(self.tmp / "nowhere"))
        self.assertEqual((code, out), (1, ""))
        self.assertIn("no notes folder at", err)

    def test_nothing_to_do(self):
        code, _, err = run()
        self.assertEqual(code, 2)
        self.assertIn("usage: notz_text.py", err)

    def test_runs_on_its_own(self):
        """As the skill runs it: a copy alone in a folder, in an isolated Python."""
        copy = self.tmp / "notz_text.py"
        shutil.copy(SCRIPT, copy)
        done = subprocess.run([sys.executable, "-I", str(copy), str(CHAPTER)], capture_output=True, timeout=60,
                              env={**os.environ, "PYTHONIOENCODING": "utf-8"})
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(done.stdout.decode("utf-8"), OUTLINE.read_text(encoding="utf-8"))

    def test_it_never_writes_the_chapter(self):
        root = self.notes()
        before = {p: p.read_bytes() for p in root.rglob("*.notz")}
        run("--list", str(root))
        run(*map(str, before))
        self.assertEqual({p: p.read_bytes() for p in root.rglob("*.notz")}, before)


if __name__ == "__main__":
    unittest.main()
