"""Custom tests in the Tests and Assessments window (R37, phase 3): Import… tells the kinds
of file apart, a test is linked to a book and its chapters (or Skip), listed by book with
the assessments, shown on its test page, replaced by a changed version, pasted from the
clipboard, kept linked through renames, and moved to the Trash with Undo."""
import json
import shutil
import tempfile
from pathlib import Path

from notterizmus.model import Document

from . import support as ui
from .test_freeing import Watch

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
GOLDEN = FIXTURES / "custom_tests"
TEST = GOLDEN / "replication.test.txt"
REPORT = FIXTURES / "assessment_design_a_rate_limiter.txt"
BOOK = "Designing Data-Intensive Applications"
TITLE = "Replication and Partitioning"
FOLDER = "replication_and_partitioning_7f3c9a2e"


def helpers():
    """The app's UI helpers, imported when a test runs: this module is also imported
    without PyGObject (tests/test_without_gtk.py)."""
    from notterizmus.ui import helpers as h
    return h


def idle():
    ui.wait_for(lambda: helpers().WORKER.pending == 0, "the background file work")
    ui.frames(2)


def labels(widget):
    return [w.get_label() for w in ui.walk(widget) if isinstance(w, ui.Gtk.Label) and w.get_label()]


class CustomTestsBase(ui.UITestCase):
    """Each test starts with no tests or assessments imported, and the book with chapters 5 and 6."""

    def setUp(self):
        super().setUp()
        idle()
        h = helpers()
        shutil.rmtree(h.custom_tests_root(), ignore_errors=True)  # each test starts with none imported
        shutil.rmtree(h.assessments_root(), ignore_errors=True)
        self.book = h.notes_root() / BOOK
        self.ch5, self.ch6 = self.book / "05 Replication.notz", self.book / "06 Partitioning.notz"
        for path, number, title in ((self.ch5, 5, "Replication"), (self.ch6, 6, "Partitioning")):
            if not path.exists():
                Document.new(BOOK, number, title, path).save()
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.aw = self.win.assessments_window()
        ui._watch_input(self.aw)
        idle()

    def tearDown(self):
        aw = self.aw
        if aw is not None and not aw.released:
            while (dlg := aw.get_visible_dialog()) is not None:
                dlg.force_close()
                ui.wait_for(lambda: aw.get_visible_dialog() is not dlg, "a dialog to close")
            aw.close()
        ui.wait_for(lambda: self.win._assessments is None, "the window to close")
        idle()

    # -- helpers ----------------------------------------------------------------------

    def file(self, data=None, name="Replication and Partitioning - test.txt"):
        path = Path(self.tmp.name) / name
        path.write_bytes(TEST.read_bytes() if data is None else data)
        return path

    def import_file(self, path):
        self.aw.import_file(ui.Gio.File.new_for_path(str(path)))
        idle()

    def dialog(self):
        ui.wait_for(lambda: self.aw.get_visible_dialog() is not None, "a dialog")
        return self.aw.get_visible_dialog()

    def respond(self, response):
        dlg = self.dialog()
        dlg.emit("response", response)
        dlg.force_close()
        ui.wait_for(lambda: self.aw.get_visible_dialog() is None, "the dialog to close")
        idle()

    def shown_page(self):
        ui.wait_for(lambda: self.aw.test_page is not None, "the test page")
        idle()
        page = self.aw.test_page
        ui.wait_for(lambda: ui.point_in(page, self.aw.nav) == (0, 0), "the test page to slide in")
        return page

    def imported(self, response="apply", path=None):
        self.import_file(path or self.file())
        self.assertEqual(self.dialog().get_heading(), "Link This Test to a Book?")
        self.respond(response)
        return self.shown_page()

    def stored(self, folder=FOLDER):
        return json.loads((helpers().custom_tests_root() / folder / "test.json").read_text(encoding="utf-8"))

    def folders(self):
        root = helpers().custom_tests_root()
        return sorted(p.name for p in root.iterdir() if not p.name.startswith(".")) if root.exists() else []

    def to_list(self):
        """Back to the list, with the toasts so far gone (a later one would wait behind them)."""
        self.aw.toasts.dismiss_all()
        self.aw.nav.pop_to_tag("list")
        ui.wait_for(lambda: self.aw.test_page is None and self.aw.nav.find_page("test") is None, "the list")
        idle()

    def rows(self):
        return [w for w in ui.walk(self.aw.prefs) if isinstance(w, ui.Adw.ActionRow)]

    def group_of(self, row):
        w = row
        while w is not None and not isinstance(w, ui.Adw.PreferencesGroup):
            w = w.get_parent()
        return w.get_title()

    def toasts(self):
        return labels(self.aw.toasts)

    def form(self):
        ui.wait_for(lambda: self.aw.link_form is not None, "the link dialog's form")
        return self.aw.link_form


