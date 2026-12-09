"""Importing a test's results (R37, phase 7): found by their test and attempt (G1), checked
against the attempt (G2), shown before anything is kept (G3), kept with Replace (G4),
shown in the review, on the test page and in the list (G5), and Remove Results with Undo
(G6). The attempt is the golden answers file's: the same picks, started at the same time,
so the golden results file fits it."""
from pathlib import Path

from . import support as ui
from .test_custom_tests import FOLDER, GOLDEN, TITLE, helpers, idle, labels
from .test_taking_tests import START, TakingBase

RESULTS = (GOLDEN / "replication.results.txt").read_bytes()


class TestResultsTest(TakingBase):
    def rated(self):
        """A finished attempt, as the golden answers file has it: the review shown."""
        page = self.started()
        self.answer_all(page)
        self.later(1228)
        return self.finished(page)

    def import_results(self, data=RESULTS, name="Replication and Partitioning - results 2026-12-08 1502.txt"):
        self.import_file(self.file(data, name))
        return self.dialog()

    def results_folder(self):
        return helpers().custom_tests_root() / FOLDER / "results"

    def test_results_are_shown_before_import_then_in_the_review_the_test_page_and_the_list(self):
        self.rated()
        dlg = self.import_results()
        self.assertEqual(dlg.get_heading(), "Import These Results?")
        self.assertEqual(dlg.get_body(), f"7.1 / 12 (59.2%) for your attempt of 8 Dec, {START.astimezone():%H:%M} "
                                         f"(attempt 1) at “{TITLE}”.")
        self.respond("cancel")
        self.assertFalse(self.results_folder().exists(), "nothing is kept before Import (G3)")
        self.aw.toasts.dismiss_all()  # (a toast waits behind those before it)
        self.import_results()
        self.respond("import")
        ui.wait_for(lambda: self.aw.review_page is not None and self.aw.review_page.results is not None,
                    "the review with the results")
        review = self.review()
        self.assertEqual((self.results_folder() / "2026-12-08T13-02-11Z.txt").read_bytes(), RESULTS)
        self.assertEqual(review.total_label.get_label(), "7.1 / 12 (59.2%)")
        self.assertTrue(review.total_label.get_visible())
        self.assertIn("result-poor", review.total_label.get_css_classes())
        self.assertEqual(review.summary_label.get_label(), "of 15 min · red · choices 1.5 / 4 · rated 8 Dec")
        shown = labels(review)
        for text in ("What to Learn", "Score 1 / 1", "Score -0.5 / 1", "Score 1 / 2", "Score 5.6 / 8"):
            self.assertIn(text, shown)
        self.assertEqual(shown.count("Feedback"), 3)
        self.assertTrue(any(t.startswith("The overlap argument is right") for t in shown))
        self.assertTrue(any(t.startswith("Replication lag is solid.") for t in shown))
        self.assertNotIn("Not rated yet", shown)
        self.assertIn("Results imported", self.toasts())
        self.aw.nav.pop_to_page(self.aw.test_page)
        ui.wait_for(lambda: self.aw.review_page is None, "back on the test page")
        ui.wait_for(lambda: self.aw.test_page._rows and self.aw.test_page._rows[0].attempt.rated is not None,
                    "the attempt rated")
        row = self.aw.test_page._rows[0]
        self.assertEqual(row.get_subtitle(), "21:40 of 15 min, red · choices 1.5 / 4 · rated 7.1 / 12 (59.2%)")
        self.assertIn("59.2%", labels(row))
        self.to_list()
        ui.wait_for(lambda: any("last 59.2%" in r.get_subtitle() for r in self.rows()), "the list row's last total")

    def test_results_that_dont_fit_the_attempt_or_name_another_are_refused(self):
        self.rated()
        dlg = self.import_results(RESULTS.replace(b"Score: -0.5 / 1", b"Score: 0 / 1").replace(
            b"7.1 / 12 (59.2%)", b"7.6 / 12 (63.3%)"))
        self.assertEqual(dlg.get_heading(), "Couldn't Import the Results")
        self.assertIn("question 2: the results give 0 / 1, but your choice a was wrong", dlg.get_body())
        self.assertIn("Nothing was imported", dlg.get_body())
        self.respond("ok")
        dlg = self.import_results(RESULTS.replace(b"Attempt ID: 2026-12-08T13:02:11Z",
                                                  b"Attempt ID: 2026-12-07T09:00:00Z"))
        self.assertEqual(dlg.get_heading(), "Couldn't Import the Results")
        self.assertIn("which isn't there", dlg.get_body())
        self.respond("ok")
        self.assertFalse(self.results_folder().exists())

    def test_a_second_results_file_asks_to_replace_and_keeps_the_earlier(self):
        self.rated()
        self.import_results()
        self.respond("import")
        ui.wait_for(lambda: (self.results_folder() / "2026-12-08T13-02-11Z.txt").exists(), "the results kept")
        idle()
        other = RESULTS.replace(b"Score: 5.6 / 8", b"Score: 6 / 8").replace(b"7.1 / 12 (59.2%)", b"7.5 / 12 (62.5%)")
        dlg = self.import_results(other)
        self.assertEqual(dlg.get_heading(), "Replace the Results?")
        self.assertIn("It is rated already, 7.1 / 12 (59.2%).", dlg.get_body())
        self.respond("replace")
        ui.wait_for(lambda: (self.results_folder() / "2026-12-08T13-02-11Z.txt").read_bytes() == other, "replaced")
        ui.wait_for(lambda: self.aw.review_page is not None and self.aw.review_page.results is not None
                    and str(self.aw.review_page.results.total) == "7.5 / 12 (62.5%)", "the review of the new results")
        [kept] = [p for p in (self.results_folder() / "earlier").iterdir() if p.suffix == ".txt"]
        self.assertEqual(kept.read_bytes(), RESULTS)

    def test_remove_results_and_undo(self):
        trash = self.stand_in_trash()
        self.rated()
        self.import_results()
        self.respond("import")
        ui.wait_for(lambda: self.aw.review_page is not None and self.aw.review_page.results is not None,
                    "the review with the results")
        path = str(self.aw.review_page.attempt.path)
        self.aw.activate_action("win.remove-results", ui.GLib.Variant.new_string(path))
        ui.wait_for(lambda: self.aw.review_page is not None and self.aw.review_page.results is None,
                    "the review without the results")
        review = self.review()
        self.assertTrue((trash / "2026-12-08T13-02-11Z.txt").exists())
        self.assertFalse((self.results_folder() / "2026-12-08T13-02-11Z.json").exists())
        self.assertIn("Not rated yet", labels(review))
        self.assertTrue(review.summary_label.get_label().endswith("· not rated"))
        self.assertIn("Results moved to Trash", self.toasts())
        undo = next(w for w in ui.walk(self.aw.toasts) if isinstance(w, ui.Gtk.Button) and w.get_label() == "Undo")
        undo.emit("clicked")
        ui.wait_for(lambda: self.aw.review_page is not None and self.aw.review_page.results is not None,
                    "the results back in the review")
        self.assertEqual(self.aw.review_page.total_label.get_label(), "7.1 / 12 (59.2%)")

    def test_pasted_results(self):
        self.rated()
        self.aw.import_text(RESULTS.decode("utf-8"))
        idle()
        self.assertEqual(self.dialog().get_heading(), "Import These Results?")
        self.respond("import")
        ui.wait_for(lambda: (self.results_folder() / "2026-12-08T13-02-11Z.txt").exists(), "the results kept")
        ui.wait_for(lambda: self.aw.review_page is not None and self.aw.review_page.results is not None,
                    "the review with the results")
        self.assertEqual(self.aw.review_page.results.source, "")
