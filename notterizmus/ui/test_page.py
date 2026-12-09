"""A custom test's page in the Tests and Assessments window (R37, A1), and the dialog that
links a test to a book and its chapters (I3, I7).

The page says what the test is, without its questions (D5): the book and chapters, the
questions by kind with their points, the target time and when the clock turns yellow, how
choice questions are scored, and the instructions. Then Start Attempt, or Resume Attempt
with the clock running, and the finished attempts, newest first, each opening its review
(attempt_page.ReviewPage). While an attempt is in progress, the reviews wait (D5)."""
from __future__ import annotations

from decimal import Decimal
from fractions import Fraction

from gi.repository import Adw, Gio, GLib, Gtk

from .. import custom_test_txt as ct, custom_tests as store, library
from ..exam_clock import ExamClock, clock_text
from .helpers import set_class, weak_handler

BRACKET_CLASS = {"green": "result-good", "yellow": "result-partial", "red": "result-poor"}


class AttemptRow(Adw.ActionRow):
    """A finished attempt in the test page's list."""

    def __init__(self, attempt, **props):
        super().__init__(**props)
        self.attempt = attempt


class TestPage(Adw.NavigationPage):
    __gtype_name__ = "NtzTestPage"

    def __init__(self, test, book, chapters, default_scoring):
        """test: a custom_tests.CustomTest; book and chapters: what its link found (None and
        [] for none); default_scoring: the app's rule (Rules.choice_scoring()), used when the
        test sets none."""
        # No tag: a test page replaced by another (an import, Tests for This Chapter…) is
        # still sliding out as the next is pushed, and a tag may be in the stack only once.
        super().__init__(title=test.title)
        self.t, self.book, self.chapters = test, book, chapters
        self.attempts = []  # the finished attempts (custom_tests.TestAttempt), newest first
        self.released = False
        tv = Adw.ToolbarView()
        header = Adw.HeaderBar()
        self.title = Adw.WindowTitle(title=test.title, subtitle=link_label(test, book, chapters))
        header.set_title_widget(self.title)
        menu = Gio.Menu()
        menu.append("Link to Book and Chapters…", "win.link")
        menu.append("Discard Attempt", "win.discard")
        header.pack_end(Gtk.MenuButton(icon_name="open-menu-symbolic", menu_model=menu, tooltip_text="Menu"))
        tv.add_top_bar(header)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=24, margin_top=24, margin_bottom=24,
                      margin_start=12, margin_end=12)
        self.facts = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.show_facts(default_scoring)
        self.start = Gtk.Button(action_name="win.start", halign=Gtk.Align.CENTER,
                                css_classes=["pill", "suggested-action"])
        self.attempt_group = Adw.PreferencesGroup(title="Attempts")
        self.attempt_group.set_visible(False)
        self._rows = []
        for w in (self.facts, self.start, self.attempt_group):
            box.append(w)
        clamp = Adw.Clamp(maximum_size=720, child=box)
        tv.set_content(Gtk.ScrolledWindow(child=clamp, hscrollbar_policy=Gtk.PolicyType.NEVER))
        self.set_child(tv)
        self.show_state()

    def show_facts(self, default_scoring):
        while (child := self.facts.get_first_child()) is not None:
            self.facts.remove(child)
        f = self.t.facts
        lines = [(f"{store.describe_questions(f)} · {store.describe_time(f)}", None)]
        if f.single or f.multiple:
            try:
                rule = ct.parse_choice_scoring(f.scoring) if f.scoring else default_scoring
            except ValueError:  # (the test file was checked when it was imported)
                rule = default_scoring
            lines.append((store.describe_scoring(rule), None))
        if f.instructions:
            lines.append((f.instructions, None))
        for text, css in lines:
            self.facts.append(Gtk.Label(label=text, wrap=True, xalign=0, selectable=True, use_markup=False,
                                        css_classes=css or []))

    def show_state(self):
        """Start or Resume, and whether the reviews can open (D5)."""
        if self.t.has_draft:
            self.start.set_label("Resume Attempt")
            started = self.t.draft_started
            self.start.set_tooltip_text("Back to the attempt in progress: its clock is running" if started is None
                                        else f"Back to the attempt started {store.day_and_time(started.astimezone())}: its "
                                             "clock is running")
        else:
            self.start.set_label("Start Attempt")
            self.start.set_tooltip_text("Start the clock and show the questions")
        for row in self._rows:
            row.set_sensitive(not self.t.has_draft)
            row.set_tooltip_text("Finish or discard the attempt in progress first" if self.t.has_draft else None)

    def set_attempts(self, test, attempts):
        """The test as it is now, and its finished attempts (newest first)."""
        self.t, self.attempts = test, attempts
        for row in self._rows:
            self.attempt_group.remove(row)
        self._rows = []
        for a in attempts:
            row = AttemptRow(a, title=f"{a.number}   {store.day_and_time(a.started.astimezone())}",
                             subtitle=attempt_summary(a, test.facts), activatable=True, use_markup=False)
            spent = a.time_spent() or 0
            bracket = ct.bracket(spent, test.facts.target, test.facts.yellow)
            time = Gtk.Label(label=clock_text(spent), valign=Gtk.Align.CENTER, css_classes=["numeric", "result-score"])
            for b, css in BRACKET_CLASS.items():
                set_class(time, css, b == bracket)
            set_class(time, "result-score", bracket in BRACKET_CLASS)
            time.set_tooltip_text(f"Time spent{'' if bracket == 'none' else ', ' + bracket}")
            row.add_prefix(time)
            total = Gtk.Label(valign=Gtk.Align.CENTER, css_classes=["numeric", "result-score"])
            if a.rated is not None:
                total.set_label(percent(a.rated))
                total.set_tooltip_text(f"Rated {a.rated}")
            show_total(total, a.rated)
            row.add_suffix(total)
            export = Gtk.Button(icon_name="document-save-symbolic", tooltip_text="Export Answers…",
                                valign=Gtk.Align.CENTER, css_classes=["flat"], action_name="win.export-answers",
                                action_target=GLib.Variant.new_string(str(a.path)))
            export.update_property([Gtk.AccessibleProperty.LABEL], [f"Export the answers of attempt {a.number}"])
            row.add_suffix(export)
            trash = Gtk.Button(icon_name="user-trash-symbolic", tooltip_text="Move to Trash", valign=Gtk.Align.CENTER,
                               css_classes=["flat"], action_name="win.remove-attempt",
                               action_target=GLib.Variant.new_string(str(a.path)))
            trash.update_property([Gtk.AccessibleProperty.LABEL], [f"Move attempt {a.number} to Trash"])
            row.add_suffix(trash)
            row.add_suffix(Gtk.Image(icon_name="go-next-symbolic"))
            row.connect("activated", _attempt_activated)
            self.attempt_group.add(row)
            self._rows.append(row)
        self.attempt_group.set_visible(bool(attempts))
        self.show_state()

    def set_test(self, test, book, chapters, default_scoring):
        """The test was replaced by a changed version, or imported again."""
        self.t = test
        self.set_title(test.title)
        self.title.set_title(test.title)
        self.set_link(test, book, chapters)
        self.show_facts(default_scoring)
        self.show_state()

    def set_link(self, test, book, chapters):
        """The test's link changed (Link to Book and Chapters…)."""
        self.t, self.book, self.chapters = test, book, chapters
        self.title.set_subtitle(link_label(test, book, chapters))

    def release(self):
        """The page is going: let go of its content (R29)."""
        if self.released:
            return
        self.released = True
        self.set_child(None)
        self._rows = []
        self.facts = self.start = self.attempt_group = self.title = None


