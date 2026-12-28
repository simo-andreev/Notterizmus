"""Taking a custom test (R37, phase 4): Start Attempt, each kind of question, the exam clock
and its messages, Finish, the review with the key, redo, discarding, resuming, drafts
merged from two computers, and the pages let go when they close. The clock runs on a
made-up time (attempt_page.NOW): no test waits for a real one (C7)."""
import json
import os
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path

from . import support as ui
from .test_custom_tests import FOLDER, CustomTestsBase, helpers, idle, labels
from .test_freeing import Watch

START = datetime(2026, 12, 8, 13, 2, 11, tzinfo=timezone.utc)


class TakingBase(CustomTestsBase):
    """An attempt on a made-up clock, and its helpers."""

    def setUp(self):
        from notterizmus.ui import attempt_page
        self.now = START
        saved = attempt_page.NOW
        attempt_page.NOW = lambda: self.now
        self.addCleanup(lambda: setattr(attempt_page, "NOW", saved))
        super().setUp()

    # -- helpers ----------------------------------------------------------------------

    def started(self):
        """A test imported and an attempt started on it: its page."""
        self.imported()
        self.aw.activate_action("win.start", None)
        return self.attempt()

    def attempt(self):
        ui.wait_for(lambda: self.aw.attempt_page is not None, "the attempt page")
        idle()
        page = self.aw.attempt_page
        ui.wait_for(lambda: ui.point_in(page, self.aw.nav) == (0, 0), "the attempt page to slide in")
        return page

    def review(self):
        ui.wait_for(lambda: self.aw.review_page is not None, "the review")
        idle()
        page = self.aw.review_page
        ui.wait_for(lambda: ui.point_in(page, self.aw.nav) == (0, 0), "the review to slide in")
        return page

    def later(self, seconds):
        self.now += timedelta(seconds=seconds)
        if self.aw.attempt_page is not None:
            self.aw.attempt_page.tick()

    def folder(self):
        return helpers().custom_tests_root() / FOLDER

    def draft(self):
        return json.loads((self.folder() / "draft.json").read_text(encoding="utf-8"))

    def saved(self, page):
        page.flush()
        idle()

    def answer_all(self, page):
        """Question 1 right, 2 wrong, 3 half right, 4 written; 72 s on question 1."""
        page.pick(1)
        self.later(72)
        page.step(1)
        page.pick(0)
        page.step(1)
        page.pick(1)
        page.step(1)
        page.view.get_buffer().set_text("Quorums of w + r > n nodes.")

    def finished(self, page):
        self.aw.activate_action("win.finish", None)
        return self.review()

    def stand_in_trash(self):
        from notterizmus.ui import assessments_window as module
        trash = Path(self.tmp.name) / "Trash"
        trash.mkdir()
        saved = module.trash_path, module.restore_from_trash
        self.addCleanup(lambda: setattr(module, "trash_path", saved[0]) or setattr(module, "restore_from_trash", saved[1]))

        def to_trash(path):
            shutil.move(str(path), trash / Path(path).name)

        def restore(path):
            src = trash / Path(path).name
            return src.exists() and bool(shutil.move(str(src), path))
        module.trash_path, module.restore_from_trash = to_trash, restore
        return trash


