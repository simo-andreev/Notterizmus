"""A custom test's page in the Tests and Assessments window (R37, A1), and the dialog that
links a test to a book and its chapters (I3, I7).

The page says what the test is, without its questions (D5): the book and chapters, the
questions by kind with their points, the target time and when the clock turns yellow, how
choice questions are scored, and the instructions. Taking the test comes with R37's
phase 4."""
from __future__ import annotations

from gi.repository import Adw, Gio, Gtk

from .. import custom_test_txt as ct, custom_tests as store, library
from .helpers import weak_handler


class TestPage(Adw.NavigationPage):
    __gtype_name__ = "NtzTestPage"

    def __init__(self, test, book, chapters, default_scoring):
        """test: a custom_tests.CustomTest; book and chapters: what its link found (None and
        [] for none); default_scoring: the app's rule (Rules.choice_scoring()), used when the
        test sets none."""
        super().__init__(title=test.title, tag="test")
        self.t, self.book, self.chapters = test, book, chapters
        self.released = False
        tv = Adw.ToolbarView()
        header = Adw.HeaderBar()
        self.title = Adw.WindowTitle(title=test.title, subtitle=link_label(test, book, chapters))
        header.set_title_widget(self.title)
        menu = Gio.Menu()
        menu.append("Link to Book and Chapters…", "win.link")
        header.pack_end(Gtk.MenuButton(icon_name="open-menu-symbolic", menu_model=menu, tooltip_text="Menu"))
        tv.add_top_bar(header)
        self.facts = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin_top=24, margin_bottom=24,
                             margin_start=12, margin_end=12)
        self.show_facts(default_scoring)
        clamp = Adw.Clamp(maximum_size=720, child=self.facts)
        tv.set_content(Gtk.ScrolledWindow(child=clamp, hscrollbar_policy=Gtk.PolicyType.NEVER))
        self.set_child(tv)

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

    def set_test(self, test, book, chapters, default_scoring):
        """The test was replaced by a changed version, or imported again."""
        self.t = test
        self.set_title(test.title)
        self.title.set_title(test.title)
        self.set_link(test, book, chapters)
        self.show_facts(default_scoring)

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
        self.facts = None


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
