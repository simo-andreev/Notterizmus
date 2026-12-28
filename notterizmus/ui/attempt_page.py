"""Taking a custom test (R37, A2–A9, C1–C6) in the Tests and Assessments window: the
attempt page, against the clock, and the review of a finished attempt.

The attempt page has the practice page's layout (assessment_page.py): the question list
beside the question, F9, Ctrl+PgUp / Ctrl+PgDn and the breakpoint for narrow windows. A
choice question has radio or check buttons, which the keys a–j (and 1–9, 0) pick while
the focus isn't in an answer box; an open one has the answer editor (answer_view.py).
Nothing of the key shows (A5). The draft is saved as the practice page saves an
assessment's: 800 ms after a change, on helpers.WORKER, and when the page or the window
goes, merged with another computer's changes (custom_tests.write_draft).

The clock (exam_clock.ExamClock) is shown in the header bar and asked what to show at
NOW(), which UI tests replace with a made-up time (C7). It is redrawn on the second of
the start, and the window says when it turns yellow and red (C4). How long each question
is on screen is added to the draft's times (C6)."""
from __future__ import annotations

from datetime import datetime, timezone

from gi.repository import Adw, Gdk, Gio, GLib, Gtk, Pango

from .. import assessments, custom_test_txt as ct, custom_tests as store, rating
from ..custom_tests import TestAnswer, TestAttempt
from ..exam_clock import ExamClock, clock_text, spoken
from ..spell import pick_language
from .answer_view import AnswerView, DraftBuffer, answer_words
from .assessment_page import LIST_MIN, LIST_WIDTH, SAVE_DELAY, _language_hints
from .helpers import WORKER, set_class, weak_handler
from .practice_scores import RatingBar, rate_button
from .richtext import Spelling
from .test_page import show_total

KINDS = {"single": "a/b/c/d", "multiple": "multiple choice", "open": "open"}
BRACKET_CLASS = {"green": "result-good", "yellow": "result-partial", "red": "result-poor"}
SLOW = 1.5  # a question that took this many times its suggested time is marked in the review (C6)


def NOW():
    """The time the clock and the question times go by: UI tests replace it (C7)."""
    return datetime.now(timezone.utc)


class TestDraftFile:
    """One test's draft.json, used only on WORKER's thread, as assessment_page.DraftFile:
    it knows the file as it last read or wrote it, so another computer's changes are merged."""

    def __init__(self, test, attempt):
        self.t, self.disk, self.base = test, attempt.disk, attempt.base

    def write(self, attempt):
        attempt.disk, attempt.base = self.disk, self.base
        store.write_draft(self.t, attempt, NOW())
        self.disk, self.base = attempt.disk, attempt.base
        return attempt

    def finish(self, attempt, test):
        attempt.disk, attempt.base = self.disk, self.base
        done = store.finish(self.t, attempt, test, NOW())
        self.disk = self.base = None
        return done


class QuestionRow(Gtk.ListBoxRow):
    """A question in the attempt's list: its number, its prompt, and whether it has an answer."""

    def __init__(self, question, **props):
        super().__init__(**props)
        self.number = question.number
        box = Gtk.Box(spacing=8, margin_top=4, margin_bottom=4)
        box.append(Gtk.Label(label=str(question.number), width_chars=2, xalign=1, valign=Gtk.Align.START,
                             css_classes=["dim-label", "numeric"]))
        box.append(Gtk.Label(label=" ".join(question.prompt.split()), xalign=0, hexpand=True,
                             ellipsize=Pango.EllipsizeMode.END))
        self.done = Gtk.Image(icon_name="object-select-symbolic", visible=False)
        box.append(self.done)
        self.set_child(box)
        self.set_answered(False)

    def set_answered(self, answered):
        self.done.set_visible(answered)
        state = "answered" if answered else "no answer yet"
        self.set_tooltip_text(f"Question {self.number}: {state}")
        self.update_property([Gtk.AccessibleProperty.DESCRIPTION], [state])


