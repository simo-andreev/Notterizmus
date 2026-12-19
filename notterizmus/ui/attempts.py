"""Earlier Attempts: the finished practice attempts at one question of an assessment,
newest first, each answer read-only and, with Compare with Sample Answer, beside the
sample answer; for a rated attempt, the question's practice score and the feedback
(R38's V3). Modelled on Earlier Versions (versions.py).

The attempts are listed by their file names when the dialog opens; each is read in the
background afterwards (helpers.WORKER), so the dialog shows at once however many there
are (CR32 in CODE_REVIEW.md)."""
from __future__ import annotations

from gi.repository import Adw, GLib, Gtk

from .. import assessments as store, custom_test_txt as ct
from ..custom_tests import score_category
from .helpers import WORKER, set_class
from .versions import _when


class AttemptRow(Adw.ActionRow):
    """A finished attempt (file: an assessments.AttemptFile); attempt is None until read,
    rated its results' part for the question (a ResultQuestion), if rated."""

    def __init__(self, file, **props):
        super().__init__(**props)
        self.file, self.attempt, self.error, self.rated = file, None, None, None
        self.score = Gtk.Label(valign=Gtk.Align.CENTER, visible=False, css_classes=["numeric", "result-score"])
        self.add_suffix(self.score)


class AttemptsDialog(Adw.Dialog):
    def __init__(self, assessment, question, highlights=True):
        super().__init__(title="Earlier Attempts", content_width=900, content_height=620)
        self.question, self.highlights = question, highlights
        self.assessment = assessment
        self._open = True
        tv = Adw.ToolbarView()
        header = Adw.HeaderBar()
        header.set_title_widget(Adw.WindowTitle(title="Earlier Attempts", subtitle=f"Question {question.number}"))
        self.compare = Gtk.ToggleButton(label="Compare with Sample Answer", sensitive=question.sample is not None,
                                        tooltip_text="Show the sample answer beside yours" if question.sample
                                        else "This question has no sample answer")
        self.compare.connect("toggled", lambda b: self.sample_panel.set_visible(b.get_active()))
        header.pack_end(self.compare)
        tv.add_top_bar(header)

        self.stack = Gtk.Stack()
        self.stack.add_named(Adw.Spinner(), "loading")
        self.stack.add_named(Adw.StatusPage(
            icon_name="document-open-recent-symbolic", title="No Earlier Attempts",
            description="Finish an attempt to keep your answers here, then compare them with the sample answer."),
            "empty")
        self.list = Gtk.ListBox(selection_mode=Gtk.SelectionMode.SINGLE, css_classes=["navigation-sidebar"])
        self.list.connect("row-selected", self._selected)
        self.answer_heading = Gtk.Label(xalign=0, css_classes=["heading"])
        self.answer = _text_label()
        self.sample = _text_label(question.sample or "")
        self.feedback_heading = Gtk.Label(label="Feedback", xalign=0, margin_top=10, css_classes=["heading"],
                                          visible=False)
        self.feedback = _text_label()
        self.feedback.set_visible(False)
        answer_panel = _panel(self.answer_heading, self.answer, self.feedback_heading, self.feedback)
        self.sample_panel = _panel(Gtk.Label(label="Sample Answer", xalign=0, css_classes=["heading"]), self.sample)
        self.sample_panel.set_visible(False)
        panels = Gtk.Box(homogeneous=True, spacing=0)
        panels.append(answer_panel)
        panels.append(self.sample_panel)
        self.stack.add_named(Gtk.Paned(
            position=240, shrink_start_child=False, resize_start_child=False,
            start_child=Gtk.ScrolledWindow(child=self.list, hscrollbar_policy=Gtk.PolicyType.NEVER),
            end_child=panels), "attempts")
        tv.set_content(self.stack)
        self.set_child(tv)
        self.connect("closed", lambda *_: self._release())
        WORKER.run(lambda a=assessment: store.list_attempts(a), done=self._listed, failed=self._failed)

    def _listed(self, files):
        if not self._open:
            return
        if not files:
            self.stack.set_visible_child_name("empty")
            return
        for f in files:
            row = AttemptRow(f, title=_when(f.when), subtitle="…", use_markup=False)
            self.list.append(row)
            WORKER.run(lambda p=f.path, a=self.assessment: _read_rated(a, p, self.question.number),
                       done=lambda read, r=row: self._read(r, *read, None),
                       failed=lambda e, r=row: self._read(r, None, None, e))
        self.stack.set_visible_child_name("attempts")
        self.list.select_row(self.list.get_row_at_index(0))

    def _failed(self, error):
        if self._open:
            reason = GLib.markup_escape_text(str(getattr(error, "strerror", None) or error))  # the description is markup
            self.stack.add_named(Adw.StatusPage(icon_name="dialog-error-symbolic", title="Couldn't List the Attempts",
                                                description=reason), "error")
            self.stack.set_visible_child_name("error")

    def _read(self, row, attempt, rated, error):
        if not self._open:
            return
        row.attempt, row.rated, row.error = attempt, rated, error
        row.set_subtitle(_summary(attempt, self.question.number) if attempt else "can't be read")
        if rated is not None:  # its practice score (V3), colored as V6 says
            changed = attempt.answer(self.question.number).changed_after_reveal
            row.score.set_label(ct.format_number(rated.score.got))
            row.score.set_tooltip_text(f"Practice score {rated.score}" + (", not counted" if changed else ""))
            row.score.set_visible(True)
            category = score_category(rated.score) if self.highlights and not changed else None
            for c in (store.GOOD, store.PARTIAL, store.POOR):
                set_class(row.score, f"result-{c}", c == category)
        if self.list.get_selected_row() is row:
            self._selected(self.list, row)

    def _selected(self, _lb, row):
        if row is None:
            return
        self.answer_heading.set_label(f"Your Answer, {row.get_title()}")
        if row.attempt is None:
            text = "Reading…" if row.error is None else f"This attempt can't be read: {row.error}"
        else:
            text = row.attempt.answer(self.question.number).text.strip("\n") or "No answer to this question in this attempt."
        self.answer.set_label(text)
        feedback = row.rated.feedback if row.rated is not None else None
        self.feedback.set_label(feedback or "")
        self.feedback.set_visible(bool(feedback))
        self.feedback_heading.set_visible(bool(feedback))

    def _release(self):
        """Let go of the content once closed: the handlers above hold the dialog (R29)."""
        self._open = False
        self.set_child(None)
        self.compare = self.stack = self.list = self.answer = self.sample = self.sample_panel = None
        self.answer_heading = self.feedback = self.feedback_heading = self.assessment = None


