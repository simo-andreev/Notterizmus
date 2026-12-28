"""Practice Scores (R38's V1, V2): your finished practice attempts at an assessment, newest
first, each with its attempt score, and an attempt's results: each practised question's
practice score beside its original score, the feedback, the questions not practised,
and what to learn.

The attempts and their results are read in the background (helpers.WORKER). The window
reads them again when results come or go (reload)."""
from __future__ import annotations

from gi.repository import Adw, Gio, GLib, Gtk, Pango

from .. import assessments as store, custom_tests, rating
from .helpers import WORKER, save_state, weak_handler
from .rater import RATER
from .versions import _when


WIDTH = 1000          # the dialog's, where the window has room
HEIGHT_SHARE = 0.9    # of the window's height
FILL = 10000          # more than any window: libadwaita gives a dialog what fits
TEXT_WIDTH, TEXT_WIDTH_EXPANDED = 860, 1200


def score_classes(label, category, on=True):
    """A score label in its color (V6): result-good, -partial or -poor, or none."""
    for c in (store.GOOD, store.PARTIAL, store.POOR):
        if on and c == category:
            label.add_css_class(f"result-{c}")
        else:
            label.remove_css_class(f"result-{c}")


def practice_percent(score):
    """'86.3%' for a store.PracticeScore that counts some questions."""
    return f"{custom_tests.ct.format_number(score.score.percent)}%"


def attempt_menu(path, results=False):
    """An attempt's menu: Rate with Claude… (Rate Again with Claude… once rated) where
    Claude Code can run (F2, D11), Export Answers…, Copy Answers, and Remove Results when
    it has results (P6, K4)."""
    menu = Gio.Menu()
    target = GLib.Variant.new_string(str(path))
    items = [("Rate Again with Claude…" if results else "Rate with Claude…", "win.practice-rate")] \
        if not rating.confined() else []
    items += [("Export Answers…", "win.practice-export"), ("Copy Answers", "win.practice-copy")]
    if results:
        items.append(("Remove Results", "win.practice-remove-results"))
    for label, action in items:
        item = Gio.MenuItem.new(label, None)
        item.set_action_and_target_value(action, target)
        menu.append_item(item)
    return menu


def rate_button(path, label, action="win.practice-rate", **props):
    """Rate with Claude… in sight, for an attempt not rated yet, or whose rating failed; hidden
    where Claude Code can't run (D11)."""
    return Gtk.Button(label=label, action_name=action, action_target=GLib.Variant.new_string(str(path)),
                      visible=not rating.confined(), tooltip_text="Rate this attempt with Claude", **props)


class PracticeRow(Adw.ActionRow):
    """A practice attempt in the list (rated: a store.Rated)."""

    def __init__(self, rated, highlights, **props):
        super().__init__(activatable=True, use_markup=False, **props)
        self.rated = rated
        p = rated.practice
        answered = len(p.attempt.drafted() & set(rated.questions)) if rated.questions else len(p.attempt.drafted())
        self.set_title(_when(p.attempt.finished.astimezone()))
        parts = [f"Attempt {p.number}", f"{answered} of {len(rated.questions)} answered" if rated.questions
                 else f"{answered} answered"]
        self.score = Gtk.Label(valign=Gtk.Align.CENTER, css_classes=["numeric", "result-score"])
        if rated.error:
            parts.append(f"its results can't be read: {rated.error}")
            self.score.set_visible(False)
        elif rated.results is None:
            self.score.set_label("not rated")
            self.score.remove_css_class("result-score")
            self.score.add_css_class("dim-label")
        elif rated.score.counted:
            self.score.set_label(practice_percent(rated.score))
            self.score.set_tooltip_text(f"Attempt score {rated.score}")
            score_classes(self.score, custom_tests.total_category(rated.score.score), highlights)
            doc = rated.results.doc
            if doc.rated is not None:
                parts.append(f"rated {store.day_and_time(doc.rated.at.astimezone(), time=False)}")
        else:
            self.score.set_label("none counted")
            self.score.remove_css_class("result-score")
            self.score.add_css_class("dim-label")
        self.set_subtitle(" · ".join(parts))
        self.spinner = Adw.Spinner(visible=False, valign=Gtk.Align.CENTER)
        self.rating = Gtk.Label(label="rating…", visible=False, css_classes=["dim-label"])
        self.add_suffix(self.spinner)
        self.add_suffix(self.rating)
        self.add_suffix(self.score)
        self.rate = None
        if rated.results is None and not rating.confined():
            self.rate = rate_button(p.path, "Rate", valign=Gtk.Align.CENTER)
            self.add_suffix(self.rate)
        more = Gtk.MenuButton(icon_name="view-more-symbolic", valign=Gtk.Align.CENTER, css_classes=["flat"],
                              tooltip_text="Attempt menu",
                              menu_model=attempt_menu(p.path, results=rated.results is not None))
        self.add_suffix(more)
        self.add_suffix(Gtk.Image(icon_name="go-next-symbolic"))
        self.show_rating()

    def show_rating(self):
        """"rating…" while Claude Code rates this attempt (V1, W4), else its score."""
        on = RATER.is_rating(self.rated.practice.path)
        self.spinner.set_visible(on)
        self.rating.set_visible(on)
        self.score.set_visible(not on and not self.rated.error)
        if self.rate is not None:
            self.rate.set_visible(not on)