class TakingTestsTest(TakingBase):

    def test_start_writes_the_draft_and_shows_question_1_without_the_key(self):
        page = self.started()
        d = self.draft()
        self.assertEqual(datetime.fromisoformat(d["started"]), START)
        self.assertEqual(d["scoring"], "right 2, wrong -1, floor -1")
        self.assertEqual(page.title.get_subtitle(), "Attempt 1")
        self.assertEqual(page.clock_label.get_label(), "15:00 left")
        self.assertEqual(page.heading.get_label(), "Question 1 of 4 · a/b/c/d · 1 point")
        self.assertEqual(page.about.get_label(), "About 1 min 15 s")
        self.assertEqual([b.get_child().get_label() for _l, b in page.buttons],
                         ["a) Monotonic reads", "b) Read-after-write consistency", "c) Consistent prefix reads",
                          "d) Eventual consistency"])
        self.assertEqual(page.cost.get_label(), "A wrong pick costs half the question's points.")
        shown = " ".join(labels(page))
        for key in ("Correct", "Explanation", "read-your-writes", "Sample answer"):
            self.assertNotIn(key, shown)

    def test_each_kind_of_question_is_answered_with_keys_and_saved(self):
        page = self.started()
        page.focus_answer()
        ui.real_key("b")
        self.assertEqual([b.get_active() for _l, b in page.buttons], [False, True, False, False])
        ui.real_key("c")  # a/b/c/d: picking another leaves only it
        self.assertEqual([b.get_active() for _l, b in page.buttons], [False, False, True, False])
        page.clear_choice()
        self.assertEqual([b.get_active() for _l, b in page.buttons], [False] * 4)
        ui.real_key("2")
        self.later(72)
        page.step(2)
        self.assertEqual(page.hint.get_label(), "Select all that apply")
        self.assertEqual(page.cost.get_label(), "A wrong tick costs half what a right one earns.")
        ui.real_key("b")
        ui.real_key("c")
        ui.real_key("a")
        ui.real_key("a")  # ticked, then not
        self.assertEqual([b.get_active() for _l, b in page.buttons], [False, True, True, False])
        page.step(1)
        self.assertTrue(page.view.has_focus())
        ui.real_type("ab")  # in the answer box, letters are typed, not picks
        self.assertEqual(page.view.get_buffer().get_text(*page.view.get_buffer().get_bounds(), False), "ab")
        self.later(5)
        self.saved(page)
        d = self.draft()
        self.assertEqual({n: (a.get("chosen"), a.get("text")) for n, a in d["answers"].items()},
                         {"1": (["b"], None), "3": (["b", "c"], None), "4": (None, "ab")})
        self.assertEqual((d["times"]["1"], d["times"]["4"]), (72, 5))
        self.assertEqual([page.rows[n].done.get_visible() for n in (1, 2, 3, 4)], [True, False, True, True])

    def test_the_clock_turns_yellow_and_red_with_one_message_each(self):
        from notterizmus.ui.assessments_window import AssessmentsWindow
        front, told = {"on": True}, []
        saved = AssessmentsWindow._in_front, AssessmentsWindow.toast
        AssessmentsWindow._in_front = lambda win: front["on"]
        AssessmentsWindow.toast = lambda win, msg, *a, **k: told.append(msg) or saved[1](win, msg, *a, **k)
        self.addCleanup(lambda: setattr(AssessmentsWindow, "_in_front", saved[0])
                        or setattr(AssessmentsWindow, "toast", saved[1]))
        page = self.started()
        self.later(719)
        self.assertEqual(page.clock_label.get_label(), "3:01 left")
        self.assertIn("result-good", page.clock_label.get_css_classes())
        self.assertNotIn("3 minutes left", told)
        self.later(1)
        self.assertEqual(page.clock_label.get_label(), "3:00 left")
        self.assertIn("result-partial", page.clock_label.get_css_classes())
        self.assertEqual(page.clock_label.get_tooltip_text(), "3 minutes left, yellow")
        self.assertEqual(told[-1], "3 minutes left")
        self.later(30)
        front["on"] = False  # the window isn't in front when it turns red: the message waits
        self.later(151)
        self.assertEqual(page.clock_label.get_label(), "+0:01 over")
        self.assertIn("result-poor", page.clock_label.get_css_classes())
        self.assertNotIn("Time's up; the clock keeps counting", told)
        front["on"] = True
        self.aw.front_changed()
        self.assertEqual(told[-1], "Time's up; the clock keeps counting")
        self.later(3600)
        self.assertEqual(page.clock_label.get_label(), "+1:00:01 over")
        self.assertEqual([m for m in told if m in ("3 minutes left", "Time's up; the clock keeps counting")],
                         ["3 minutes left", "Time's up; the clock keeps counting"], "one message each")

    def test_finishing_with_unanswered_questions_asks_first(self):
        page = self.started()
        page.pick(1)
        self.aw.activate_action("win.finish", None)
        dlg = self.dialog()
        self.assertEqual(dlg.get_heading(), "Finish This Attempt?")
        self.assertTrue(dlg.get_body().startswith("3 questions have no answer."))
        self.respond("cancel")
        self.assertIs(self.aw.attempt_page, page)
        self.assertTrue((self.folder() / "draft.json").exists())
        self.aw.activate_action("win.finish", None)
        self.respond("finish")
        self.review()
        self.assertFalse((self.folder() / "draft.json").exists())
        (done,) = list((self.folder() / "attempts").iterdir())
        self.assertEqual(done.name, "2026-12-08T13-02-11Z.json")

    def test_the_review_shows_the_key_and_the_scores(self):
        page = self.started()
        self.answer_all(page)
        self.later(1228)  # 21:40 in all
        review = self.finished(page)
        self.assertEqual(review.time_label.get_label(), "21:40")
        self.assertIn("result-poor", review.time_label.get_css_classes())
        self.assertEqual(review.summary_label.get_label(), "of 15 min · red · choices 1.5 / 4 · not rated")
        shown = labels(review)
        for text in ("Score 1 / 1", "Score -0.5 / 1", "Score 1 / 2", "Sample Answer", "Key Points", "Not rated yet",
                     "Quorums of w + r > n nodes."):
            self.assertIn(text, shown)
        self.assertEqual(shown.count("Right"), 2)    # 1b, 3b
        self.assertEqual(shown.count("Wrong"), 1)    # 2a
        self.assertEqual(shown.count("Missed"), 2)   # 2b, 3c
        self.assertTrue(any(t.startswith("Read-after-write (read-your-writes)") for t in shown))

    def test_the_review_marks_a_question_that_took_over_one_and_a_half_times_as_long(self):
        page = self.started()
        page.pick(1)
        self.later(120)  # question 1 suggests 1 min 15 s
        page.step(1)
        self.later(60)  # question 2 also: 60 s is within it
        page.step(1)
        self.aw.activate_action("win.finish", None)
        self.respond("finish")
        shown = labels(self.review())
        self.assertIn("Took 2 min · suggested 1 min 15 s · over 1.5 times as long", shown)
        self.assertIn("Took 1 min · suggested 1 min 15 s", shown)

    def test_redo_and_the_reviews_wait_while_an_attempt_is_in_progress(self):
        page = self.started()
        self.answer_all(page)
        self.finished(page)
        self.aw.nav.pop_to_page(self.aw.test_page)
        ui.wait_for(lambda: self.aw.review_page is None, "back on the test page")
        idle()
        test_page = self.aw.test_page
        ui.wait_for(lambda: len(test_page._rows) == 1, "the finished attempt listed")
        row = test_page._rows[0]
        self.assertEqual(row.get_subtitle(), "1:12 of 15 min, green · choices 1.5 / 4 · not rated")
        self.assertEqual(test_page.start.get_label(), "Start Attempt")
        self.later(3600)
        self.aw.activate_action("win.start", None)
        again = self.attempt()
        self.assertEqual(again.title.get_subtitle(), "Attempt 2")
        self.assertEqual(again.clock_label.get_label(), "15:00 left")
        self.aw.nav.pop_to_page(test_page)
        ui.wait_for(lambda: self.aw.attempt_page is None, "back on the test page")
        idle()
        self.assertEqual(test_page.start.get_label(), "Resume Attempt")
        self.assertFalse(test_page._rows[0].get_sensitive(), "the reviews wait (D5)")
        self.aw.open_review(test_page._rows[0].attempt)
        idle()
        self.assertIsNone(self.aw.review_page)

    def test_discard_and_undo(self):
        trash = self.stand_in_trash()
        page = self.started()
        page.pick(1)
        self.aw.activate_action("win.discard", None)
        ui.wait_for(lambda: not (self.folder() / "draft.json").exists(), "the draft to go to the Trash")
        idle()
        self.assertTrue((trash / "draft.json").exists())
        self.assertIsNone(self.aw.attempt_page)
        self.assertEqual(self.aw.test_page.start.get_label(), "Start Attempt")
        self.assertIn("Attempt discarded", self.toasts())
        undo = next(w for w in ui.walk(self.aw.toasts) if isinstance(w, ui.Gtk.Button) and w.get_label() == "Undo")
        undo.emit("clicked")
        ui.wait_for(lambda: (self.folder() / "draft.json").exists(), "the draft back")
        idle()
        ui.wait_for(lambda: self.aw.test_page.start.get_label() == "Resume Attempt", "Resume Attempt")
        self.assertEqual(self.draft()["answers"]["1"]["chosen"], ["b"])

    def test_reopening_goes_straight_back_into_the_attempt(self):
        page = self.started()
        page.pick(1)
        self.later(100)
        self.aw.close()  # the draft is written as the window closes
        ui.wait_for(lambda: self.win._assessments is None, "the window to close")
        self.later(0)
        self.aw = self.win.assessments_window()
        ui._watch_input(self.aw)
        idle()
        row = next(r for r in self.rows() if r.get_title() == "Replication and Partitioning")
        self.assertEqual(row.get_subtitle(), "Test · chapters 5, 6 · 4 questions · 15 min · in progress, 13:20 left")
        self.aw.open_test_row(row)
        page = self.attempt()
        self.assertEqual(page.clock_label.get_label(), "13:20 left")
        self.assertEqual([b.get_active() for _l, b in page.buttons], [False, True, False, False])
        self.assertEqual(self.draft()["times"]["1"], 100)

    def test_a_draft_changed_on_another_computer_is_merged(self):
        page = self.started()
        page.pick(1)
        self.saved(page)
        d = self.draft()  # the other computer: an answer to question 4, and its start a minute earlier
        d["answers"]["4"] = {"text": "From the laptop.", "edited": "2026-12-08T13:03:00+00:00"}
        d["started"] = "2026-12-08T13:01:11+00:00"
        path = self.folder() / "draft.json"
        path.write_text(json.dumps(d), encoding="utf-8")
        st = path.stat()  # (changed, even within the clock's resolution)
        os.utime(path, ns=(st.st_atime_ns, st.st_mtime_ns + 1_000_000_000))
        self.aw.toasts.dismiss_all()
        page.step(2)
        page.pick(1)
        self.saved(page)
        self.assertIn("Merged 1 answer changed on another computer into this attempt.", self.toasts())
        self.assertEqual(page.clock_label.get_label(), "14:00 left")
        page.step(1)
        buf = page.view.get_buffer()
        self.assertEqual(buf.get_text(*buf.get_bounds(), False), "From the laptop.")
        d = self.draft()
        self.assertEqual({n: a.get("chosen") or a.get("text") for n, a in d["answers"].items()},
                         {"1": ["b"], "3": ["b"], "4": "From the laptop."})

    def test_export_and_copy_the_answers_of_a_finished_attempt(self):
        """E1–E4: the file passes the checker, its folder is remembered, and the clipboard
        has the same text; not while another attempt is in progress."""
        from notterizmus import custom_test_txt as ct
        from notterizmus.ui.assessments_window import AssessmentsWindow
        asked = []
        saved = AssessmentsWindow._choose_answers_file
        AssessmentsWindow._choose_answers_file = lambda win, text, name: asked.append((text, name))
        self.addCleanup(lambda: setattr(AssessmentsWindow, "_choose_answers_file", saved))
        page = self.started()
        self.answer_all(page)
        self.later(60)
        review = self.finished(page)
        path = str(review.attempt.path)
        self.aw.activate_action("win.export-answers", ui.GLib.Variant.new_string(path))
        ui.wait_for(lambda: asked, "the save dialog")
        text, name = asked[0]
        local = START.astimezone()
        self.assertEqual(name, f"Replication and Partitioning - answers {local:%Y-%m-%d %H%M}.txt")
        answers = ct.parse(text.encode("utf-8"))
        self.assertEqual((answers.kind, answers.attempt_id, answers.attempt_number, str(answers.choice_score)),
                         ("answers", "2026-12-08T13:02:11Z", 1, "1.5 / 4"))
        self.assertEqual([q.chosen for q in answers.questions[:3]], [("b",), ("a",), ("b",)])
        target = Path(self.tmp.name) / "out" / name
        target.parent.mkdir()
        self.aw.write_answers(ui.Gio.File.new_for_path(str(target)), text)
        ui.wait_for(target.exists, "the answers file")
        idle()
        self.assertEqual(target.read_text(encoding="utf-8"), text)
        self.assertEqual(self.aw.state["answers_folder"], str(target.parent))
        self.aw.activate_action("win.copy-answers", ui.GLib.Variant.new_string(path))
        idle()
        self.assertEqual(ui.clipboard("text/plain;charset=utf-8"), text)
        self.aw.nav.pop_to_page(self.aw.test_page)
        ui.wait_for(lambda: self.aw.review_page is None, "back on the test page")
        self.aw.activate_action("win.start", None)
        self.attempt()
        asked.clear()
        self.aw.export_answers(Path(path))
        idle()
        self.assertEqual(asked, [], "not while another attempt is in progress (E4)")

    def test_rate_with_claude_rates_a_finished_attempt_once_and_shows_it_in_the_review(self):
        """R38's F2, W1, W4, B2: a test's attempt with open questions, rated once (S5 is
        for practice), its results in the review."""
        import sys
        from notterizmus.ui.rater import RATER
        self.addCleanup(RATER.cancel)
        rules = self.aw.rules
        saved = dict(rules.data["rater"])
        self.addCleanup(lambda: rules.data.__setitem__("rater", saved))
        wrapper = Path(self.tmp.name) / "claude"
        go = Path(self.tmp.name) / "go"  # the rating waits for it, so it can't end before the bar is looked at
        wrapper.write_text(f'#!/bin/sh\ncase "$1" in --version|auth) ;; '
                           f'*) while [ ! -e "{go}" ]; do sleep 0.05; done ;; esac\n'
                           f'exec "{sys.executable}" "{Path(__file__).resolve().parents[1]}/fixtures/'
                           f'fake-claude" rate "$@"\n')
        wrapper.chmod(0o755)
        rules.data["rater"]["command"] = str(wrapper)
        page = self.started()
        self.answer_all(page)
        review = self.finished(page)
        items = [w.get_menu_model() for w in ui.walk(review) if isinstance(w, ui.Gtk.MenuButton)]
        labels_ = [m.get_item_attribute_value(i, "label", None).get_string() for m in items for i in range(m.get_n_items())]
        self.assertEqual(labels_[0], "Rate with Claude…")
        path = str(review.attempt.path)
        self.aw.activate_action("win.rate-test", ui.GLib.Variant.new_string(path))
        ui.wait_for(lambda: isinstance(self.aw.get_visible_dialog(), ui.Adw.AlertDialog), "W1")
        self.assertEqual(self.dialog().get_body(), "Claude Code will rate your 1 answer as you@example.com. It sends the "
                                                   "questions, the sample answers and your answers to Claude. A rating "
                                                   "takes a few minutes and counts toward your Claude plan's usage.")
        self.respond("rate")
        self.assertTrue(review.bar.get_visible(), "W4, in the review")
        go.touch()
        ui.wait_for(lambda: not RATER.running, "the rating", timeout=30)
        stored = self.folder() / "results" / f"{Path(path).stem}.txt"
        ui.wait_for(stored.exists, "the results stored")
        self.assertTrue(review.released or not review.bar.get_visible())
        ui.wait_for(lambda: self.aw.review_page is not None and self.aw.review_page.results is not None,
                    "the review read again with its results")
        self.assertIn("Half of the key points; add the rest.", labels(self.aw.review_page))

    def test_ctrl_space_completes_an_open_answer(self):
        page = self.started()
        page.show_question(4)
        page.view.get_buffer().set_text("quorumsize quor")
        buf = page.view.get_buffer()
        buf.place_cursor(buf.get_end_iter())
        page.focus_answer()
        ui.wait_for(page.view.has_focus, "the answer's editor")
        ui.real_key("space", ctrl=True)
        first = ui.menu_choices(page.view._assist_pop)[0]
        self.assertEqual(first[:2], ("1", "quorumsize"))
        ui.real_key("1")
        ui.wait_for(lambda: page._text(4) == "quorumsize quorumsize", "the completion to be picked")

    def test_the_pages_are_freed_when_they_close(self):
        page = self.started()
        self.answer_all(page)
        page.view.show_assist()  # (Ctrl+Space's popup holds neither once closed)
        page.view._assist_pop.popdown()
        ui.wait_for(lambda: page.view._assist_pop is None, "the popup to close")
        w = Watch()
        w.add("the attempt page", page)
        w.add("its answer view", page.view)
        page = None
        review = self.finished(self.aw.attempt_page)
        w.add("the review", review)
        w.add("the test page", self.aw.test_page)
        review = None
        self.to_list()
        w.wait(self)