def _read_rated(a, path, number):
    """(the finished attempt at path, its results' part for question number, or None).
    Results that can't be read count as none, and are said so in the log."""
    attempt = store.read_attempt(path)
    try:
        stored = store.read_results(a, attempt)
    except (OSError, ValueError) as e:
        store.log.warning("can't read the results of %s: %s", path, e)
        stored = None
    if stored is None or not attempt.answer(number).text.strip():
        return attempt, None
    return attempt, next((q for q in stored.doc.questions if q.number == number), None)


def _summary(attempt, number):
    """'142 words · changed after Reveal · from another computer', or 'no answer'."""  # or '· set aside in a merge'
    a = attempt.answer(number)
    words = store.count_words(a.text)
    parts = [f"{words} word{'s' if words != 1 else ''}" if words else "no answer"]
    if a.changed_after_reveal:  # (R38's V9: revealing after writing, to compare, isn't worth saying)
        parts.append("changed after Reveal")
    if attempt.origin == store.ELSEWHERE:
        parts.append("from another computer")
    elif attempt.origin == store.MERGED:
        parts.append("set aside when drafts were merged")
    return " · ".join(parts)


def _text_label(text=""):
    return Gtk.Label(label=text, xalign=0, yalign=0, wrap=True, selectable=True, valign=Gtk.Align.START,
                     css_classes=["assessment-text"])


def _panel(*widgets):
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, margin_top=12, margin_bottom=12,
                  margin_start=16, margin_end=16)
    for w in widgets:
        box.append(w)
    return Gtk.ScrolledWindow(child=box, hexpand=True, vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER)