class RatingBar(Gtk.Box):
    """W4, where the score will show: a spinner, "Rating with Claude… 1:12" and Cancel,
    while the app's run rates the attempt at path (key)."""

    def __init__(self, key):
        super().__init__(spacing=10, visible=False, css_classes=["rating-bar"])
        self.key = str(key)
        self.append(Adw.Spinner())
        self.label = Gtk.Label(xalign=0, hexpand=True, css_classes=["numeric"])
        self.append(self.label)
        self.append(Gtk.Button(label="Cancel", action_name="win.rate-cancel", valign=Gtk.Align.CENTER))
        self.update()

    def update(self):
        on = RATER.is_rating(self.key)
        self.set_visible(on)
        if on:
            self.label.set_label(RATER.progress())


class PracticeScoresDialog(Adw.Dialog):
    """Practice Scores…: the list page, and an attempt's results pushed over it."""

    def __init__(self, window, assessment, open_path=None):
        """open_path: an attempt's file, whose results to show once listed."""
        super().__init__(title="Practice Scores")
        self.win, self.a, self._open_path = window, assessment, open_path
        self.clamp = Adw.Clamp()
        group = Gio.SimpleActionGroup()
        self.expand = Gio.SimpleAction.new_stateful(
            "expand", None, GLib.Variant.new_boolean(bool(window.state.get("scores_expanded"))))
        self.expand.connect("change-state", weak_handler(self._expand))
        group.add_action(self.expand)
        self.insert_action_group("scores", group)
        self.released = False
        self.results_page = None
        self.nav = Adw.NavigationView()
        tv = Adw.ToolbarView()
        header = Adw.HeaderBar()
        header.set_title_widget(Adw.WindowTitle(title="Practice Scores", subtitle=assessment.report.title))
        header.pack_end(_expand_button())
        tv.add_top_bar(header)
        self.stack = Gtk.Stack()
        self.stack.add_named(Adw.Spinner(), "loading")
        self.stack.add_named(Adw.StatusPage(
            icon_name="document-open-recent-symbolic", title="No Practice Attempts",
            description="Finish an attempt, then rate it to see its score here."), "empty")
        self.problem = Adw.StatusPage(icon_name="dialog-error-symbolic", title="Couldn't List the Attempts")
        self.stack.add_named(self.problem, "problem")
        self.list = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, css_classes=["boxed-list"])
        self.list.connect("row-activated", lambda _lb, row: self.open_results(row.rated))
        note = Gtk.Label(wrap=True, xalign=0, css_classes=["dim-label", "caption"],
                         label="An attempt score adds up the questions you answered, out of 1 each. Questions you "
                               "left blank, and answers changed after their Reveal, aren't counted.")
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin_top=18, margin_bottom=18,
                      margin_start=18, margin_end=18)
        box.append(self.list)
        box.append(note)
        self.clamp.set_child(box)
        self.stack.add_named(Gtk.ScrolledWindow(child=self.clamp,
                                                hscrollbar_policy=Gtk.PolicyType.NEVER), "list")
        tv.set_content(self.stack)
        self.nav.add(Adw.NavigationPage(child=tv, title="Practice Scores", tag="scores"))
        self.nav.connect("popped", self._popped)
        self.set_child(self.nav)
        self.connect("closed", lambda *_: self._release())
        self._resize()
        self.reload()

    @property
    def expanded(self):
        return self.expand.get_state().get_boolean()

    def _expand(self, action, value):
        """The expand button: as wide as the window allows, or not; remembered."""
        action.set_state(value)
        self.win.state["scores_expanded"] = value.get_boolean()
        save_state(self.win.state)
        self._resize()

    def _resize(self):
        """Most of the window's height; expanded, its width too (libadwaita keeps a margin)."""
        self.set_content_width(FILL if self.expanded else WIDTH)
        self.set_content_height(FILL if self.expanded else round(self.win.get_height() * HEIGHT_SHARE))
        width = TEXT_WIDTH_EXPANDED if self.expanded else TEXT_WIDTH
        self.clamp.set_maximum_size(width)
        if self.results_page is not None:
            self.results_page.clamp.set_maximum_size(width)

    def reload(self):
        """Read the attempts and their results again (after an import, a removal, a run)."""
        WORKER.run(lambda a=self.a: _scores(a), done=self._listed, failed=self._failed)

    def _listed(self, rated):
        if self.released:
            return
        while (row := self.list.get_row_at_index(0)) is not None:
            self.list.remove(row)
        for r in rated:
            self.list.append(PracticeRow(r, self.win.highlights))
        self.stack.set_visible_child_name("list" if rated else "empty")
        if self._open_path is not None:
            path, self._open_path = self._open_path, None
            shown = next((r for r in rated if r.practice.path == path), None)
            if shown is not None:
                self.open_results(shown)
            return
        if self.results_page is not None:  # shown again with what was read now
            path = self.results_page.rated.practice.path
            again = next((r for r in rated if r.practice.path == path), None)
            if again is None:
                self.nav.pop_to_tag("scores")
            else:
                self.results_page.show(again, self.win.highlights)

    def _failed(self, error):
        if not self.released:
            self.problem.set_description(GLib.markup_escape_text(str(getattr(error, "strerror", None) or error)))
            self.stack.set_visible_child_name("problem")

    def open_results(self, rated):
        """An attempt's results (V2), or what to do to get them."""
        if self.released:
            return
        self.results_page = PracticeResultsPage(self.a, rated, self.win.highlights)
        self.results_page.clamp.set_maximum_size(self.clamp.get_maximum_size())
        self.nav.push(self.results_page)

    def rating_changed(self):
        """The app's run started, went on or ended (W4)."""
        if self.released:
            return
        row, i = self.list.get_row_at_index(0), 0
        while row is not None:
            row.show_rating()
            i += 1
            row = self.list.get_row_at_index(i)
        if self.results_page is not None:
            self.results_page.bar.update()

    def find_row(self, path):
        row, i = self.list.get_row_at_index(0), 0
        while row is not None:
            if row.rated.practice.path == path:
                return row
            i += 1
            row = self.list.get_row_at_index(i)
        return None

    def _popped(self, _nav, page):
        if page is self.results_page:
            self.results_page = None

    def _release(self):
        """Let go of the content once closed: the handlers hold the dialog (R29)."""
        self.released = True
        self.results_page = None
        self.set_child(None)
        self.nav = self.stack = self.list = self.problem = self.clamp = None
        if getattr(self.win, "practice_dialog", None) is self:
            self.win.practice_dialog = None