class AttemptPage(Adw.NavigationPage):
    __gtype_name__ = "NtzAttemptPage"

    def __init__(self, window, custom_test, test, attempt, number, chapters=()):
        """custom_test: the custom_tests.CustomTest; test: its custom_test_txt.Test, as the
        attempt was started on it; attempt: the TestAttempt in progress, as read; number:
        its number among the attempts; chapters: the test's linked chapters (their language
        checks the open answers when the test doesn't name one)."""
        super().__init__(title=test.title)  # (no tag, as for the test page)
        self.win, self.t, self.test, self.attempt = window, custom_test, test, attempt
        self.number = number
        self.questions = {q.number: q for q in test.questions}
        self.numbers = [q.number for q in test.questions]
        self.rule = attempt.rule()
        self.clock = ExamClock(attempt.started, test.target_time, test.yellow_from)
        self.file = TestDraftFile(custom_test, attempt)
        self.spelling = Spelling()
        self.chapters = chapters
        self.buffers = {}       # {question number: DraftBuffer}, for the open questions shown
        self.buttons = []       # the shown choice question's (letter, Gtk.CheckButton)
        self.seconds = {n: float(s) for n, s in attempt.times.items()}  # time on each question (C6)
        self.current = None
        self.released = False
        self.done = False       # finished or discarded: nothing more is written
        self._shown_at = None   # when the current question was shown, or its time last counted
        self._filling = False   # the option buttons are being set, not clicked
        self._bracket = self.clock.bracket(NOW())  # told of turning into this one, or past it on opening
        self._tick_src = self._save_src = None
        self._dirty = self._writing = self._again = False
        self._handlers = []
        tv = Adw.ToolbarView()
        tv.add_top_bar(self._build_header())
        self.list_pane, self.question_pane = self._build_list(), self._build_question()
        self.paned = Gtk.Paned(start_child=self.list_pane, end_child=self.question_pane, position=LIST_WIDTH,
                               resize_start_child=False, shrink_start_child=False, shrink_end_child=False)
        for obj, signal, method in ((self.list_pane, "notify::visible", self._list_shown),
                                    (window, "notify::focus-widget", self._keep_focus)):
            self._handlers.append((obj, obj.connect(signal, weak_handler(method))))
        tv.set_content(self.paned)
        self.narrow = Adw.Breakpoint.new(Adw.BreakpointCondition.parse("max-width: 720px or max-width: 720sp"))
        self.narrow.add_setter(self.list_pane, "visible", False)
        self.narrow.add_setter(self.question_pane, "visible", True)
        self.bin = Adw.BreakpointBin(child=tv, width_request=360, height_request=320)
        self.bin.add_breakpoint(self.narrow)
        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed", _key_pressed)
        self.bin.add_controller(keys)
        self.set_child(self.bin)
        for n in self.numbers:
            self.rows[n].set_answered(n in attempt.answered())
        self._find_language(chapters)
        self.show_question(self.numbers[0])
        self.tick()

    # -- building ---------------------------------------------------------------------

    def _build_header(self):
        header = Adw.HeaderBar()
        self.title = Adw.WindowTitle(title=self.test.title, subtitle=f"Attempt {self.number}")
        header.set_title_widget(self.title)
        header.pack_start(Gtk.ToggleButton(icon_name="sidebar-show-symbolic", tooltip_text="Questions (F9)",
                                           action_name="win.sidebar"))
        menu = Gio.Menu()
        menu.append("Discard Attempt", "win.discard")
        header.pack_end(Gtk.MenuButton(icon_name="open-menu-symbolic", menu_model=menu, tooltip_text="Menu"))
        header.pack_end(Gtk.Button(label="Finish Attempt", action_name="win.finish",
                                   tooltip_text="Stop the clock, score the choice questions and see the answers"))
        self.clock_label = Gtk.Label(css_classes=["numeric", "result-score"], valign=Gtk.Align.CENTER)
        header.pack_end(self.clock_label)
        return header

    def _build_list(self):
        self.list = Gtk.ListBox(selection_mode=Gtk.SelectionMode.SINGLE, css_classes=["navigation-sidebar"])
        self.rows = {}
        for q in self.test.questions:
            self.rows[q.number] = row = QuestionRow(q)
            self.list.append(row)
        self.list.connect("row-selected", _row_selected)
        self.list.connect("row-activated", _row_activated)
        return Gtk.ScrolledWindow(child=self.list, hscrollbar_policy=Gtk.PolicyType.NEVER, width_request=LIST_MIN,
                                  css_classes=["sidebar-pane", "assessment-questions"])

    def _build_question(self):
        area = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin_top=18, margin_bottom=24,
                       margin_start=18, margin_end=18)
        self.heading = Gtk.Label(xalign=0, css_classes=["dim-label", "caption-heading"])
        self.about = Gtk.Label(xalign=0, css_classes=["dim-label", "caption"])
        self.prompt = Gtk.Label(xalign=0, wrap=True, wrap_mode=Pango.WrapMode.WORD_CHAR, selectable=True,
                                css_classes=["title-4"])
        self.hint = Gtk.Label(xalign=0, css_classes=["dim-label"])
        self.options = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.cost = Gtk.Label(xalign=0, wrap=True, css_classes=["dim-label", "caption"])
        self.clear = Gtk.Button(label="Clear Choice", halign=Gtk.Align.START)
        self.clear.connect("clicked", _clear_clicked)
        self.view = AnswerView(self.spelling, self.words, wrap_mode=Gtk.WrapMode.WORD_CHAR, top_margin=10, bottom_margin=10,
                               left_margin=12, right_margin=12)
        self.view.update_property([Gtk.AccessibleProperty.LABEL], ["Your answer"])
        self.editor = Gtk.ScrolledWindow(child=self.view, min_content_height=200, max_content_height=460,
                                         propagate_natural_height=True, hscrollbar_policy=Gtk.PolicyType.NEVER,
                                         css_classes=["assessment-answer"])
        under = Gtk.Box(spacing=12)
        self.counts = Gtk.Label(xalign=0, hexpand=True, css_classes=["dim-label", "caption", "numeric"])
        self.saved = Gtk.Label(xalign=1, css_classes=["dim-label", "caption"])
        under.append(self.counts)
        under.append(self.saved)
        steps = Gtk.Box(spacing=8, margin_top=6)
        prev_btn = Gtk.Button(action_name="win.prev-question", tooltip_text="Previous question (Ctrl+PgUp)")
        prev_btn.set_child(Adw.ButtonContent(icon_name="go-previous-symbolic", label="Previous"))
        next_btn = Gtk.Button(action_name="win.next-question", tooltip_text="Next question (Ctrl+PgDn)")
        next_btn.set_child(Adw.ButtonContent(icon_name="go-next-symbolic", label="Next"))
        steps.append(prev_btn)
        steps.append(Gtk.Box(hexpand=True))
        steps.append(next_btn)
        for w in (self.heading, self.about, self.prompt, self.hint, self.options, self.cost, self.clear, self.editor,
                  under, steps):
            area.append(w)
        self.scroller = Gtk.ScrolledWindow(child=Adw.Clamp(maximum_size=860, tightening_threshold=600, child=area),
                                           hscrollbar_policy=Gtk.PolicyType.NEVER, vexpand=True)
        return self.scroller

    # -- questions --------------------------------------------------------------------

    def show_question(self, number):
        if number not in self.questions:
            return
        self._count_time()
        self.current = number
        q = self.questions[number]
        points = ct.format_number(q.points)
        self.heading.set_label(f"Question {self.numbers.index(number) + 1} of {len(self.numbers)} · {KINDS[q.type]} · "
                               f"{points} point{'' if points == '1' else 's'}")
        self.about.set_label(f"About {ct.format_duration(q.suggested_time)}" if q.suggested_time else "")
        self.about.set_visible(bool(q.suggested_time))
        self.prompt.set_label(q.prompt)
        self._fill_options(q)
        if q.is_choice:
            cost = store.describe_wrong(self.rule, q.type)
            self.cost.set_label(cost or "")
            self.cost.set_visible(cost is not None)
        else:
            self.cost.set_visible(False)
            self.view.set_buffer(self._buffer(number))
            self._show_counts(self._text(number))
        self.hint.set_label("Select all that apply" if q.type == "multiple" else "")
        self.hint.set_visible(q.type == "multiple")
        self.clear.set_visible(q.type == "single")
        self.editor.set_visible(not q.is_choice)
        self.counts.set_visible(not q.is_choice)
        if self.list.get_selected_row() is not self.rows[number]:
            self.list.select_row(self.rows[number])
        self.scroller.get_vadjustment().set_value(0)
        self.win.update_actions()

    def step(self, delta):
        """Ctrl+PgUp / Ctrl+PgDn: the previous or next question."""
        if self.current is None:
            return
        i = self.numbers.index(self.current) + delta
        if 0 <= i < len(self.numbers):
            self.show_question(self.numbers[i])
            self.focus_answer()

    def focus_answer(self):
        if self.questions[self.current].is_choice:
            chosen = next((b for _l, b in self.buttons if b.get_active()), None)
            target = chosen or (self.buttons[0][1] if self.buttons else None)
            if target is not None:
                target.grab_focus()
        else:
            self.view.grab_focus()

    def _fill_options(self, q):
        while (child := self.options.get_first_child()) is not None:
            self.options.remove(child)
        self.buttons = []
        self.options.set_visible(q.is_choice)
        if not q.is_choice:
            return
        chosen = set(self.attempt.answer(q.number).chosen or ())
        self._filling = True
        group = None
        for option in q.options:
            label = Gtk.Label(label=f"{option.letter}) {option.text}", xalign=0, wrap=True,
                              wrap_mode=Pango.WrapMode.WORD_CHAR)
            button = Gtk.CheckButton(child=label)
            if q.type == "single":
                if group is None:
                    group = button
                else:
                    button.set_group(group)
            button.set_active(option.letter in chosen)
            button.connect("toggled", _option_toggled)
            self.options.append(button)
            self.buttons.append((option.letter, button))
        self._filling = False

    def pick(self, index):
        """A key a–j or 1–9, 0: pick that option (a/b/c/d), or tick or untick it."""
        q = self.questions.get(self.current)
        if q is None or not q.is_choice or not 0 <= index < len(self.buttons):
            return False
        button = self.buttons[index][1]
        button.set_active(True if q.type == "single" else not button.get_active())
        return True

    def clear_choice(self):
        for _letter, button in self.buttons:
            button.set_active(False)

    def options_changed(self):
        if self._filling or self.current is None:
            return
        chosen = tuple(letter for letter, button in self.buttons if button.get_active())
        self.attempt.answers.setdefault(self.current, TestAnswer()).chosen = chosen
        self._answer_changed(self.current)

    def _buffer(self, number):
        buf = self.buffers.get(number)
        if buf is None:
            buf = self.buffers[number] = DraftBuffer(number, self.attempt.answer(number).text)
            self._handlers.append((buf, buf.connect("changed", weak_handler(self._typed))))
        return buf

    def _text(self, number):
        buf = self.buffers.get(number)
        return buf.get_text(*buf.get_bounds(), False) if buf is not None else self.attempt.answer(number).text

    def words(self):
        """What Ctrl+Space completes an open answer from (answer_words)."""
        texts = [q.prompt for q in self.test.questions if q.prompt]
        texts += [self._text(q.number) for q in self.test.questions if not q.is_choice]
        return answer_words(texts, [ch.path for ch in self.chapters], self.win.book_words)

    def _typed(self, buf):
        text = buf.get_text(*buf.get_bounds(), False)
        self.attempt.answers.setdefault(buf.number, TestAnswer()).text = text
        if buf.number == self.current:
            self._show_counts(text)
        self._answer_changed(buf.number)

    def _answer_changed(self, number):
        self.rows[number].set_answered(self.attempt.answer(number).answered())
        self._dirty = True
        self._schedule_save()

    def _show_counts(self, text):
        words = assessments.count_words(text)
        self.counts.set_label(f"{words} word{'s' if words != 1 else ''} · "
                              f"{len(text)} character{'s' if len(text) != 1 else ''}")

    def unanswered(self):
        return [n for n in self.numbers if not self.attempt.answer(n).answered()]

    # -- the clock ----------------------------------------------------------------------

    def tick(self):
        """Show the clock at NOW(), say so if it turned yellow or red, and come back on the
        next second of the start."""
        if self.released:
            return GLib.SOURCE_REMOVE
        now = NOW()
        bracket = self.clock.bracket(now)
        self.clock_label.set_label(self.clock.text(now))
        description = self.clock.description(now)
        self.clock_label.set_tooltip_text(description[:1].upper() + description[1:])
        self.clock_label.update_property([Gtk.AccessibleProperty.DESCRIPTION], [description])
        for b, css in BRACKET_CLASS.items():
            set_class(self.clock_label, css, b == bracket)
        set_class(self.clock_label, "result-score", bracket in BRACKET_CLASS)
        if bracket != self._bracket:
            order = ("none", "green", "yellow", "red")
            if order.index(bracket) > order.index(self._bracket):
                self.win.tell(self.clock.message(bracket))
            self._bracket = bracket
        if self._tick_src:
            GLib.source_remove(self._tick_src)
        self._tick_src = GLib.timeout_add(max(1, int(self.clock.next_tick(now) * 1000) + 5), weak_handler(self._ticked))
        return GLib.SOURCE_REMOVE

    def _ticked(self):
        self._tick_src = None
        return self.tick()

    def set_started(self, started):
        """A merge brought the other computer's earlier start (A4)."""
        if started != self.clock.started:
            self.clock = ExamClock(started, self.test.target_time, self.test.yellow_from)
            self.tick()

    def _count_time(self):
        """Add the time the current question has been on screen to its total (C6)."""
        now = NOW()
        if self.current is not None and self._shown_at is not None:
            spent = max(0.0, (now - self._shown_at).total_seconds())
            self.seconds[self.current] = self.seconds.get(self.current, 0.0) + spent
            if int(self.seconds[self.current]) != int(self.seconds[self.current] - spent):
                self._dirty = True
        self._shown_at = now

    # -- spelling -----------------------------------------------------------------------

    def _find_language(self, chapters):
        """The test's language, else its first chapter's, else its own text's (A3)."""
        own = " ".join(t for q in self.test.questions for t in (q.prompt, q.sample_answer) if t)
        if self.test.language:
            want = self.test.language.lower().replace("-", "_")
            tag = next((tag for tag in self.win.languages if tag.lower() == want), None) or \
                next((tag for tag in self.win.languages if tag.lower().startswith(want.split("_")[0])), None)
            if tag is not None:
                self._language_found((tag, own))
                return
        if chapters:
            WORKER.run(lambda path=chapters[0].path: _language_hints(path, own),
                       done=self._language_found, failed=lambda _e: self._language_found((None, own)))
            return
        self._language_found((None, own))

    def _language_found(self, hints):
        if self.released:
            return
        wanted, text = hints
        speller = self.win.speller
        self.spelling.speller = speller
        if speller.available:
            speller.set_language(pick_language(wanted, text, self.win.languages, self.win.spell_lang))
        self.spelling_changed()

    def spelling_changed(self):
        self.spelling.enabled = self.win.spell_on and self.spelling.speller is not None
        self.view.recheck_spelling()

    # -- saving -------------------------------------------------------------------------

    def snapshot(self):
        """The attempt with the editors' text and the time so far, as plain data for the worker."""
        self._count_time()
        answers = {n: TestAnswer(a.chosen, a.text, dict(a.extra)) for n, a in self.attempt.answers.items()}
        for n in self.buffers:
            answers.setdefault(n, TestAnswer()).text = self._text(n)
        a = self.attempt
        return TestAttempt(started=a.started, scoring=a.scoring, test_sha256=a.test_sha256, answers=answers,
                           times={n: int(s) for n, s in self.seconds.items() if int(s)}, lost=list(a.lost),
                           format=a.format, extra=dict(a.extra))

    def _schedule_save(self):
        if self._save_src:
            GLib.source_remove(self._save_src)
        self._save_src = GLib.timeout_add(SAVE_DELAY, weak_handler(self._autosave))
        self.saved.set_label("Saving…")

    def _autosave(self):
        self._save_src = None
        self.save()
        return GLib.SOURCE_REMOVE

    def save(self):
        if self._save_src:
            GLib.source_remove(self._save_src)
            self._save_src = None
        if not self._dirty:
            return
        if self._writing:
            self._again = True
            return
        self._write()

    def _write(self):
        snapshot = self.snapshot()
        self._dirty = False
        self._writing = True
        typed = {n: a.text for n, a in snapshot.answers.items()}
        return WORKER.run(lambda f=self.file, s=snapshot: f.write(s), done=lambda s, t=typed: self._saved(s, t),
                          failed=self._save_failed)

    def flush(self, wait=False):
        """Write the draft now, with the time so far: when the page goes, when the window
        closes. wait: block until it is written, raising OSError if it couldn't be."""
        if self._save_src:
            GLib.source_remove(self._save_src)
            self._save_src = None
        future = None
        if not self.released and not self.done:
            self._count_time()
            future = self._write()
        if wait:
            if future is not None:
                future.result()
            WORKER.wait()

    def _saved(self, written, typed):
        self._writing = False
        if self.released:
            return
        for n, seconds in written.times.items():  # (a merge keeps each question's longer time)
            if seconds > int(self.seconds.get(n, 0)):
                self.seconds[n] = float(seconds)
        self.attempt.lost = written.lost
        if written.merged_in:
            self._merge_in(written.merged_in, typed)
            self.win.toast(f"Merged {len(written.merged_in)} answer{'s' if len(written.merged_in) != 1 else ''} "
                           "changed on another computer into this attempt.")
        if written.started != self.attempt.started:
            self.attempt.started, self.attempt.scoring = written.started, written.scoring
            self.rule = self.attempt.rule()
            self.set_started(written.started)
        if self._again:
            self._again = False
            self.save()
        elif not self._dirty and not self._save_src:
            self.saved.set_label("Saved")

    def _merge_in(self, merged_in, typed):
        for n, answer in merged_in.items():
            mine = self.attempt.answers.setdefault(n, TestAnswer())
            mine.chosen = answer.chosen
            buf = self.buffers.get(n)
            if buf is None:
                mine.text = answer.text
            elif buf.get_text(*buf.get_bounds(), False) == typed.get(n, "") != answer.text:
                buf.begin_user_action()
                buf.set_text(answer.text)
                buf.end_user_action()
            self.rows[n].set_answered(mine.answered())
        q = self.questions.get(self.current)
        if q is not None and q.is_choice and self.current in merged_in:
            self._fill_options(q)

    def _save_failed(self, error):
        self._writing = self._again = False
        self._dirty = True
        if not self.released:
            self.saved.set_label(f"Not saved: {getattr(error, 'strerror', None) or error}")

    # -- the list -----------------------------------------------------------------------

    def show_list(self, show):
        self.list_pane.set_visible(show)
        if self.bin.get_current_breakpoint() is self.narrow:
            self.question_pane.set_visible(not show)

    def _list_shown(self, pane, _pspec):
        action = self.win.lookup_action("sidebar")
        if action is not None:
            action.set_state(GLib.Variant.new_boolean(pane.get_visible()))
        self._keep_focus()

    def _keep_focus(self, *_):
        # As on the practice page: the focus leaves a hidden side for the side shown.
        if self.win.get_focus() is not self.paned or (self.list_pane.get_visible()
                                                       and self.question_pane.get_visible()):
            return
        if self.question_pane.get_visible():
            self.focus_answer()
        elif (row := self.list.get_selected_row()) is not None:
            row.grab_focus()

    # -- going --------------------------------------------------------------------------

    def release(self):
        """The page is gone: let go of its widgets (R29). Call flush() first."""
        if self.released:
            return
        self.released = True
        for src in (self._save_src, self._tick_src):
            if src:
                GLib.source_remove(src)
        self._save_src = self._tick_src = None
        self.view.stop()
        for obj, handler in self._handlers:
            obj.disconnect(handler)
        self._handlers = []
        self.buffers.clear()
        self.buttons = []
        self.set_child(None)
        self.paned = self.list_pane = self.question_pane = self.bin = self.narrow = self.list = self.rows = None
        self.view = self.editor = self.scroller = self.options = self.clock_label = self.title = None
        self.heading = self.about = self.prompt = self.hint = self.cost = self.clear = self.counts = self.saved = None
        self.win = None