def attempt_summary(attempt, facts):
    """'21:40 of 15 min, red · choices 1.5 / 4 · not rated'."""
    spent = attempt.time_spent() or 0
    bracket = ct.bracket(spent, facts.target, facts.yellow)
    time = clock_text(spent) + (f" of {ct.format_duration(facts.target)}" if facts.target else "")
    if bracket != "none":
        time += f", {bracket}"
    parts = [time]
    if attempt.choice_score:
        parts.append(f"choices {attempt.choice_score}")
    if attempt.rated is not None:
        parts.append(f"rated {attempt.rated}")
    elif facts.open:
        parts.append("not rated")
    return " · ".join(parts)


def percent(score):
    """'59.2%': a total's percentage, to one decimal (custom_test_txt.Score)."""
    if score.percent is not None:
        return f"{ct.format_number(score.percent)}%"
    share = Fraction(score.got) / Fraction(score.max) * 100
    return f"{ct.format_number(Decimal(int(share * 10 + Fraction(1, 2))) / 10)}%"


def show_total(label, score):
    """A total in its color (TopCoding's, custom_tests.total_category), or hidden (None)."""
    label.set_visible(score is not None)
    category = store.total_category(score) if score is not None else None
    for c in ("good", "partial", "poor"):
        set_class(label, f"result-{c}", c == category)