def _expand_button():
    """The two pages' button: a toggle on the dialog's scores.expand."""
    return Gtk.ToggleButton(icon_name="view-fullscreen-symbolic", action_name="scores.expand",
                            tooltip_text="Expand")


def _scores(a):
    rated = store.practice_scores(a)
    for r in rated:
        r.questions = [q.number for q in a.report.questions]
    return rated


class PracticeResultsPage(Adw.NavigationPage):
    """A practice attempt's results (V2): its attempt score, each practised question with
    your answer, its practice score beside the original score (V7), the feedback and
    whether it was changed after its Reveal (D5); the questions not practised; what to
    learn. Without results, how to get them."""

    def __init__(self, assessment, rated, highlights):
        super().__init__(title="Results")
        self.a = assessment
        self.tv = Adw.ToolbarView()
        self.header = Adw.HeaderBar()
        self.title = Adw.WindowTitle(title="Results")
        self.header.set_title_widget(self.title)
        self.menu_button = Gtk.MenuButton(icon_name="open-menu-symbolic", tooltip_text="Menu")
        self.header.pack_end(self.menu_button)
        self.header.pack_end(_expand_button())
        self.clamp = Adw.Clamp(maximum_size=TEXT_WIDTH)  # (PracticeScoresDialog._resize)
        self.tv.add_top_bar(self.header)
        self.bar = RatingBar(rated.practice.path)
        self.tv.add_top_bar(self.bar)
        self.set_child(self.tv)
        self.rated = None
        self.show(rated, highlights)

    def show(self, rated, highlights):
        self.rated = rated
        p = rated.practice
        self.title.set_subtitle(f"Attempt {p.number}, {_when(p.attempt.finished.astimezone())}")
        self.menu_button.set_menu_model(attempt_menu(p.path, results=rated.results is not None))
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18, margin_top=18, margin_bottom=24,
                      margin_start=18, margin_end=18)
        top = Gtk.Box(spacing=12)
        self.total = Gtk.Label(css_classes=["numeric", "result-score"], visible=False)
        self.line = Gtk.Label(xalign=0, wrap=True, hexpand=True)
        top.append(self.total)
        top.append(self.line)
        box.append(top)
        questions = {q.number: q for q in self.a.report.questions}
        attempt = p.attempt
        practised = [n for n in questions if attempt.answer(n).text.strip()]
        if rated.results is None:
            self.line.set_label(rated.error and f"Its results can't be read: {rated.error}" or
                                f"{len(practised)} of {len(questions)} questions answered · not rated")
            box.append(rate_button(p.path, "Rate with Claude…", halign=Gtk.Align.START))
            if not rated.error:
                box.append(Gtk.Label(
                    xalign=0, wrap=True, css_classes=["dim-label"],
                    label=("Export" if rating.confined() else "Or export") +
                          " the answers, or copy them, and give them to the rater skill in "
                          "Claude; then import the results file it returns."))
            rated_q = {}
        else:
            score, doc = rated.score, rated.results.doc
            parts = [f"{score.counted} of {score.questions} questions counted" if score.counted
                     else "no questions counted"]
            if score.changed:
                parts.append(f"{len(score.changed)} changed after Reveal")
            if doc.rated is not None:
                parts.append(f"rated {store.day_and_time(doc.rated.at.astimezone(), time=False)}")
            self.line.set_label(" · ".join(parts))
            if score.counted:
                self.total.set_label(str(score.score))
                self.total.set_visible(True)
                score_classes(self.total, custom_tests.total_category(score.score), highlights)
            rated_q = {q.number: q for q in doc.questions}
        for n in practised:
            box.append(_question(questions[n], attempt.answer(n), rated_q.get(n), highlights))
        blank = [n for n in questions if n not in practised]
        if blank:
            box.append(_block("Not Practised", _numbers(blank)))
        if rated.results is not None and rated.results.doc.summary:
            box.append(_block("What to Learn", rated.results.doc.summary))
        self.clamp = Adw.Clamp(maximum_size=self.clamp.get_maximum_size(), child=box)  # (shown again: a new one)
        self.tv.set_content(Gtk.ScrolledWindow(child=self.clamp,
                                               hscrollbar_policy=Gtk.PolicyType.NEVER))


