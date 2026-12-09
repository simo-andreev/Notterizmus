"""A chapter's tests from the main window (R37, U2 and U3): Tests for This Chapter… and
Import Test for This Chapter… in a chapter's menu in the chapter list, and in Search
Commands for the open chapter."""
from notterizmus.model import Document

from . import support as ui
from .test_custom_tests import BOOK, GOLDEN, TITLE, CustomTestsBase, idle


class ChapterTestsTest(CustomTestsBase):
    def menu_items(self, path):
        from notterizmus.library import Chapter
        from notterizmus.ui.sidebar import ChapterRow
        menu = self.win.sidebar.menu_for(ChapterRow(Chapter(5, "Replication", path)))
        return [(section.get_item_attribute_value(j, "label").get_string(),
                 section.get_item_attribute_value(j, "action").get_string(),
                 section.get_item_attribute_value(j, "target").get_string())
                for i in range(menu.get_n_items())
                for section in [menu.get_item_link(i, "section")]
                for j in range(section.get_n_items())]

    def test_a_chapters_menu_offers_its_tests_and_importing_one(self):
        items = self.menu_items(self.ch5)
        self.assertIn(("Tests for This Chapter…", "win.chapter-tests", str(self.ch5)), items)
        self.assertIn(("Import Test for This Chapter…", "win.chapter-import-test", str(self.ch5)), items)
        labels = [label for label, _a, _t in items]
        self.assertLess(labels.index("Tests for This Chapter…"), labels.index("Import Assessment Report…"))

    def test_tests_for_this_chapter_opens_the_newest_test_linked_to_it(self):
        self.imported()  # linked to chapters 5 and 6
        mini = self.file((GOLDEN / "mini.test.txt").read_bytes(), "Mini Test - test.txt")
        self.import_file(mini)
        form = self.form()
        form.choose_book(BOOK)
        form.tick(self.ch6)
        self.respond("apply")
        self.shown_page()
        self.to_list()
        self.win.activate_action("win.chapter-tests", ui.GLib.Variant.new_string(str(self.ch5)))
        ui.wait_for(lambda: self.aw.test_page is not None and self.aw.test_page.t.title == TITLE, "chapter 5's test")
        self.to_list()
        self.win.activate_action("win.chapter-tests", ui.GLib.Variant.new_string(str(self.ch6)))
        ui.wait_for(lambda: self.aw.test_page is not None and self.aw.test_page.t.title == "Mini Test",
                    "chapter 6's newest test")

    def test_a_chapter_without_tests_shows_the_list(self):
        self.imported()
        ch7 = self.book / "07 Transactions.notz"
        Document.new(BOOK, 7, "Transactions", ch7).save()
        self.addCleanup(ch7.unlink)
        self.aw.toasts.dismiss_all()
        self.win.activate_action("win.chapter-tests", ui.GLib.Variant.new_string(str(ch7)))
        ui.wait_for(lambda: "No test is linked to “Transactions” yet" in self.toasts(), "the toast")
        self.assertIsNone(self.aw.test_page)

    def test_import_test_for_this_chapter_offers_that_chapter(self):
        from notterizmus.ui.assessments_window import AssessmentsWindow
        asked = []
        saved = AssessmentsWindow.choose_file
        AssessmentsWindow.choose_file = lambda win, chapter=None, title=None: asked.append((chapter.path, title))
        self.addCleanup(lambda: setattr(AssessmentsWindow, "choose_file", saved))
        self.win.activate_action("win.chapter-import-test", ui.GLib.Variant.new_string(str(self.ch6)))
        idle()
        self.assertEqual(asked, [(self.ch6, "Import Test for “Partitioning”")])

    def test_search_commands_runs_them_for_the_open_chapter(self):
        from notterizmus.commands import COMMANDS
        titles = {c.title: c for c in COMMANDS}
        for title, action in (("Tests for This Chapter…", "win.tests-for-chapter"),
                              ("Import Test for This Chapter…", "win.import-test-for-chapter")):
            self.assertEqual((titles[title].action, titles[title].needs), (action, "book"))
        self.imported()
        self.to_list()
        self.win.open_path(self.ch6)
        idle()
        self.win.present()
        self.win.activate_action("win.tests-for-chapter", None)
        ui.wait_for(lambda: self.aw.test_page is not None and self.aw.test_page.t.title == TITLE, "the open chapter's test")