def in_progress(test, now):
    """'in progress, 3:12 left' for the list row of a test with an attempt in progress (C8)."""
    if test.draft_started is None:
        return "in progress"
    return f"in progress, {ExamClock(test.draft_started, test.facts.target, test.facts.yellow).text(now)}"


def _attempt_activated(row):
    win = row.get_root()
    if win is not None and hasattr(win, "open_review"):
        win.open_review(row.attempt)


def link_label(test, book, chapters):
    """'Designing Data-Intensive Applications · chapters 5, 6', or why there is no book."""
    if book is None:
        if test.link is not None and test.link.book:
            return f"Its book “{test.link.book}” is gone"
        return "Not linked to a book"
    named = store.describe_chapters(chapters)
    return f"{book.name} · {named}" if named else book.name


class LinkForm:
    """The link dialog's book and chapters: a book to choose (or none), and its chapters
    to tick."""

    def __init__(self, books, book, ticked):
        self.books = books
        self.checks = []  # (library.Chapter, Gtk.CheckButton) of the chosen book
        names = ["No book"] + [b.name for b in books]
        self.combo = Adw.ComboRow(title="Book", model=Gtk.StringList.new(names), use_markup=False,
                                  enable_search=True, use_subtitle=True,
                                  expression=Gtk.PropertyExpression.new(Gtk.StringObject, None, "string"))
        at = next((i for i, b in enumerate(books) if book is not None and library.same_file(b.path, book.path)), None)
        self.combo.set_selected(0 if at is None else at + 1)
        top = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, css_classes=["boxed-list"])
        top.append(self.combo)
        self.list = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, css_classes=["boxed-list"])
        self.scroller = Gtk.ScrolledWindow(child=self.list, propagate_natural_height=True, max_content_height=280,
                                           hscrollbar_policy=Gtk.PolicyType.NEVER)
        self.box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.box.append(top)
        self.box.append(self.scroller)
        self._fill(ticked)
        self.combo.connect("notify::selected", weak_handler(self._book_chosen))

    def _book_chosen(self, *_):
        self._fill([])

    def book(self):
        i = self.combo.get_selected()
        return self.books[i - 1] if 0 < i <= len(self.books) else None

    def ticked(self):
        return [ch for ch, check in self.checks if check.get_active()]

    def choose_book(self, name):
        """Choose the book of that name (None: no book), as the combo row would."""
        at = next((i for i, b in enumerate(self.books) if b.name == name), None)
        self.combo.set_selected(0 if at is None else at + 1)

    def tick(self, path, on=True):
        for ch, check in self.checks:
            if library.same_file(ch.path, path):
                check.set_active(on)

    def _fill(self, ticked):
        self.list.remove_all()
        self.checks = []
        book = self.book()
        self.scroller.set_visible(book is not None)
        if book is None:
            return
        for ch in book.chapters:
            check = Gtk.CheckButton(valign=Gtk.Align.CENTER,
                                    active=any(library.same_file(ch.path, t.path) for t in ticked))
            row = Adw.ActionRow(title=ch.label, use_markup=False, activatable_widget=check)
            row.add_prefix(check)
            self.list.append(row)
            self.checks.append((ch, check))


def link_dialog(parent, heading, body, books, book, ticked, apply_label, cancel_label, on_apply, on_closed=None):
    """Ask which book, and which of its chapters, a test belongs to; on_apply(book or None,
    [chapters]). Returns the dialog's LinkForm; on_closed() once the dialog is gone."""
    form = LinkForm(books, book, ticked)
    dlg = Adw.AlertDialog(heading=heading, body=body)
    dlg.set_extra_child(form.box)
    dlg.add_response("cancel" if cancel_label == "Cancel" else "skip", cancel_label)
    dlg.add_response("apply", apply_label)
    dlg.set_response_appearance("apply", Adw.ResponseAppearance.SUGGESTED)
    dlg.set_default_response("apply")
    dlg.set_close_response("cancel" if cancel_label == "Cancel" else "skip")

    def answered(_d, response):
        if response == "apply":
            on_apply(form.book(), form.ticked() if form.book() is not None else [])

    handlers = [dlg.connect("response", answered)]

    def closed(d):
        for h in handlers:  # the handlers hold the form, which holds the dialog's content (R29)
            d.disconnect(h)
        if on_closed is not None:
            on_closed()

    handlers.append(dlg.connect("closed", closed))
    dlg.present(parent)
    return form