class ReviewPage(Adw.NavigationPage):
    """A finished attempt and the key (A7): each question's answer, marked against the
    right options, the explanation and the score, or the sample answer and key points;
    with its results, once imported (G5): the total, each score, the feedback and what to
    learn."""
    __gtype_name__ = "NtzReviewPage"

    def __init__(self, test, attempt, results=None):
        """test: the custom_test_txt.Test the attempt was taken on; attempt: a finished
        TestAttempt; results: its custom_tests.StoredResults, or None."""
        # No tag: a review replaced by another is still sliding out as the next comes in.
        super().__init__(title=f"{test.title}: Attempt {attempt.number or ''}".rstrip())
        self.test, self.attempt, self.results = test, attempt, results
        self.released = False
        tv = Adw.ToolbarView()
        header = Adw.HeaderBar()
        self.title = Adw.WindowTitle(title=test.title, subtitle=f"Attempt {attempt.number}" if attempt.number else "")
        header.set_title_widget(self.title)
        self.bar = None
        if attempt.path is not None:
            menu = Gio.Menu()
            items = []
            if any(not q.is_choice for q in test.questions) and not rating.confined():  # (R38's F2, D11)
                items.append(("Rate Again with Claude…" if results is not None else "Rate with Claude…",
                              "win.rate-test"))
            items += [("Export Answers…", "win.export-answers"), ("Copy Answers", "win.copy-answers")]
            if results is not None:
                items.append(("Remove Results", "win.remove-results"))
            for label, action in items:
                item = Gio.MenuItem.new(label, None)
                item.set_action_and_target_value(action, GLib.Variant.new_string(str(attempt.path)))
                menu.append_item(item)
            header.pack_end(Gtk.MenuButton(icon_name="open-menu-symbolic", menu_model=menu, tooltip_text="Menu"))
        tv.add_top_bar(header)
        if attempt.path is not None:
            self.bar = RatingBar(attempt.path)  # (W4)
            tv.add_top_bar(self.bar)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18, margin_top=18, margin_bottom=24,
                      margin_start=18, margin_end=18)
        self.summary = Gtk.Box(spacing=12)
        self.total_label = Gtk.Label(css_classes=["numeric", "result-score"], visible=False)
        self.time_label = Gtk.Label(css_classes=["numeric", "result-score"])
        self.summary_label = Gtk.Label(xalign=0, wrap=True, hexpand=True)
        self.summary.append(self.total_label)
        self.summary.append(self.time_label)
        self.summary.append(self.summary_label)
        box.append(self.summary)
        if attempt.path is not None and results is None and any(not q.is_choice for q in test.questions):
            box.append(rate_button(attempt.path, "Rate with Claude…", "win.rate-test", halign=Gtk.Align.START))
        self._fill_summary()
        self.learn = None
        if results is not None and results.doc.summary:
            self.learn = _block("What to Learn", results.doc.summary)
            box.append(self.learn)
        rated = {q.number: q for q in results.doc.questions} if results is not None else {}
        self.sections = []
        for q in test.questions:
            section = _review_section(q, attempt, rated.get(q.number), results is not None)
            self.sections.append(section)
            box.append(section)
        tv.set_content(Gtk.ScrolledWindow(child=Adw.Clamp(maximum_size=860, child=box),
                                          hscrollbar_policy=Gtk.PolicyType.NEVER))
        self.set_child(tv)

    def _fill_summary(self):
        a, test = self.attempt, self.test
        spent = a.time_spent() or 0
        bracket = ct.bracket(spent, test.target_time, test.yellow_from)
        self.time_label.set_label(clock_text(spent))
        for b, css in BRACKET_CLASS.items():
            set_class(self.time_label, css, b == bracket)
        set_class(self.time_label, "result-score", bracket in BRACKET_CLASS)
        words = f"{spoken(spent)}" + (f", {bracket}" if bracket != "none" else "")
        self.time_label.set_tooltip_text(f"Time spent: {words}")
        self.time_label.update_property([Gtk.AccessibleProperty.DESCRIPTION], [f"Time spent: {words}"])
        parts = [f"of {ct.format_duration(test.target_time)}" if test.target_time else "time spent"]
        if bracket != "none":
            parts[0] += f" · {bracket}"
        if a.choice_score:
            parts.append(f"choices {a.choice_score}")
        if self.results is not None:
            total, doc = self.results.total, self.results.doc
            self.total_label.set_label(str(total))
            show_total(self.total_label, total)
            rated = f"Rated {total}" + (f" on {store.day_and_time(doc.rated.at.astimezone(), time=False)}" if doc.rated is not None else "")
            self.total_label.set_tooltip_text(rated)
            self.total_label.update_property([Gtk.AccessibleProperty.DESCRIPTION], [rated])
            parts.append("rated" + (f" {store.day_and_time(doc.rated.at.astimezone(), time=False)}" if doc.rated is not None else ""))
        elif any(not q.is_choice for q in test.questions):
            parts.append("not rated")
        self.summary_label.set_label(" · ".join(parts))

    def rating_changed(self):
        """The app's run started, went on or ended (R38's W4)."""
        if not self.released and self.bar is not None:
            self.bar.update()

    def release(self):
        if self.released:
            return
        self.released = True
        self.set_child(None)
        self.sections = []
        self.summary = self.time_label = self.summary_label = self.title = self.total_label = self.learn = None
        self.bar = None