class CustomTestsTest(CustomTestsBase):

    def test_the_window_has_its_new_name_and_says_how_to_start(self):
        self.assertEqual(self.aw.get_title(), "Tests and Assessments")
        self.assertEqual(self.aw.list_stack.get_visible_child_name(), "empty")
        self.assertIn("No Tests or Assessments Yet", labels(self.aw.list_stack.get_visible_child()))
        model = next(w.get_menu_model() for w in ui.walk(self.win) if isinstance(w, ui.Gtk.MenuButton)
                     and w.get_icon_name() == "open-menu-symbolic")
        entries = []
        for i in range(model.get_n_items()):
            section = model.get_item_link(i, "section")
            for j in range(section.get_n_items() if section else 0):
                label = section.get_item_attribute_value(j, "label", None)
                if label is not None:
                    entries.append(label.get_string())
        self.assertIn("Tests and Assessments…", entries)
        self.assertIn("Import Test or Report…", entries)
        self.assertNotIn("Assessments…", entries)

    def test_an_imported_test_is_linked_to_the_book_and_chapters_it_names(self):
        self.import_file(self.file())
        dlg = self.dialog()
        self.assertEqual(dlg.get_heading(), "Link This Test to a Book?")
        form = self.form()
        self.assertEqual(form.book().name, BOOK)  # from its Book: field
        self.assertEqual([ch.path for ch in form.ticked()], [self.ch5, self.ch6])  # from its Chapters:
        self.respond("apply")
        page = self.shown_page()
        self.assertEqual(self.folders(), [FOLDER])
        link = self.stored()["link"]
        self.assertEqual(link["book"], BOOK)
        self.assertEqual([c["file"] for c in link["chapters"]], [f"{BOOK}/05 Replication.notz",
                                                                 f"{BOOK}/06 Partitioning.notz"])
        self.assertEqual(page.title.get_subtitle(), f"{BOOK} · chapters 5, 6")
        shown = labels(page)
        for text in ("4 questions: 2 a/b/c/d, 1 multiple choice, 1 open · 12 points · 15 min, yellow from 12",
                     "Wrong picks cost half what right ones earn, down to minus a question's points."):
            self.assertIn(text, shown)
        self.assertTrue(any(t.startswith("Answer from memory.") for t in shown))
        self.assertIn(f"Imported “{TITLE}”", self.toasts())

    def test_skip_leaves_it_unlinked_and_listed_apart(self):
        page = self.imported("skip")
        self.assertIsNone(self.stored()["link"])
        self.assertEqual(page.title.get_subtitle(), "Not linked to a book")
        self.to_list()
        row = next(r for r in self.rows() if r.get_title() == TITLE)
        self.assertEqual(self.group_of(row), "Not attached")
        self.assertEqual(row.get_subtitle(), "Test · 4 questions · 15 min")

    def test_the_list_shows_it_under_its_book_with_its_own_icon(self):
        self.imported()
        self.to_list()
        row = next(r for r in self.rows() if r.get_title() == TITLE)
        self.assertEqual(self.group_of(row), BOOK)
        self.assertEqual(row.get_subtitle(), "Test · chapters 5, 6 · 4 questions · 15 min")
        icons = [w.get_icon_name() for w in ui.walk(row) if isinstance(w, ui.Gtk.Image)]
        self.assertIn("checkbox-checked-symbolic", icons)
        self.aw.open_test_row(row)
        self.assertEqual(self.shown_page().t.folder.name, FOLDER)

    def test_the_same_file_again_opens_the_test(self):
        self.imported()
        self.to_list()
        self.import_file(self.file())
        page = self.shown_page()
        self.assertIsNone(self.aw.get_visible_dialog())
        self.assertEqual(page.t.folder.name, FOLDER)
        self.assertEqual(self.folders(), [FOLDER])
        self.assertIn(f"“{TITLE}” is already imported", self.toasts())

    def test_a_changed_version_asks_to_replace_it_and_keeps_the_earlier_one(self):
        self.imported()
        self.to_list()
        changed = TEST.read_bytes().replace(b"Which\nguarantee was missing?", b"Which\nguarantee did it lack?")
        self.import_file(self.file(changed))
        dlg = self.dialog()
        self.assertEqual(dlg.get_heading(), "Test Already Imported")
        self.respond("cancel")
        folder = helpers().custom_tests_root() / FOLDER
        self.assertEqual((folder / "test.txt").read_bytes(), TEST.read_bytes())
        self.import_file(self.file(changed))
        self.respond("replace")
        self.shown_page()
        self.assertEqual((folder / "test.txt").read_bytes(), changed)
        self.assertEqual([p.read_bytes() for p in (folder / "versions").iterdir()], [TEST.read_bytes()])
        self.assertEqual(self.stored()["link"]["book"], BOOK, "the link stays")
        self.assertIn(f"Replaced “{TITLE}”", self.toasts())

    def test_answers_are_explained_and_results_without_their_test_refused(self):
        for name, heading, words in (("replication.answers.txt", "This Is an Attempt's Answers", "rater skill"),
                                     ("replication.results.txt", "Couldn't Import the Results", "isn't imported")):
            with self.subTest(name):
                self.import_file(self.file((GOLDEN / name).read_bytes(), name))
                dlg = self.dialog()
                self.assertEqual(dlg.get_heading(), heading)
                self.assertIn(words, dlg.get_body())
                self.respond("ok")
        self.assertEqual(self.folders(), [])

    def test_a_file_with_an_error_says_where_and_imports_nothing(self):
        broken = TEST.read_bytes().replace(b"Correct: b\nExplanation:\nRead-after-write",
                                           b"Correct: e\nExplanation:\nRead-after-write")
        self.import_file(self.file(broken))
        dlg = self.dialog()
        self.assertEqual(dlg.get_heading(), "Couldn't Import the File")
        self.assertIn("question 1", dlg.get_body())
        self.assertIn("Nothing was imported", dlg.get_body())
        self.respond("ok")
        self.import_file(self.file(b"Shopping\n=========\nMilk\n", "list.txt"))
        self.assertIn("nor a TopCoding report", self.dialog().get_body())
        self.respond("ok")
        self.assertEqual(self.folders(), [])

    def test_a_topcoding_report_still_imports_as_an_assessment(self):
        self.import_file(REPORT)
        self.assertEqual(self.dialog().get_heading(), "Import “Design a Rate Limiter”")
        self.respond("apply")
        ui.wait_for(lambda: self.aw.page is not None, "the practice page")
        idle()
        self.assertEqual(self.folders(), [])

    def test_paste_test_or_results(self):
        self.aw.get_clipboard().set(TEST.read_text(encoding="utf-8"))
        ui.frames(2)
        self.aw.activate_action("win.paste", None)
        idle()
        self.assertEqual(self.dialog().get_heading(), "Link This Test to a Book?")
        self.respond("skip")
        self.shown_page()
        self.assertEqual(self.stored()["source"], "Pasted")
        self.assertEqual((helpers().custom_tests_root() / FOLDER / "test.txt").read_bytes(), TEST.read_bytes())

    def test_link_to_book_and_chapters_changes_the_link(self):
        page = self.imported("skip")
        self.aw.activate_action("win.link", None)
        idle()
        self.assertEqual(self.dialog().get_heading(), "Link to Book and Chapters")
        form = self.form()
        self.assertIsNone(form.book())
        form.choose_book(BOOK)
        self.assertEqual(form.ticked(), [])
        form.tick(self.ch6)
        self.respond("apply")
        link = self.stored()["link"]
        self.assertEqual((link["book"], [c["file"] for c in link["chapters"]]), (BOOK, [f"{BOOK}/06 Partitioning.notz"]))
        self.assertEqual(page.title.get_subtitle(), f"{BOOK} · chapter 6")
        self.aw.activate_action("win.link", None)
        idle()
        self.form().choose_book(None)
        self.respond("apply")
        self.assertIsNone(self.stored()["link"])
        self.assertEqual(page.title.get_subtitle(), "Not linked to a book")

    def test_a_renamed_chapter_and_a_renamed_book_keep_the_link(self):
        self.imported()
        self.to_list()
        self.win.apply_chapter_props(self.ch5, self.book, 5, "Leaders and Followers")
        idle()
        renamed = self.book / "05 Leaders and Followers.notz"
        self.addCleanup(lambda: renamed.exists() and renamed.rename(self.ch5))
        self.assertEqual([c["file"] for c in self.stored()["link"]["chapters"]],
                         [f"{BOOK}/05 Leaders and Followers.notz", f"{BOOK}/06 Partitioning.notz"])
        self.win.apply_book_rename(self.book, "DDIA")
        idle()
        new_book = self.book.parent / "DDIA"
        self.addCleanup(lambda: new_book.exists() and self.win.apply_book_rename(new_book, BOOK))
        link = self.stored()["link"]
        self.assertEqual(link["book"], "DDIA")
        self.assertEqual([c["file"] for c in link["chapters"]],
                         ["DDIA/05 Leaders and Followers.notz", "DDIA/06 Partitioning.notz"])
        self.aw.refresh()
        idle()
        row = next(r for r in self.rows() if r.get_title() == TITLE)
        self.assertEqual(self.group_of(row), "DDIA")

    def test_a_test_imported_for_a_chapter_offers_that_chapter(self):
        """I3: from a chapter's Import in the chapter list, its book is chosen and only it ticked."""
        from notterizmus.library import Chapter
        self.aw.import_file(ui.Gio.File.new_for_path(str(self.file())), Chapter(6, "Partitioning", self.ch6))
        idle()
        form = self.form()
        self.assertEqual((form.book().name, [ch.path for ch in form.ticked()]), (BOOK, [self.ch6]))
        self.respond("apply")
        self.assertEqual([c["file"] for c in self.stored()["link"]["chapters"]], [f"{BOOK}/06 Partitioning.notz"])

    def test_replace_is_refused_while_an_attempt_is_in_progress(self):
        self.imported()
        self.to_list()
        draft = helpers().custom_tests_root() / FOLDER / "draft.json"
        draft.write_text("{}", encoding="utf-8")
        changed = TEST.read_bytes().replace(b"Which\nguarantee was missing?", b"Which\nguarantee did it lack?")
        self.import_file(self.file(changed))
        dlg = self.dialog()
        self.assertEqual(dlg.get_heading(), "Test Already Imported")
        self.assertIn("attempt in progress", dlg.get_body())
        self.assertFalse(dlg.has_response("replace"))
        self.respond("cancel")
        self.assertEqual((helpers().custom_tests_root() / FOLDER / "test.txt").read_bytes(), TEST.read_bytes())

    def test_a_test_whose_book_is_gone_is_listed_apart_with_its_name(self):
        self.imported()
        self.to_list()
        away = Path(self.tmp.name) / "away"
        shutil.move(str(self.book), away)
        self.addCleanup(lambda: away.exists() and shutil.move(str(away), self.book))
        self.aw.refresh()
        idle()
        row = next(r for r in self.rows() if r.get_title() == TITLE)
        self.assertEqual(self.group_of(row), "Not attached")
        self.assertEqual(row.get_subtitle(), f"Test · its book “{BOOK}” is gone · 4 questions · 15 min")

    def test_the_trash_button_moves_a_test_to_the_trash_and_undo_brings_it_back(self):
        from notterizmus.ui import assessments_window as module
        trash = Path(self.tmp.name) / "Trash"
        trash.mkdir()
        saved = module.trash_path, module.restore_from_trash
        self.addCleanup(lambda: setattr(module, "trash_path", saved[0]) or setattr(module, "restore_from_trash", saved[1]))

        def to_trash(path):  # a stand-in Trash: the real one would show test files in Files
            shutil.move(str(path), trash / Path(path).name)

        def restore(path):
            src = trash / Path(path).name
            return src.exists() and bool(shutil.move(str(src), path))
        module.trash_path, module.restore_from_trash = to_trash, restore

        self.imported()
        self.to_list()
        row = next(r for r in self.rows() if r.get_title() == TITLE)
        button = next(w for w in ui.walk(row) if isinstance(w, ui.Gtk.Button) and w.get_action_name() == "win.remove")
        folder = helpers().custom_tests_root() / FOLDER
        self.assertEqual(button.get_action_target_value().get_string(), str(folder))
        button.activate()
        ui.wait_for(lambda: not folder.exists(), "the folder to go to the Trash")
        idle()
        self.assertIn(f"“{TITLE}” moved to Trash", self.toasts())
        ui.wait_for(lambda: self.aw.list_stack.get_visible_child_name() == "empty", "the list without it")
        undo = next(w for w in ui.walk(self.aw.toasts) if isinstance(w, ui.Gtk.Button) and w.get_label() == "Undo")
        undo.emit("clicked")
        ui.wait_for(lambda: folder.exists(), "the folder back from the Trash")
        idle()
        ui.wait_for(lambda: any(r.get_title() == TITLE for r in self.rows()), "the test listed again")

    def test_the_test_page_is_freed_when_it_closes(self):
        page = self.imported()
        w = Watch()
        w.add("the test page", page)
        w.add("its title", page.title)
        page = None
        self.to_list()
        w.wait(self)