def _question(q, answer, rated, highlights):
    """A practised question: its scores, prompt, your answer and the feedback."""
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, css_classes=["assessment-details"])
    head = Gtk.Box(spacing=8)
    head.append(Gtk.Label(label=f"Question {q.number}", xalign=0, hexpand=True, css_classes=["heading"]))
    if rated is not None:
        practice = Gtk.Label(label=f"Practice {custom_tests.ct.format_number(rated.score.got)}",
                             css_classes=["numeric", "result-score"])
        practice.set_tooltip_text(f"Practice score {rated.score}")
        score_classes(practice, custom_tests.score_category(rated.score), highlights)
        head.append(practice)
    if q.score is not None:
        original = Gtk.Label(label=f"Original {q.score.got if q.score.maximum == 1 else q.score}",
                             css_classes=["numeric", "result-score"])
        original.set_tooltip_text("Your original answer's score on TopCoding")
        score_classes(original, store.result_category(q.score), highlights)
        head.append(original)
    box.append(head)
    if answer.changed_after_reveal:
        box.append(Gtk.Label(label="Changed after Reveal: not counted in the attempt score", xalign=0,
                             css_classes=["warning", "caption"]))
    box.append(Gtk.Label(label=q.prompt, xalign=0, wrap=True, wrap_mode=Pango.WrapMode.WORD_CHAR, selectable=True))
    box.append(_block("Your Answer", answer.text.strip("\n")))
    if rated is not None and rated.feedback:
        box.append(_block("Feedback", rated.feedback))
    elif rated is None:
        box.append(Gtk.Label(label="Not rated yet", xalign=0, css_classes=["dim-label"]))
    return box


def _numbers(numbers):
    listed = [str(n) for n in numbers]
    text = listed[0] if len(listed) == 1 else f"{', '.join(listed[:-1])} and {listed[-1]}"
    return f"Question{'s' if len(listed) > 1 else ''} {text}: no answer in this attempt, so not counted."


def _block(title, text):
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
    box.append(Gtk.Label(label=title, xalign=0, css_classes=["heading"]))
    box.append(Gtk.Label(label=text, xalign=0, wrap=True, wrap_mode=Pango.WrapMode.WORD_CHAR, selectable=True,
                         css_classes=["assessment-text"]))
    return box