def _review_section(q, attempt, rated=None, has_results=False):
    """One question in the review; rated: its part of the results (a
    custom_test_txt.ResultQuestion), if any."""
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, css_classes=["assessment-details"])
    points = ct.format_number(q.points)
    head = Gtk.Box(spacing=12)
    head.append(Gtk.Label(label=f"Question {q.number} · {KINDS[q.type]} · {points} point{'' if points == '1' else 's'}",
                          xalign=0, hexpand=True, css_classes=["heading"]))
    score = rated.score if rated is not None else None
    if score is None and q.is_choice and attempt.scores.get(q.number) is not None:
        score = ct.Score(ct.parse_number(attempt.scores[q.number]), q.points)
    if score is not None:
        label = Gtk.Label(label=f"Score {score}", css_classes=["numeric", "result-score",
                                                               f"result-{store.score_category(score)}"])
        head.append(label)
    box.append(head)
    took = attempt.times.get(q.number)
    if took is not None or q.suggested_time:
        parts = []
        if took is not None:
            parts.append(f"Took {ct.format_duration(took)}")
        if q.suggested_time:
            parts.append(f"suggested {ct.format_duration(q.suggested_time)}")
        slow = took is not None and q.suggested_time and took > SLOW * q.suggested_time
        if slow:
            parts.append(f"over {ct.format_number(SLOW)} times as long")
        line = Gtk.Label(label=" · ".join(parts), xalign=0, css_classes=["caption", "numeric"])
        line.add_css_class("warning" if slow else "dim-label")
        box.append(line)
    box.append(Gtk.Label(label=q.prompt, xalign=0, wrap=True, wrap_mode=Pango.WrapMode.WORD_CHAR, selectable=True))
    answer = attempt.answer(q.number)
    if q.is_choice:
        chosen = set(answer.chosen or ())
        for option in q.options:
            right, picked = option.letter in q.correct, option.letter in chosen
            mark = ("Right" if right else "Wrong") if picked else ("Missed" if right else "")
            row = Gtk.Box(spacing=8)
            icon = {"Right": "object-select-symbolic", "Wrong": "window-close-symbolic",
                    "Missed": "dialog-warning-symbolic"}.get(mark)
            row.append(Gtk.Image(icon_name=icon or "radio-symbolic", opacity=1 if icon else 0))
            row.append(Gtk.Label(label=f"{option.letter}) {option.text}", xalign=0, wrap=True, hexpand=True,
                                 wrap_mode=Pango.WrapMode.WORD_CHAR, selectable=True))
            if mark:
                why = {"Right": "your pick, right", "Wrong": "your pick, wrong", "Missed": "right, not picked"}[mark]
                label = Gtk.Label(label=mark, css_classes=["caption-heading",
                                                            "success" if mark == "Right" else
                                                            "error" if mark == "Wrong" else "warning"])
                label.set_tooltip_text(why[:1].upper() + why[1:])
                row.update_property([Gtk.AccessibleProperty.DESCRIPTION], [why])
                row.append(label)
            box.append(row)
        if not chosen:
            box.append(Gtk.Label(label="No answer", xalign=0, css_classes=["dim-label"]))
        if q.explanation:
            box.append(_block("Explanation", q.explanation))
        if rated is not None and rated.feedback:
            box.append(_block("Feedback", rated.feedback))
    else:
        box.append(_block("Your Answer", answer.text if answer.text.strip() else None, "No answer"))
        if q.sample_answer:
            box.append(_block("Sample Answer", q.sample_answer))
        if q.key_points:
            box.append(_block("Key Points", "\n".join(f"• {p}" for p in q.key_points)))
        if rated is not None and rated.feedback:
            box.append(_block("Feedback", rated.feedback))
        elif not has_results:
            box.append(Gtk.Label(label="Not rated yet", xalign=0, css_classes=["dim-label"]))
    return box


def _block(title, text, missing=""):
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
    box.append(Gtk.Label(label=title, xalign=0, css_classes=["heading"]))
    body = Gtk.Label(label=text if text is not None else missing, xalign=0, wrap=True,
                     wrap_mode=Pango.WrapMode.WORD_CHAR, selectable=True, css_classes=["assessment-text"])
    if text is None:
        body.add_css_class("dim-label")
    box.append(body)
    return box


# Handlers on the page's widgets find the page when the event comes (CR18).

def _page(widget):
    w = widget
    while w is not None and not isinstance(w, AttemptPage):
        w = w.get_parent()
    return w


def _row_selected(listbox, row):
    page = _page(listbox)
    if page is not None and row is not None and row.number != page.current:
        page.show_question(row.number)


def _row_activated(listbox, _row):
    page = _page(listbox)
    if page is not None:
        if not page.question_pane.get_visible():
            page.show_list(False)
        page.focus_answer()


def _option_toggled(button):
    page = _page(button)
    if page is not None:
        page.options_changed()


def _clear_clicked(button):
    page = _page(button)
    if page is not None:
        page.clear_choice()


def _key_pressed(controller, keyval, _code, state):
    page = _page(controller.get_widget())
    if page is None or state & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.ALT_MASK):
        return False
    focus = page.win.get_focus() if page.win is not None else None
    if focus is not None and (isinstance(focus, Gtk.Text) or focus.get_ancestor(AnswerView) is not None
                              or isinstance(focus, AnswerView)):
        return False
    char = chr(Gdk.keyval_to_unicode(keyval) or 0).lower()
    if "a" <= char <= "j":
        return page.pick(ord(char) - ord("a"))
    if "0" <= char <= "9":
        return page.pick(9 if char == "0" else int(char) - 1)
    return False
