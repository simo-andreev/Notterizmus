"""The Tests and Assessments window: TopCoding assessment reports imported from their .txt
files, and custom tests (R37), listed by the book and chapter they go with; practicing a
report (assessment_page.py), and a test's page (test_page.py).

A window of its own rather than a dialog: a practice session lasts up to an hour, beside
the notes or instead of them. It has no parent, so it doesn't stay above the notes; the
main window closes it when it closes, so the app still quits as one, with the drafts on
disk first.

Files are read and written by helpers.WORKER, never on the main loop: listing, importing
(read, tell the kind of file, parse, look for the same report or test, then write), moving
one to the Trash and back, and the practice page's saves."""
from __future__ import annotations

import logging
import weakref
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from gi.repository import Adw, Gdk, Gio, GLib, Gtk

from .. import assessments as store, custom_test_txt as ct, custom_tests, library, rating
from ..assessment_txt import Report, ReportError
from .. import APP_NAME, VERSION
from ..files import atomic_write
from ..rules import Rules
from ..state import load as load_state
from ..completion import BookWords
from ..spell import Speller
from .assessment_page import PracticePage
from .practice_scores import PracticeScoresDialog
from .rater import RATER, Job, Rater
from .helpers import (WORKER, assessments_root, custom_tests_root, notes_root, open_terminal, restore_from_trash,
                      save_state, trash_path)
from . import attempt_page
from .attempt_page import AttemptPage, ReviewPage
from .test_page import TestPage, in_progress, percent, link_dialog

log = logging.getLogger(__name__)

PRACTICE_ACTIONS = ("prev-question", "next-question", "sidebar", "finish", "attach", "attempts", "highlights",
                   "scores", "practice-scores")


class AssessmentRow(Adw.ActionRow):
    """An assessment in the list, and the chapter its link found (or None)."""

    def __init__(self, assessment, chapter, **props):
        super().__init__(**props)
        self.assessment, self.chapter = assessment, chapter


class TestRow(Adw.ActionRow):
    """A custom test in the list, and the book and chapters its link found (None and [])."""

    def __init__(self, test, book, chapters, **props):
        super().__init__(**props)
        self.test, self.book, self.chapters = test, book, chapters


@dataclass
class Import:
    """A report read for importing, and what to ask about it."""
    name: str                           # the file's name, or "The pasted text"
    data: bytes
    report: Report
    duplicate: store.Assessment | None  # the assessment it is another download of
    books: list                         # library.scan()'s, to pick its chapter from
    chapter: library.Chapter | None     # the chapter to offer: its title's, or the one it was imported for
    for_chapter: bool = False           # imported for that chapter (from the chapter list): not asked


@dataclass
class TestImport:
    """A custom test read for importing, and what to ask about it."""
    name: str                           # the file's name, or "Pasted"
    data: bytes
    test: object                        # custom_test_txt.Test
    duplicate: custom_tests.CustomTest | None  # the test imported with its Test ID
    identical: bool                     # the duplicate was imported from this very file
    books: list                         # library.scan()'s, for the link dialog
    book: library.Book | None           # the book to offer: its Book field's, or the chapter's it is imported for
    chapters: list                      # its chapters to tick: its Chapters field's, or that chapter
    found: tuple = (None, [])           # the duplicate's book and chapters, as its link finds them


@dataclass
class ResultsImport:
    """A results file read for importing, its attempt found and checked (R37's G1, G2): a
    test's, or a practice attempt's at an assessment (R38's K2)."""
    name: str                           # the file's name, or PASTED
    data: bytes
    doc: object                         # custom_test_txt.Results
    found: object                       # custom_tests.ResultsFound, or store.PracticeResultsFound
    resolved: tuple = (None, [])        # the test's book and chapters, as its link finds them
    chapter: object = None              # the assessment's chapter, as its link finds it

    @property
    def practice(self):
        return isinstance(self.found, store.PracticeResultsFound)


class ResultsRefused(ValueError):
    """A results file that doesn't fit its attempt (G2): the checker's reason."""


PASTED = "The pasted text"


class AssessmentsWindow(Adw.ApplicationWindow):
    __gtype_name__ = "NtzAssessmentsWindow"

    def __init__(self, app, on_changed=None, on_closed=None, spell_on=True, spell_lang=None, rules=None,
                 state=None):
        """on_changed() after an import or a changed link (the main window's chapter buttons
        and menus open an assessment's chapter); on_closed(window) once it is closed.
        spell_on: the main window's Check Spelling (set_spelling follows it); spell_lang: the
        language last chosen there, for a chapter whose language can't be told. rules: the
        main window's Rules (the tests' default scoring rule); state: its state.json
        settings, where the folder answers were last exported to is kept."""
        super().__init__(application=app, title="Tests and Assessments", default_width=1040, default_height=780)
        self.set_size_request(400, 360)
        self.on_changed, self.on_closed = on_changed, on_closed
        # A speller of its own: the notes' follows the chapter open there, the answers'
        # the assessment's chapter (PracticePage.set_chapter).
        self.speller = Speller()
        self.languages = self.speller.languages()
        self.book_words = BookWords()  # the answers' Ctrl+Space, cached while the window is open
        self.spell_on, self.spell_lang = spell_on and self.speller.available, spell_lang
        self.page = None        # the practice page, while one is open
        self.test_page = None   # a test's page, while one is open
        self.attempt_page = None  # its attempt in progress, while it is shown
        self.review_page = None   # the review of one of its attempts, while it is shown
        self.practice_dialog = None  # Practice Scores, while it is open (R38's V1)
        self._waiting = []      # what the clock had to say while the window wasn't in front (C4)
        self.link_form = None   # the link dialog's book and chapters, while it is open
        self.rules = rules if rules is not None else Rules.load()
        self.state = state if state is not None else load_state()
        self.released = False
        self._discard = False   # close without saving: the user said so, after a save failed
        self._groups = []       # the list page's groups, to take away on the next listing
        self._titles = {}       # the listed assessments' and tests' titles by folder, for the trash buttons' toasts
        self._handlers = []

        self.toasts = Adw.ToastOverlay()
        self.nav = Adw.NavigationView(pop_on_escape=False)
        self.nav.add(self._build_list_page())
        self._handlers.append((self.nav, self.nav.connect("popped", _popped)))
        self._handlers.append((self.nav, self.nav.connect("notify::visible-page", _page_changed)))
        self.toasts.set_child(self.nav)
        self.set_content(self.toasts)
        self._add_actions()
        drop = Gtk.DropTarget.new(Gdk.FileList, Gdk.DragAction.COPY)
        drop.connect("drop", _dropped)
        self.toasts.add_controller(drop)
        # Ctrl+PgUp/PgDn go to the previous or next question, before the answer's text view
        # can take them (it would move the cursor by a page).
        keys = Gtk.ShortcutController(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        for trigger, action in (("<Control>Page_Up", "win.prev-question"), ("<Control>Page_Down", "win.next-question")):
            keys.add_shortcut(Gtk.Shortcut.new(Gtk.ShortcutTrigger.parse_string(trigger), Gtk.NamedAction.new(action)))
        self.add_controller(keys)
        self._handlers.append((self, self.connect("close-request", _close_request)))
        self._handlers.append((self, self.connect("notify::is-active", _activated)))
        RATER.listen(self)  # (R38's W4: a run's progress and end are shown here while the window is open)
        self.update_actions()
        self.refresh()

    # -- building ---------------------------------------------------------------------

    def _build_list_page(self):
        tv = Adw.ToolbarView()
        header = Adw.HeaderBar()
        imp = Gtk.Button(action_name="win.import",
                         tooltip_text="Import a test, or a report downloaded from TopCoding as .txt")
        imp.set_child(Adw.ButtonContent(icon_name="document-open-symbolic", label="Import…"))
        header.pack_start(imp)
        menu = Gio.Menu()
        menu.append("Paste Test or Results", "win.paste")
        header.pack_end(Gtk.MenuButton(icon_name="open-menu-symbolic", menu_model=menu, tooltip_text="Menu"))
        tv.add_top_bar(header)
        self.list_stack = Gtk.Stack()
        self.list_stack.add_named(Adw.Spinner(), "loading")
        empty = Adw.StatusPage(icon_name="x-office-document-symbolic", title="No Tests or Assessments Yet",
                               description="Import a test made with Notterizmus's test generator skill in Claude, "
                                           "or a TopCoding assessment report: on its page, choose Download .txt. "
                                           "Then import the file here, drop it on this window, or paste a test "
                                           "from the menu.")
        empty.set_child(Gtk.Button(label="Import…", action_name="win.import", halign=Gtk.Align.CENTER,
                                   css_classes=["pill", "suggested-action"]))
        self.list_stack.add_named(empty, "empty")
        self.prefs = Adw.PreferencesPage()
        self.list_stack.add_named(self.prefs, "list")
        tv.set_content(self.list_stack)
        return Adw.NavigationPage(title="Tests and Assessments", tag="list", child=tv)

    def _add_actions(self):
        for name, cb in (("import", lambda *_: self.choose_file()),
                         ("paste", lambda *_: self.paste()),
                         ("link", lambda *_: self.ask_link()),
                         ("start", lambda *_: self.start_attempt()),
                         ("discard", lambda *_: self.discard_attempt()),
                         ("prev-question", lambda *_: self._questions_page().step(-1)),
                         ("next-question", lambda *_: self._questions_page().step(1)),
                         ("finish", lambda *_: self.finish_attempt()),
                         ("attach", lambda *_: self.ask_chapter()),
                         ("attempts", lambda *_: self.page.show_attempts()),
                         ("practice-scores", lambda *_: self.show_practice_scores())):
            a = Gio.SimpleAction.new(name, None)
            a.connect("activate", cb)
            self.add_action(a)
        # F9 (the app's key for win.sidebar): the question list
        a = Gio.SimpleAction.new_stateful("sidebar", None, GLib.Variant.new_boolean(True))
        a.connect("activate", lambda act, _p: self._questions_page().show_list(not act.get_state().get_boolean()))
        self.add_action(a)
        # The original scores in TopCoding's colors: on each time the window opens (not saved)
        a = Gio.SimpleAction.new_stateful("highlights", None, GLib.Variant.new_boolean(True))
        a.connect("activate", lambda act, _p: self.set_highlights(not act.get_state().get_boolean()))
        self.add_action(a)
        # Every question's original score in the list (each row's button shows one): off each
        # time a page opens, the scores being what you practice without
        a = Gio.SimpleAction.new_stateful("scores", None, GLib.Variant.new_boolean(False))
        a.connect("activate", lambda act, _p: self.page.show_scores(self.page.questions, not act.get_state().get_boolean()))
        self.add_action(a)
        # A row's trash button: its folder to the Trash
        a = Gio.SimpleAction.new("remove", GLib.VariantType.new("s"))
        a.connect("activate", lambda _a, folder: self.remove(Path(folder.get_string())))
        self.add_action(a)
        # An attempt's trash button on a test's page: its file to the Trash
        a = Gio.SimpleAction.new("remove-attempt", GLib.VariantType.new("s"))
        a.connect("activate", lambda _a, path: self.remove_attempt(Path(path.get_string())))
        self.add_action(a)
        # A finished attempt's Export Answers… and Copy Answers (E1, E2), and Remove Results (G6)
        for name, method in (("export-answers", self.export_answers), ("copy-answers", self.copy_answers),
                             ("remove-results", self.remove_results)):
            a = Gio.SimpleAction.new(name, GLib.VariantType.new("s"))
            a.connect("activate", lambda _a, path, m=method: m(Path(path.get_string())))
            self.add_action(a)
        a = Gio.SimpleAction.new("rate-cancel", None)  # (W5)
        a.connect("activate", lambda *_: RATER.cancel())
        self.add_action(a)
        # A practice attempt's, in Practice Scores (R38's P6, K4), and Rate with Claude… (F2)
        for name, method in (("practice-export", self.export_practice), ("practice-copy", self.copy_practice),
                             ("practice-remove-results", self.remove_practice_results),
                             ("practice-rate", self.rate_practice), ("rate-test", self.rate_test)):
            a = Gio.SimpleAction.new(name, GLib.VariantType.new("s"))
            a.connect("activate", lambda _a, path, m=method: m(Path(path.get_string())))
            self.add_action(a)

    @property
    def highlights(self):
        """Whether the original scores are shown in TopCoding's colors (win.highlights)."""
        a = self.lookup_action("highlights")
        return a is None or a.get_state().get_boolean()

    def set_highlights(self, on):
        self.lookup_action("highlights").set_state(GLib.Variant.new_boolean(on))
        if self.page is not None:
            self.page.show_highlights()

    def set_spelling(self, on, lang=None):
        """The main window's Check Spelling was switched (on), or a language chosen there
        (lang: the fallback for a chapter whose language can't be told)."""
        self.spell_on = on and self.speller.available
        if lang is not None:
            self.spell_lang = lang
        if self.page is not None:
            self.page.spelling_changed()
        if self.attempt_page is not None:
            self.attempt_page.spelling_changed()

    def language_chosen(self, path, lang):
        """A spelling language was chosen in the main window for the chapter at path: the
        answers to its assessment are checked in it too."""
        self.spell_lang = lang
        if self.page is not None and path is not None and self.page.goes_with(Path(path)):
            self.page.set_language(lang)

    def update_actions(self):
        """The practice page's actions work while it is shown and its draft was read; the
        question keys and Finish also on an attempt's page; Start, Link and Discard on a
        test's page."""
        if self.released:
            return
        visible = self.nav.get_visible_page()
        page = self.page if self.page is not None and visible is self.page else None
        attempt = self.attempt_page if self.attempt_page is not None and visible is self.attempt_page else None
        ready = page is not None and page.attempt is not None
        for name in PRACTICE_ACTIONS:
            self.lookup_action(name).set_enabled(ready)
        shown = page if ready else attempt
        if shown is not None and shown.current in shown.numbers:  # no previous before the first, nor next after the last
            i = shown.numbers.index(shown.current)
            self.lookup_action("prev-question").set_enabled(i > 0)
            self.lookup_action("next-question").set_enabled(i + 1 < len(shown.numbers))
        self.lookup_action("sidebar").set_enabled(shown is not None)
        self.lookup_action("finish").set_enabled((ready and page.can_finish()) or attempt is not None)
        self.lookup_action("scores").set_enabled(ready and bool(page.graded_numbers()))
        self.lookup_action("scores").set_state(GLib.Variant.new_boolean(ready and page.all_scores_shown()))
        if shown is not None:
            self.lookup_action("sidebar").set_state(GLib.Variant.new_boolean(shown.list_pane.get_visible()))
        on_test = self.test_page is not None and visible is self.test_page
        self.lookup_action("link").set_enabled(on_test)
        self.lookup_action("start").set_enabled(on_test)
        self.lookup_action("discard").set_enabled((on_test or attempt is not None) and self.test_page is not None
                                                  and self.test_page.t.has_draft)

    def _questions_page(self):
        """The practice page or the attempt page, whichever is shown."""
        visible = self.nav.get_visible_page()
        return self.attempt_page if self.attempt_page is not None and visible is self.attempt_page else self.page

    def tell(self, message):
        """A message from the clock (C4): shown now if the window is in front, else when it next is."""
        if self._in_front():
            self.toast(message)
        else:
            self._waiting.append(message)

    def _in_front(self):
        return self.is_active()

    def front_changed(self):
        """The window came to the front, or left it."""
        if self.released or not self._in_front():
            return
        waiting, self._waiting = self._waiting, []
        for message in waiting:
            self.toast(message)

    def toast(self, msg, button=None, callback=None):
        if self.released:
            return None
        t = Adw.Toast(title=msg, timeout=6 if button else 4, use_markup=False)  # titles and errors, not markup (CR8)
        if button:
            t.set_button_label(button)
            t.set_priority(Adw.ToastPriority.HIGH)  # an Undo shows at once, not after the toasts before it
            t.connect("button-clicked", lambda *_: callback())
        self.toasts.add_toast(t)
        return t

    # -- the list ---------------------------------------------------------------------

    def refresh(self):
        """List the assessments again (in the background)."""
        WORKER.run(lambda root=assessments_root(), tests=custom_tests_root(), notes=notes_root():
                   _listing(root, tests, notes),
                   done=self._listed, failed=self._list_failed)

    def _listed(self, result):
        if self.released:
            return
        resolved, broken, tests, broken_tests = result
        for g in self._groups:
            self.prefs.remove(g)
        self._groups = []
        broken = broken + broken_tests
        self._titles = ({a.folder: a.report.title for a, _ch in resolved} | {t.folder: t.title for t, _b, _c in tests}
                        | {f: f.name for f, _r in broken})
        books = {}  # {its folder's name, or None: [(sort key, row)]}
        for a, ch in resolved:
            row = AssessmentRow(a, ch, title=a.report.title, subtitle=_row_subtitle(a, ch),
                                activatable=True, use_markup=False)
            row.add_prefix(Gtk.Image(icon_name="x-office-document-symbolic"))
            key = ((ch.number or 0) if ch is not None else 0, a.report.title.casefold())
            books.setdefault(ch.path.parent.name if ch is not None else None, []).append((key, row, a.folder))
        for t, book, chapters in tests:
            row = TestRow(t, book, chapters, title=t.title, subtitle=_test_subtitle(t, book, chapters),
                          activatable=True, use_markup=False)
            row.add_prefix(Gtk.Image(icon_name="checkbox-checked-symbolic"))
            key = (min((ch.number or 0 for ch in chapters), default=0), t.title.casefold())
            books.setdefault(book.path.name if book is not None else None, []).append((key, row, t.folder))
        for name in sorted((b for b in books if b is not None), key=str.casefold) + ([None] if None in books else []):
            group = Adw.PreferencesGroup(title=GLib.markup_escape_text(name) if name else "Not attached",
                                         description=None if name else "Attach or link one from its page's menu")
            for _key, row, folder in sorted(books[name], key=lambda item: item[0]):
                row.add_suffix(_trash_button(folder, row.get_title()))
                row.add_suffix(Gtk.Image(icon_name="go-next-symbolic"))
                row.connect("activated", _row_activated)
                group.add(row)
            self._add_group(group)
        if broken:
            group = Adw.PreferencesGroup(title="Couldn't Be Read",
                                         description="These folders in the assessments' and tests' folders aren't "
                                                     "ones this version can read.")
            for folder, reason in broken:
                row = Adw.ActionRow(title=folder.name, subtitle=reason, use_markup=False)
                row.add_suffix(_trash_button(folder, folder.name))
                group.add(row)
            self._add_group(group)
        self.list_stack.set_visible_child_name("list" if self._groups else "empty")

    def _add_group(self, group):
        self.prefs.add(group)
        self._groups.append(group)

    def _list_failed(self, error):
        if self.released:
            return
        self.list_stack.set_visible_child_name("empty")
        self.toast(f"Couldn't list the tests and assessments: {getattr(error, 'strerror', None) or error}")

    def remove(self, folder):
        """A row's trash button: move the assessment's or the test's folder, with its
        draft and attempts, to the Trash, with Undo on the toast."""
        if (self.page is not None and self.page.a.folder == folder) or \
                (self.test_page is not None and self.test_page.t.folder == folder):
            return  # the list is shown only once its page has gone
        title = self._titles.get(folder, folder.name)
        WORKER.run(lambda: trash_path(folder), done=lambda _r: self._removed(folder, title),
                   failed=lambda e: self.released or self.toast(
                       f"Couldn't move “{title}” to Trash: {getattr(e, 'message', None) or getattr(e, 'strerror', None) or e}"))

    def _removed(self, folder, title):
        if self.released:
            return
        self.toast(f"“{title}” moved to Trash", "Undo", lambda: self.restore(folder, title))
        self.refresh()
        self.assessments_changed()

    def restore(self, folder, title):
        """Undo on the toast: the folder back from the Trash."""
        WORKER.run(lambda: _untrash(folder), done=lambda result: self._restored(folder, title, result),
                   failed=lambda e: self.released or self.toast(
                       f"Couldn't put “{title}” back: {getattr(e, 'strerror', None) or e}"))

    def _restored(self, folder, title, result):
        if self.released:
            return
        if result == "exists":
            self.toast(f"{folder.name} exists again, so “{title}” was left in the Trash")
        elif result == "missing":
            self.toast(f"“{title}” wasn't found in the Trash")
        self.refresh()
        self.assessments_changed()

    def assessments_changed(self):
        """An import, a Replace, a finished attempt or a new link: the list and the main
        window's chapter buttons and menus show it."""
        if self.on_changed is not None:
            self.on_changed()

    # -- practicing -------------------------------------------------------------------

    def open_assessment(self, assessment, chapter):
        """Show the practice page of an assessment (chapter: the chapter it goes with, or None)."""
        if self.page is not None and self.page.a.folder == assessment.folder:
            self.nav.pop_to_page(self.page)
            return
        if self.page is not None or self.test_page is not None:
            self.nav.pop_to_tag("list")  # the old page is saved and let go when it pops
        self.page = PracticePage(self, assessment, _chapter_label(chapter), chapter)
        self.nav.push(self.page)
        self.update_actions()

    def open_folder(self, folder, then=None):
        """Show the practice page of the assessment in folder (from the main window); then(),
        if given, once it is shown."""
        WORKER.run(lambda notes=notes_root(): _one(Path(folder), notes),
                   done=lambda t: self.released or self.open_assessment(*t) or (then and then()),
                   failed=lambda e: self.toast(f"Couldn't open the assessment: {getattr(e, 'strerror', None) or e}"))

    def _page_popped(self, page):
        if isinstance(page, PracticePage) and not page.released:
            page.flush()
            page.release()
        if isinstance(page, AttemptPage) and not page.released:
            page.flush()
            page.release()
        if isinstance(page, (TestPage, ReviewPage)):
            page.release()
        if page is self.page:
            self.page = None
        if page is self.test_page:
            self.test_page = None
            for other in (self.attempt_page, self.review_page):  # (popped with it)
                if other is not None:
                    if isinstance(other, AttemptPage):
                        other.flush()
                    other.release()
            self.attempt_page = self.review_page = None
        if page is self.attempt_page:
            self.attempt_page = None
        if page is self.review_page:
            self.review_page = None
        if isinstance(page, (AttemptPage, ReviewPage)):
            self.refresh_test()
        self.update_actions()
        self.refresh()

    # -- tests ------------------------------------------------------------------------

    def open_test(self, test, book, chapters):
        """Show a test's page (book and chapters: what its link found, None and [] for none)."""
        if self.test_page is not None and self.test_page.t.folder == test.folder:
            self.test_page.set_test(test, book, chapters, self.rules.choice_scoring())
            self.nav.pop_to_page(self.test_page)
            return
        if self.page is not None or self.test_page is not None:
            self.nav.pop_to_tag("list")
        self.test_page = TestPage(test, book, chapters, self.rules.choice_scoring())
        self.nav.push(self.test_page)
        self.update_actions()
        self.refresh_test()
        if test.has_draft:  # straight back into the attempt in progress (C5)
            self.start_attempt()

    def refresh_test(self):
        """Read the test page's test and its attempts again (in the background)."""
        page = self.test_page
        if page is None:
            return
        WORKER.run(lambda t=page.t: _attempts(t), done=lambda r: self._attempts_read(page, *r),
                   failed=lambda e: self.toast(f"Couldn't list the attempts: {getattr(e, 'strerror', None) or e}"))

    def _attempts_read(self, page, test, attempts):
        if self.released or page is not self.test_page:
            return
        page.set_attempts(test, attempts)
        self.update_actions()

    def start_attempt(self):
        """Start Attempt (A2), or Resume Attempt (C5): the attempt page, its clock running."""
        page = self.test_page
        if page is None or self.attempt_page is not None:
            return
        WORKER.run(lambda t=page.t, rule=self.rules.choice_scoring(): _start(t, rule),
                   done=lambda r: self._open_attempt(page, r),
                   failed=lambda e: self.toast(f"Couldn't start the attempt: {getattr(e, 'strerror', None) or e}"))

    def _open_attempt(self, page, started):
        if self.released or page is not self.test_page or self.attempt_page is not None:
            return
        test, version, attempt, number = started
        page.t = test
        page.show_state()
        if attempt is None:
            self.toast("The attempt in progress couldn't be read; it was kept as draft-unreadable in the test's folder")
            self.refresh_test()
            return
        if self.review_page is not None:
            self.nav.pop_to_page(page)
        self.attempt_page = AttemptPage(self, test, version, attempt, number, page.chapters)
        self.nav.push(self.attempt_page)
        self.update_actions()

    def finish_attempt(self):
        """Finish Attempt: on the practice page, or on an attempt's (A6), asking first when
        questions have no answer."""
        ap = self._questions_page()
        if ap is not self.attempt_page or ap is None:
            if self.page is not None:
                self.page.finish_attempt()
            return
        unanswered = ap.unanswered()
        if not unanswered:
            self._finish(ap)
            return
        n = len(unanswered)
        dlg = Adw.AlertDialog(heading="Finish This Attempt?",
                              body=f"{n} question{'s have' if n != 1 else ' has'} no answer. Finishing stops the "
                                   "clock, scores the choice questions and shows the answers.")
        dlg.add_response("cancel", "Keep Going")
        dlg.add_response("finish", "Finish Attempt")
        dlg.set_response_appearance("finish", Adw.ResponseAppearance.SUGGESTED)
        dlg.set_default_response("cancel")
        dlg.set_close_response("cancel")
        dlg.connect("response", lambda _d, response: response == "finish" and self._finish(ap))
        dlg.present(self)

    def _finish(self, ap):
        if ap.released or ap is not self.attempt_page:
            return
        snapshot = ap.snapshot()
        ap.done = True  # (nothing more is written for it)
        ap.set_sensitive(False)
        WORKER.run(lambda f=ap.file, s=snapshot, test=ap.test: f.finish(s, test),
                   done=lambda a: self._finished(ap, a), failed=lambda e: self._finish_failed(ap, e))

    def _finished(self, ap, attempt):
        if self.released:
            return
        attempt.number = ap.number
        self.toast(f"Attempt {ap.number} finished")
        if self.test_page is not None:
            self.test_page.t.has_draft = False
            self.nav.pop_to_page(self.test_page)
            self.review_page = ReviewPage(ap.test, attempt)
            self.nav.push(self.review_page)
        self.update_actions()

    def _finish_failed(self, ap, error):
        if self.released or ap.released:
            return
        ap.done = False
        ap.set_sensitive(True)
        self.toast(f"Couldn't finish the attempt: {getattr(error, 'strerror', None) or error}")

    def open_review(self, attempt):
        """An attempt's row on the test page: its review (A7), unless one is in progress (D5)."""
        page = self.test_page
        if page is None or page.t.has_draft:
            return
        WORKER.run(lambda t=page.t: _review(t, attempt), done=lambda r: self._show_review(page, *r, attempt),
                   failed=lambda e: self.toast(f"Couldn't open the attempt: {getattr(e, 'strerror', None) or e}"))

    def _show_review(self, page, test, results, attempt):
        if self.released or page is not self.test_page or self.attempt_page is not None:
            return
        if self.review_page is not None:
            self.nav.pop_to_page(page)
        self.review_page = ReviewPage(test, attempt, results)
        self.nav.push(self.review_page)

    def discard_attempt(self):
        """Discard Attempt (A9): the attempt in progress to the Trash, with Undo."""
        page = self.test_page
        if page is None or not page.t.has_draft:
            return
        if self.attempt_page is not None:
            self.attempt_page.flush()  # (its draft goes to the Trash as it is)
            self.attempt_page.done = True
            self.nav.pop_to_page(page)
        draft = page.t.folder / custom_tests.DRAFT
        WORKER.run(lambda: trash_path(draft), done=lambda _r: self._discarded(draft),
                   failed=lambda e: self.released or self.toast(
                       f"Couldn't discard the attempt: {getattr(e, 'message', None) or getattr(e, 'strerror', None) or e}"))

    def _discarded(self, draft):
        if self.released:
            return
        if self.test_page is not None:
            self.test_page.t.has_draft = False
            self.test_page.show_state()
        self.toast("Attempt discarded", "Undo", lambda: self._restore_file(draft, "the attempt"))
        self.refresh_test()
        self.update_actions()

    def export_answers(self, path):
        """Export Answers… (E1): the attempt in the file at path, as an answers file."""
        self._answers(path, self._choose_answers_file)

    def copy_answers(self, path):
        """Copy Answers (E2): the same text on the clipboard, to paste into a chat."""
        self._answers(path, self._copy_answers)

    def _answers(self, path, then):
        page = self.test_page
        if page is None:
            return
        if page.t.has_draft:  # (E4, D5)
            self.toast("Finish or discard the attempt in progress first")
            return
        WORKER.run(lambda t=page.t, now=attempt_page.NOW(): _answers_text(t, path, now),
                   done=lambda r: self.released or then(*r),
                   failed=lambda e: self.toast(f"Couldn't write the answers: {getattr(e, 'strerror', None) or e}"))

    def _copy_answers(self, text, _name):
        self.get_clipboard().set(text)
        self.toast("Answers copied: paste them into a chat with Claude")

    def _choose_answers_file(self, text, name):
        fd = Gtk.FileDialog(title="Export Answers", modal=True, initial_name=name)
        folder = self.state.get("answers_folder") or GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DOWNLOAD)
        if folder and Path(folder).is_dir():
            fd.set_initial_folder(Gio.File.new_for_path(folder))

        def done(dialog, res):
            try:
                gf = dialog.save_finish(res)
            except GLib.Error:
                return  # dismissed
            if gf is not None and not self.released:
                self.write_answers(gf, text)

        fd.save(self, None, done)

    def write_answers(self, gfile, text):
        """Write the answers file the save dialog chose, and remember its folder."""
        path = gfile.get_path()
        if path is None:  # (CR27)
            self.toast(f"{gfile.get_basename() or gfile.get_uri()} isn't on this computer, so the answers can't be "
                       "saved there")
            return
        path = Path(path)
        WORKER.run(lambda: _write_text(path, text), done=lambda _r: self._answers_written(path),
                   failed=lambda e: self.released or self.toast(
                       f"Couldn't save {path.name}: {getattr(e, 'strerror', None) or e}"))

    def _answers_written(self, path):
        if self.released:
            return
        self.state["answers_folder"] = str(path.parent)
        save_state(self.state)
        self.toast(f"Answers saved as {path.name}")

    # -- practice scores (R38's V1, V2, P6, K4) ------------------------------------------

    def show_practice_scores(self, open_path=None):
        """Practice Scores…: the open assessment's attempts and their scores; with
        open_path, that attempt's results."""
        page = self.page
        if page is None:
            return
        if self.practice_dialog is not None:
            self.practice_dialog.close()
        self.practice_dialog = PracticeScoresDialog(self, page.a, open_path)
        self.practice_dialog.present(self)

    def export_practice(self, path):
        """Export Answers… (P6): a practice attempt as an answers file."""
        self._practice_answers(path, self._choose_answers_file)

    def copy_practice(self, path):
        """Copy Answers (P6): the same text on the clipboard."""
        self._practice_answers(path, self._copy_answers)

    def _practice_answers(self, path, then):
        page = self.page
        if page is None:
            return
        WORKER.run(lambda a=page.a, now=attempt_page.NOW(), lang=page.lang: _practice_text(a, path, now, lang),
                   done=lambda r: self.released or then(*r),
                   failed=lambda e: self.released or self.toast(_answers_refused(e)))

    def remove_practice_results(self, path):
        """Remove Results (K4): a practice attempt's results to the Trash, with Undo."""
        page = self.page
        if page is None:
            return
        results = Path(page.a.folder) / store.RESULTS / f"{Path(path).stem}.txt"
        WORKER.run(lambda: _trash_results(results), done=lambda _r: self._practice_results_removed(results),
                   failed=lambda e: self.released or self.toast(
                       f"Couldn't move the results to Trash: {getattr(e, 'message', None) or getattr(e, 'strerror', None) or e}"))

    def _practice_results_removed(self, results):
        if self.released:
            return
        self.toast("Results moved to Trash", "Undo", lambda: self._restore_file(results, "the practice results"))
        self._practice_changed()

    def _practice_changed(self):
        """Practice results came or went: Practice Scores, the question list's last time
        (V4) and the list's row (V5) show it."""
        if self.released:
            return
        self.refresh()
        if self.practice_dialog is not None:
            self.practice_dialog.reload()
        if self.page is not None:
            self.page.reload_last()

    # -- Rate with Claude… (R38's F, W, B) ----------------------------------------------

    @staticmethod
    def can_rate():
        """Whether Rate with Claude… is offered: not in a snap or a Flatpak (D11)."""
        return not rating.confined()

    def rate_practice(self, path):
        """Rate with Claude… for a practice attempt of the open assessment (F2, V1, V2, V8)."""
        page = self.page
        if page is None:
            return
        a, lang, root = page.a, page.lang, assessments_root()
        self._ask_rate(str(path), "practice", lambda now: _practice_job(a, Path(path), now, lang, root))

    def rate_test(self, path):
        """Rate with Claude… for a finished attempt at the open test (F2)."""
        page = self.test_page
        if page is None:
            return
        t, root = page.t, custom_tests_root()
        self._ask_rate(str(path), "test", lambda now: _test_job(t, Path(path), now, root))

    def rate_again(self, job):
        """Try Again after a run that failed: W1 for the same attempt, whatever is open."""
        self._ask_rate(job.key, job.kind, job.again)

    def _ask_rate(self, key, kind, make):
        if RATER.running:  # (W7)
            self.toast("This attempt is being rated" if RATER.is_rating(key) else "Another attempt is being rated")
            return
        command, model, timeout = self.rules.rater()
        now = attempt_page.NOW()
        WORKER.run(lambda: (Rater.prepare(command), make(now)),
                   done=lambda r: self.released or self._confirm_rate(key, kind, make, model, timeout, *r),
                   failed=lambda e: self.released or self._rate_refused(e, lambda: self._ask_rate(key, kind, make)))

    def _confirm_rate(self, key, kind, make, model, timeout, found, job):
        """W1: what is sent, as whom, and what it costs; then the run."""
        command, version, email = found
        title, text, answered, earlier, store_fn = job
        if RATER.running:
            self.toast("Another attempt is being rated")
            return
        if not answered:
            self.toast("This attempt has no answer for Claude to rate")
            return
        n = f"{answered} answer{'s' if answered != 1 else ''}"
        twice = kind == "practice"  # (S5)
        body = (f"Claude Code will rate your {n} as {email}{', twice, and keep the mean of the two ratings' if twice else ''}. "
                "It sends the questions, the sample answers and your answers to Claude. "
                f"{'Each rating takes' if twice else 'A rating takes'} a few minutes and counts toward your Claude "
                "plan's usage.")
        if earlier:
            body += f" It is rated already, {earlier}. The new results replace these, and those are kept."
        dlg = Adw.AlertDialog(heading="Rate This Attempt with Claude?", body=body)
        dlg.add_response("cancel", "Cancel")
        dlg.add_response("rate", "Rate Again" if earlier else "Rate")
        dlg.set_response_appearance("rate", Adw.ResponseAppearance.SUGGESTED)
        dlg.set_default_response("rate")
        dlg.set_close_response("cancel")

        def answered_(_d, response):
            if response != "rate" or self.released:
                return
            try:
                RATER.start(Job(key, kind, title, text, store_fn, times=2 if twice else 1, command=command,
                                version=version, model=model, timeout=timeout, again=make))
            except rating.RateFailed as e:
                self.toast(str(e))
        dlg.connect("response", answered_)
        dlg.present(self)

    def _rate_refused(self, error, again):
        """Why Rate with Claude… can't start (F3–F5, P5). again: asks once more, offered when
        it is Claude Code that wasn't ready."""
        if isinstance(error, (rating.RateFailed, store.NoSample)):
            message = str(error) if isinstance(error, rating.RateFailed) else _answers_refused(error)
        else:
            message = f"The answers couldn't be written: {getattr(error, 'strerror', None) or error}"
        ready = not isinstance(error, rating.RateFailed) or message == rating.NO_PLUGIN
        self._rate_dialog("Can't Rate with Claude", message, fix=getattr(error, "fix", None),
                          again=None if ready else again)

    def rating_event(self, event, job, detail):
        """The app's run (rater.RATER) started, ticked or ended (W4, B2, W9)."""
        if self.released:
            return
        if self.practice_dialog is not None:
            self.practice_dialog.rating_changed()
        if self.review_page is not None:
            self.review_page.rating_changed()
        if event == "rated":
            found, _stored, score = detail
            shown = score.score if job.kind == "practice" else score
            self.toast(f"Rated: {shown}" if shown is not None else "Rated: no questions counted", "Show",
                       lambda: self._show_rated(job, found))
            if job.kind == "practice":
                self._practice_changed()
            else:
                self._results_changed()
        elif event == "failed":
            message, kept, fix = detail
            self._rate_dialog("Couldn't Rate the Attempt", message, kept, fix, lambda: self.rate_again(job))
        elif event == "cancelled":
            self.toast("Rating cancelled")

    def _rate_dialog(self, heading, message, kept=None, fix=None, again=None):
        """W9: why, in words. fix: the claude command that puts it right, which Open Terminal
        types for you (the dialog stays, for Try Again after it); again: tries once more."""
        body = message if message.endswith((".", "?", "!")) else message + "."
        dlg = Adw.AlertDialog(heading=heading, body=body + (f" The results are kept as {kept.name}." if kept else ""))
        if kept is not None:  # (B3)
            dlg.add_response("show", "Show File")
        dlg.add_response("ok", "OK" if again is None else "Close")
        dlg.set_default_response("ok")
        dlg.set_close_response("ok")
        if again is not None:
            dlg.add_response("again", "Try Again")
            dlg.set_response_appearance("again", Adw.ResponseAppearance.SUGGESTED)
            dlg.set_default_response("again")
        if fix is not None:
            line = rating.fix_line(fix, self.rules.rater()[0])
            button = Gtk.Button(label="Open Terminal", halign=Gtk.Align.CENTER, css_classes=["pill"],
                                tooltip_text=f"Types “{line}” in a terminal; press Enter there to run it")
            button.connect("clicked", lambda _b: self._open_terminal(line))
            dlg.set_extra_child(button)

        def answered(_d, response):
            if response == "show":
                Gtk.FileLauncher(file=Gio.File.new_for_path(str(kept))).open_containing_folder(self, None, None)
            elif response == "again" and not self.released:
                again()
        dlg.connect("response", answered)
        dlg.present(self)

    def _open_terminal(self, line):
        if not open_terminal(line):
            self.get_clipboard().set(line)
            self.toast("No terminal could be opened, so the command was copied: paste it in one")

    def _show_rated(self, job, found):
        """The toast's Show (B2): the results just stored."""
        if self.released:
            return
        if job.kind == "practice":
            folder = found.assessment.folder
            if self.page is not None and self.page.a.folder == folder:
                self.nav.pop_to_page(self.page)
                self.show_practice_scores(Path(job.key))
            else:
                self.open_folder(folder, then=lambda: self.show_practice_scores(Path(job.key)))
            return
        WORKER.run(lambda notes=notes_root(): custom_tests.resolve(found.test.link, library.scan(notes), notes),
                   done=lambda r: self._open_rated_test(found, r))

    def _open_rated_test(self, found, resolved):
        if self.released or self.attempt_page is not None:
            return
        self.open_test(found.test, *resolved)
        if not self.test_page.t.has_draft:
            self.open_review(found.attempt)

    def remove_attempt(self, path):
        """A finished attempt's trash button: its file to the Trash, with Undo."""
        WORKER.run(lambda: trash_path(path), done=lambda _r: self._attempt_removed(path),
                   failed=lambda e: self.released or self.toast(
                       f"Couldn't move the attempt to Trash: {getattr(e, 'message', None) or getattr(e, 'strerror', None) or e}"))

    def _attempt_removed(self, path):
        if self.released:
            return
        self.toast("Attempt moved to Trash", "Undo", lambda: self._restore_file(path, "the attempt"))
        self.refresh_test()

    def _restore_file(self, path, what):
        WORKER.run(lambda: _untrash(path), done=lambda result: self._file_restored(result, what),
                   failed=lambda e: self.released or self.toast(f"Couldn't put {what} back: "
                                                                f"{getattr(e, 'strerror', None) or e}"))

    def _file_restored(self, result, what):
        if self.released:
            return
        if result == "exists":
            self.toast(f"Something is in its place again, so {what} was left in the Trash")
        elif result == "missing":
            self.toast(f"{what[:1].upper() + what[1:]} wasn't found in the Trash")
        if what == "the results":
            self._results_changed()
        elif what == "the practice results":
            self._practice_changed()
        else:
            self.refresh_test()

    def open_test_row(self, row):
        self.open_test(row.test, row.book, row.chapters)

    def ask_link(self):
        """Link to Book and Chapters…: the open test's book and chapters."""
        page = self.test_page
        if page is None:
            return
        WORKER.run(lambda notes=notes_root(), t=page.t: _test_link(t, notes),
                   done=lambda found: self._ask_link(page, *found),
                   failed=lambda e: self.toast(f"Couldn't list the books: {getattr(e, 'strerror', None) or e}"))

    def _ask_link(self, page, books, book, chapters, after_import=False):
        if self.released or page is not self.test_page:
            return
        if after_import:
            heading, body = "Link This Test to a Book?", (f"“{page.t.title}”: {custom_tests.describe_questions(page.t.facts)}. "
                                                         "Which book, and which of its chapters, does it go with?")
        else:
            heading, body = "Link to Book and Chapters", f"Which book, and which of its chapters, does “{page.t.title}” go with?"
        self.link_form = link_dialog(self, heading, body, books, book, chapters, "Link",
                                     "Skip" if after_import else "Cancel",
                                     lambda b, chs: self._link(page, b, chs), on_closed=self._link_closed)

    def _link_closed(self):
        self.link_form = None

    def _link(self, page, book, chapters):
        link = custom_tests.link_for(book.path, [ch.path for ch in chapters], notes_root()) if book is not None else None
        WORKER.run(lambda t=page.t: custom_tests.set_link(t, link),
                   done=lambda t: self._linked(page, t, book, chapters),
                   failed=lambda e: self.toast(f"Couldn't link it: {getattr(e, 'strerror', None) or e}"))

    def _linked(self, page, test, book, chapters):
        if self.released:
            return
        if page is self.test_page:
            page.set_link(test, book, chapters)
        self.toast(f"Linked to “{book.name}”" if book is not None else "Not linked to a book now")

    # -- importing --------------------------------------------------------------------

    def choose_file(self, chapter=None, title=None):
        """Import…: pick a .txt file. chapter: the chapter it is imported for (its button
        or menu in the chapter list): a report then goes with it without asking, and a
        test's link dialog offers it. title: the file dialog's, if not Import Test or Report."""
        fd = Gtk.FileDialog(title=title or "Import Test or Report", modal=True)
        downloads = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DOWNLOAD)
        if downloads:
            fd.set_initial_folder(Gio.File.new_for_path(downloads))
        txt = Gtk.FileFilter(name="Tests and TopCoding reports (*.txt)")
        txt.add_pattern("*.txt")
        txt.add_pattern("*.TXT")
        filters = Gio.ListStore.new(Gtk.FileFilter)
        filters.append(txt)
        fd.set_filters(filters)
        fd.set_default_filter(txt)

        def done(dialog, res):
            try:
                gf = dialog.open_finish(res)
            except GLib.Error:
                return  # dismissed
            if gf is not None and not self.released:
                self.import_file(gf, chapter)

        fd.open(self, None, done)

    def import_file(self, gfile, chapter=None):
        """Read the file and tell its kind (R37, I1), then ask what to do with it. A report:
        its chapter (unless it is imported for one: chapter, as in choose_file), or whether
        to replace the report it is another download of; nothing is written before that. A
        test is imported (or replaces its earlier version, if you say so), then linked."""
        path = gfile.get_path()
        if path is None:  # not a file on this computer (CR27)
            self.toast(f"{gfile.get_basename() or gfile.get_uri()} isn't on this computer, so it can't be imported")
            return
        path = Path(path)
        WORKER.run(lambda root=assessments_root(), tests=custom_tests_root(), notes=notes_root():
                   _prepare(path.name, root, tests, notes, chapter, path=path),
                   done=self._ask_import, failed=lambda e: self._import_failed(path.name, e))

    def paste(self):
        """Paste Test or Results: the clipboard's text, imported as a file is (R37, I8)."""
        ref = weakref.ref(self)  # (not the window itself: the clipboard may answer after it closed)
        self.get_clipboard().read_text_async(None, lambda cb, result: _pasted(ref, cb, result))

    def import_text(self, text):
        if self.released:
            return
        if not (text or "").strip():
            self.toast("The clipboard has no text to import")
            return
        WORKER.run(lambda root=assessments_root(), tests=custom_tests_root(), notes=notes_root():
                   _prepare(PASTED, root, tests, notes, text=text),
                   done=self._ask_import, failed=lambda e: self._import_failed(PASTED, e))

    def _ask_import(self, imp):
        if self.released:
            return
        if isinstance(imp, custom_tests.Found):
            self._explain(imp)
            return
        if isinstance(imp, TestImport):
            self._ask_test(imp)
            return
        if isinstance(imp, ResultsImport):
            self._ask_results(imp)
            return
        if imp.duplicate is not None:
            self._ask_replace(imp)
            return
        if imp.for_chapter:
            self._import(imp, imp.chapter)
            return
        r = imp.report
        body = (f"{len(r.questions)} question{'s' if len(r.questions) != 1 else ''}"
                + (f", completed {_when(r)}" if _when(r) else "")
                + (f", scored {_final(r)}." if r.final_result is not None else ", not graded yet.")
                + " Which chapter does it go with?")
        chapter_dialog(self, f"Import “{r.title}”", body, imp.books, imp.chapter, "Import",
                       lambda ch: self._import(imp, ch))

    def _import(self, imp, chapter):
        link = store.link_for(chapter.path, notes_root()) if chapter is not None else None
        WORKER.run(lambda root=assessments_root(): store.import_report(root, imp.data, imp.report, imp.name, link),
                   done=lambda a: self._imported(a, chapter, f"Imported “{a.report.title}”"),
                   failed=lambda e: self._import_failed(imp.name, e))

    def _ask_replace(self, imp):
        old, new = imp.duplicate.report, imp.report
        body = f"“{old.title}”" + (f", completed {_when(old)}," if _when(old) else "") + " is already imported."
        if new.graded and not old.graded:
            body += " This file has its scores and feedback: Replace adds them."
        elif old.graded and not new.graded:
            body += " That one has scores and feedback, and this file has none: Replace would take them away."
        else:
            body += " Replace puts this file in its place."
        body += " Your practice drafts and earlier attempts stay either way."
        dlg = Adw.AlertDialog(heading="Report Already Imported", body=body)
        dlg.add_response("skip", "Skip")
        dlg.add_response("replace", "Replace")
        if new.graded and not old.graded:
            dlg.set_response_appearance("replace", Adw.ResponseAppearance.SUGGESTED)
        elif old.graded and not new.graded:
            dlg.set_response_appearance("replace", Adw.ResponseAppearance.DESTRUCTIVE)
        dlg.set_default_response("skip")
        dlg.set_close_response("skip")
        dlg.connect("response", lambda _d, response: self._replace(imp) if response == "replace"
                    else self.toast(f"Skipped: “{old.title}” was already imported"))
        dlg.present(self)

    def _replace(self, imp):
        if self.page is not None and self.page.a.folder == imp.duplicate.folder:
            self.page.flush()  # (written before the Replace: the worker runs them in turn)
        WORKER.run(lambda notes=notes_root(): _replaced(imp, notes),
                   done=lambda t: self._imported(*t, f"Replaced “{t[0].report.title}”"
                                                 + (": its scores and feedback are in" if t[0].report.graded and
                                                    not imp.duplicate.report.graded else "")),
                   failed=lambda e: self._import_failed(imp.name, e))

    def _imported(self, assessment, chapter, message):
        if self.released:
            return
        self.toast(message)
        self.assessments_changed()
        if self.page is not None and self.page.a.folder == assessment.folder:
            self.page.set_report(assessment, _chapter_label(chapter))
            self.nav.pop_to_page(self.page)
        else:
            self.open_assessment(assessment, chapter)

    def _import_failed(self, name, error):
        """name: the file's name, or PASTED."""
        if self.released:
            return
        heading, end = "Couldn't Import the File", " Nothing was imported."
        if isinstance(error, OSError):
            body = f"{name} can't be read: {error.strerror or error}."
        elif isinstance(error, custom_tests.InProgress):
            heading, body, end = "Couldn't Replace the Test", f"{error}.", " Nothing was replaced."
        elif isinstance(error, custom_tests.Gone):  # (G1)
            heading, body = "Couldn't Import the Results", f"{str(error)[:1].upper()}{str(error)[1:]}."
        elif isinstance(error, ResultsRefused):  # (G2)
            heading, body = "Couldn't Import the Results", f"{name}: these results don't fit the attempt. {error}."
        else:  # custom_test_txt.TestFileError, assessment_txt.ReportError: says where in the file
            body = f"{name}: {error}."
            if isinstance(error, ReportError):
                heading = "Couldn't Import the Report"
        dlg = Adw.AlertDialog(heading=heading, body=body + end)
        dlg.add_response("ok", "OK")
        dlg.present(self)

    def _explain(self, found):
        """An answers file was imported: say what it is for."""
        title = found.doc.title
        if found.kind == "answers":
            heading = "This Is an Attempt's Answers"
            body = (f"This file holds the answers of an attempt at “{title}”, exported to be rated. Give it to the "
                    "rater skill in Claude, then import the results file it returns.")
        dlg = Adw.AlertDialog(heading=heading, body=body + " Nothing was imported.")
        dlg.add_response("ok", "OK")
        dlg.present(self)

    def _ask_results(self, imp):
        """What the results say, before anything is stored (G3, K3); Replace when the attempt
        has results already (G4)."""
        f = imp.found
        if imp.practice:
            body = (f"{_practice_score(imp)} for your practice of "
                    f"{custom_tests.day_and_time(f.practice.attempt.finished.astimezone(), comma=True)} at "
                    f"“{f.assessment.report.title}”.{_not_counted(store.practice_score(f.practice.attempt, imp.doc))}")
            folder = "the assessment's folder"
        else:
            body = (f"{imp.doc.total_score} for your attempt of {custom_tests.day_and_time(f.attempt.started.astimezone(), comma=True)} "
                    f"(attempt {f.attempt.number}) at “{f.test.title}”.")
            folder = "the test's folder"
        if f.earlier is not None:
            dlg = Adw.AlertDialog(heading="Replace the Results?",
                                  body=body + f" It is rated already, {f.earlier}. Replace puts these results in "
                                              f"their place, and keeps the earlier ones in {folder}.")
            action, label = "replace", "Replace"
        else:
            dlg = Adw.AlertDialog(heading="Import These Results?", body=body)
            action, label = "import", "Import"
        dlg.add_response("cancel", "Cancel")
        dlg.add_response(action, label)
        dlg.set_response_appearance(action, Adw.ResponseAppearance.SUGGESTED)
        dlg.set_default_response(action)
        dlg.set_close_response("cancel")
        dlg.connect("response", lambda _d, response: response == action and self._store_results(imp))
        dlg.present(self)

    def _store_results(self, imp):
        f = imp.found
        owner, attempt = (f.assessment, f.practice) if imp.practice else (f.test, f.attempt)
        WORKER.run(lambda: store.store_results(owner, attempt, imp.data, imp.doc, "" if imp.name == PASTED else imp.name),
                   done=lambda _r: self._results_stored(imp),
                   failed=lambda e: self.released or self.toast(
                       f"Couldn't keep the results: {getattr(e, 'strerror', None) or e}"))

    def _results_stored(self, imp):
        """The results are in: show them in the attempt's review (G5), unless an attempt is
        in progress (D5). A practice attempt's go to its assessment (K3)."""
        if self.released:
            return
        self.toast(f"Results imported: {_practice_score(imp)}" if imp.practice else "Results imported")
        self.refresh()
        f = imp.found
        if self.attempt_page is not None:  # (taking a test: it stays as it is)
            self.refresh_test()
            return
        if imp.practice:
            self.open_assessment(f.assessment, imp.chapter)
            self._practice_changed()
            return
        self.open_test(f.test, *imp.resolved)
        if not self.test_page.t.has_draft:
            self.open_review(f.attempt)

    def open_tests_for(self, chapter):
        """Tests for This Chapter… (R37, U2): the newest test linked to the chapter (a
        library.Chapter), else the list, saying so."""
        WORKER.run(lambda tests=custom_tests_root(), notes=notes_root(): _newest_for(tests, notes, chapter.path),
                   done=lambda found: self._tests_for(chapter, found),
                   failed=lambda e: self.released or self.toast(
                       f"Couldn't list the tests: {getattr(e, 'strerror', None) or e}"))

    def _tests_for(self, chapter, found):
        if self.released:
            return
        if found is not None:
            self.open_test(*found)
            return
        if self.page is not None or self.test_page is not None:
            self.nav.pop_to_tag("list")
        self.toast(f"No test is linked to “{chapter.title or chapter.path.stem}” yet")

    def remove_results(self, path):
        """Remove Results (G6): the attempt's results to the Trash, with Undo; it is "not
        rated" again."""
        page = self.test_page
        if page is None:
            return
        results = Path(page.t.folder) / custom_tests.RESULTS / f"{Path(path).stem}.txt"
        WORKER.run(lambda: _trash_results(results), done=lambda _r: self._results_removed(results),
                   failed=lambda e: self.released or self.toast(
                       f"Couldn't move the results to Trash: {getattr(e, 'message', None) or getattr(e, 'strerror', None) or e}"))

    def _results_removed(self, results):
        if self.released:
            return
        self.toast("Results moved to Trash", "Undo", lambda: self._restore_file(results, "the results"))
        self._results_changed()

    def _results_changed(self):
        """The test page's attempts, the list and an open review, read again."""
        self.refresh()
        self.refresh_test()
        if self.review_page is not None:
            self.open_review(self.review_page.attempt)

    def _ask_test(self, imp):
        title = imp.test.title
        if imp.duplicate is not None and imp.identical:
            self.toast(f"“{title}” is already imported")
            self.open_test(imp.duplicate, *imp.found)
            return
        if imp.duplicate is None:
            WORKER.run(lambda root=custom_tests_root(): custom_tests.import_test(root, imp.data, imp.test, imp.name),
                       done=lambda t: self._test_imported(t, imp),
                       failed=lambda e: self._import_failed(imp.name, e))
            return
        body = f"“{imp.duplicate.title}” is already imported, and this file is a changed version of it."
        dlg = Adw.AlertDialog(heading="Test Already Imported")
        if imp.duplicate.has_draft:
            dlg.set_body(body + " It has an attempt in progress: finish or discard it, then import the file again.")
            dlg.add_response("cancel", "OK")
        else:
            dlg.set_body(body + " Replace puts this version in its place. Its link stays, and the earlier version "
                                "is kept, with the attempts taken on it.")
            dlg.add_response("cancel", "Cancel")
            dlg.add_response("replace", "Replace")
            dlg.set_response_appearance("replace", Adw.ResponseAppearance.SUGGESTED)
        dlg.set_default_response("cancel")
        dlg.set_close_response("cancel")
        dlg.connect("response", lambda _d, response: response == "replace" and self._replace_test(imp))
        dlg.present(self)

    def _replace_test(self, imp):
        WORKER.run(lambda notes=notes_root(): _test_replaced(imp, notes),
                   done=lambda found: self._test_replaced(*found),
                   failed=lambda e: self._import_failed(imp.name, e))

    def _test_replaced(self, test, book, chapters):
        if self.released:
            return
        self.toast(f"Replaced “{test.title}”")
        self.open_test(test, book, chapters)

    def _test_imported(self, test, imp):
        """A new test is in: show it, and ask what it goes with (R37, I3)."""
        if self.released:
            return
        self.toast(f"Imported “{test.title}”")
        self.open_test(test, None, [])
        self._ask_link(self.test_page, imp.books, imp.book, imp.chapters, after_import=True)

    def drop_files(self, files):
        """Files dropped on the window: the first is imported."""
        if not files:
            return False
        if len(files) > 1:
            self.toast("One file at a time: importing the first")
        self.import_file(files[0])
        return True

    # -- the chapter ------------------------------------------------------------------

    def ask_chapter(self):
        """Attach to Chapter…: the chapter the open assessment goes with."""
        page = self.page
        if page is None:
            return
        WORKER.run(lambda notes=notes_root(), a=page.a: _chapters(a, notes),
                   done=lambda t: self._ask_chapter(page, *t),
                   failed=lambda e: self.toast(f"Couldn't list the chapters: {getattr(e, 'strerror', None) or e}"))

    def _ask_chapter(self, page, books, current):
        if self.released or page is not self.page:
            return
        chapter_dialog(self, "Attach to Chapter", f"Which chapter does “{page.a.report.title}” go with?",
                       books, current, "Attach", lambda ch: self._attach(page, ch))

    def _attach(self, page, chapter):
        link = store.link_for(chapter.path, notes_root()) if chapter is not None else None
        WORKER.run(lambda a=page.a: store.set_chapter(a, link),
                   done=lambda a: self._attached(page, a, chapter),
                   failed=lambda e: self.toast(f"Couldn't attach it: {getattr(e, 'strerror', None) or e}"))

    def _attached(self, page, assessment, chapter):
        if self.released:
            return
        if page is self.page:
            page.a.chapter = assessment.chapter
            page.title.set_subtitle(_chapter_label(chapter))
            page.set_chapter(chapter)
        self.toast(f"Attached to “{chapter.label}”" if chapter is not None else "Not attached to a chapter now")
        self.assessments_changed()

    # -- closing ----------------------------------------------------------------------

    def close_request(self):
        """Save the practice page's draft before the window goes. If it can't be saved,
        ask whether to close anyway."""
        if (self.page is not None or self.attempt_page is not None) and not self._discard:
            try:
                for page in (self.page, self.attempt_page):
                    if page is not None:
                        page.flush(wait=True)
            except OSError as e:
                self._ask_close_anyway(e)
                return True
        else:
            WORKER.wait()
        self._release()
        return False

    def _ask_close_anyway(self, error):
        dlg = Adw.AlertDialog(heading="Your Answers Weren't Saved",
                              body=f"The draft couldn't be written: {error.strerror or error}. Close anyway and lose "
                                   "the latest changes, or keep the window open to try again?")
        dlg.add_response("keep", "Keep Open")
        dlg.add_response("close", "Close Anyway")
        dlg.set_response_appearance("close", Adw.ResponseAppearance.DESTRUCTIVE)
        dlg.set_default_response("keep")
        dlg.set_close_response("keep")

        def answered(_d, response):
            if response == "close":
                self._discard = True
                self.close()
        dlg.connect("response", answered)
        dlg.present(self)

    def _release(self):
        """The window is going: let go of its content, whose handlers hold it (R29), as
        DrawingWindow does."""
        if self.released:
            return
        self.released = True
        if self.page is not None:
            self.page.release()
            self.page = None
        for name in ("test_page", "attempt_page", "review_page"):
            if getattr(self, name) is not None:
                getattr(self, name).release()
                setattr(self, name, None)
        for obj, handler in self._handlers:
            obj.disconnect(handler)
        self._handlers = []
        RATER.unlisten(self)  # (a run goes on: D12)
        for name in self.list_actions():
            self.remove_action(name)
        self.set_focus(None)
        self.set_content(None)
        self.toasts = self.nav = self.list_stack = self.prefs = None
        self._groups = []
        on_closed, self.on_changed, self.on_closed = self.on_closed, None, None
        if on_closed is not None:
            on_closed(self)


def chapter_dialog(parent, heading, body, books, selected, apply_label, on_apply):
    """Ask which chapter (of books, library.scan()'s) something goes with, selected
    first; on_apply(the chapter, or None for none)."""
    chapters = [ch for book in books for ch in book.chapters]
    labels = ["Not attached"] + [f"{ch.path.parent.name} · {ch.path.stem}" for ch in chapters]
    # the choice as the row's subtitle: the row's whole width, where its end would cut the name short
    combo = Adw.ComboRow(title="Chapter", model=Gtk.StringList.new(labels), use_markup=False, enable_search=True,
                         use_subtitle=True, expression=Gtk.PropertyExpression.new(Gtk.StringObject, None, "string"))
    at = next((i for i, ch in enumerate(chapters) if selected is not None and library.same_file(ch.path, selected.path)),
              None)
    combo.set_selected(0 if at is None else at + 1)
    box = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, css_classes=["boxed-list"])
    box.append(combo)
    dlg = Adw.AlertDialog(heading=heading, body=body)
    dlg.set_extra_child(box)
    dlg.add_response("cancel", "Cancel")
    dlg.add_response("apply", apply_label)
    dlg.set_response_appearance("apply", Adw.ResponseAppearance.SUGGESTED)
    dlg.set_default_response("apply")
    dlg.set_close_response("cancel")
    dlg.connect("response", lambda _d, response: response == "apply" and on_apply(
        chapters[combo.get_selected() - 1] if combo.get_selected() > 0 else None))
    dlg.present(parent)
    return dlg


# -- jobs for the worker's thread (no GTK) -------------------------------------------------

def _listing(root, tests_root, notes):
    books = library.scan(notes)
    found, broken = store.list_all(root)
    tests, broken_tests = custom_tests.list_all(tests_root)
    return (store.resolve_links(found, books, notes), broken, custom_tests.resolve_links(tests, books, notes),
            broken_tests)


def _one(folder, notes):
    a = store.load(folder)
    return a, store.resolve(a.chapter, library.scan(notes), notes)


def _prepare(name, root, tests_root, notes, chapter=None, path=None, text=None):
    """What import_file() and import_text() ask about: an Import for a report, a
    TestImport for a test, or the custom_tests.Found of an answers or results file."""
    found = custom_tests.read_import(path) if path is not None else custom_tests.read_import_text(text)
    if found.kind == "answers":
        return found
    books = library.scan(notes)
    if found.kind == "results":
        name = name if path is not None else PASTED
        try:
            practice = store.find_results_practice(root, found.doc)  # (K2)
            if practice is not None:
                return ResultsImport(name, found.data, found.doc, practice,
                                     chapter=store.resolve(practice.assessment.chapter, books, notes))
            try:
                attempt = custom_tests.find_results_attempt(tests_root, found.doc)
            except store.Gone:
                if found.doc.test_id.startswith(store.TEST_ID_PREFIX):
                    raise store.Gone(f"these results are for practice of the assessment “{found.doc.title}”, which "
                                     "isn't imported") from None
                raise
        except ct.TestFileError as e:
            raise ResultsRefused(str(e)) from e
        return ResultsImport(name, found.data, found.doc, attempt, custom_tests.resolve(attempt.test.link, books, notes))
    if found.kind == "report":
        assessments, _broken = store.list_all(root)
        duplicate = store.find_duplicate(assessments, found.doc)
        offered = chapter if chapter is not None else store.suggest(found.doc.title, books)
        return Import(name, found.data, found.doc, duplicate, books, offered, for_chapter=chapter is not None)
    tests, _broken = custom_tests.list_all(tests_root)
    duplicate = custom_tests.find_duplicate(tests, found.doc)
    identical = duplicate is not None and custom_tests.is_identical(duplicate, found.data)
    if chapter is not None:
        book = next((b for b in books if any(library.same_file(c.path, chapter.path) for c in b.chapters)), None)
        chapters = [c for c in book.chapters if library.same_file(c.path, chapter.path)] if book is not None else []
    else:
        book = custom_tests.suggest_book(found.doc.book, books)
        chapters = custom_tests.suggest_chapters(found.doc.chapters, book)
    resolved = custom_tests.resolve(duplicate.link, books, notes) if duplicate is not None else (None, [])
    return TestImport(name if path is not None else "Pasted", found.data, found.doc, duplicate, identical, books,
                      book, chapters, resolved)


def _practice_score(imp):
    """The attempt score of practice results being imported (D4, D5)."""
    return store.practice_score(imp.found.practice.attempt, imp.doc)


def _not_counted(score):
    """" Changed after Reveal, so not counted: question 11." for a store.PracticeScore."""
    if not score.changed:
        return ""
    numbers = [str(n) for n in score.changed]
    listed = numbers[0] if len(numbers) == 1 else f"{', '.join(numbers[:-1])} and {numbers[-1]}"
    return f" Changed after Reveal, so not counted: question{'s' if len(numbers) > 1 else ''} {listed}."


def _replaced(imp, notes):
    a = store.replace_report(imp.duplicate, imp.data, imp.report, imp.name)
    return a, store.resolve(a.chapter, library.scan(notes), notes)


def _test_replaced(imp, notes):
    t = custom_tests.replace_test(imp.duplicate, imp.data, imp.test, imp.name)
    return (t, *custom_tests.resolve(t.link, library.scan(notes), notes))


def _attempts(t):
    """(the test as it is now, its finished attempts) for the test page."""
    test = custom_tests.load(t.folder)
    return test, custom_tests.list_attempts(test)


def _start(t, default_scoring):
    """(the test, its version the attempt is on, the attempt in progress, its number):
    the one in progress, or a new one started now (attempt_page.NOW). The attempt is None
    when a draft was there but couldn't be read."""
    folder = Path(t.folder)
    if (folder / custom_tests.DRAFT).exists():
        attempt = custom_tests.read_draft(t)
    else:
        attempt = custom_tests.start_attempt(t, default_scoring, now=attempt_page.NOW())
    test = custom_tests.load(folder)
    if attempt is None:
        return test, None, None, None
    return test, custom_tests.test_version(test, attempt.test_sha256), attempt, test.attempts + 1


def _answers_text(t, path, now):
    """(an attempt's answers file, its name) for Export Answers and Copy Answers."""
    attempt = next((a for a in custom_tests.list_attempts(t) if a.path == path), None)
    if attempt is None:
        raise FileNotFoundError(f"the attempt {path.name} isn't there any more")
    test = custom_tests.test_version(t, attempt.test_sha256)
    doc = custom_tests.answers_doc(test, attempt, exported=now, app=f"{APP_NAME} {VERSION}")
    return ct.write(doc), custom_tests.answers_name(test.title, attempt)


def _practice_text(a, path, now, language):
    """(a practice attempt's answers file, its name) for Export Answers and Copy Answers (P6)."""
    practice = next((p for p in store.practice_attempts(a) if p.path == path), None)
    if practice is None:
        raise FileNotFoundError(f"the attempt {path.name} isn't there any more")
    doc = store.answers_doc(a, practice, exported=now, app=f"{APP_NAME} {VERSION}", language=language)
    return ct.write(doc), custom_tests.answers_name(a.report.title, practice.attempt)


def _practice_job(a, path, now, language, root):
    """What Rate with Claude… needs for a practice attempt (W1, B1): its title, its
    answers file, how many answers, its earlier attempt score and when, and how to store
    the results. On WORKER."""
    practice = next((p for p in store.practice_attempts(a) if p.path == path), None)
    if practice is None:
        raise FileNotFoundError(f"the attempt {path.name} isn't there any more")
    doc = store.answers_doc(a, practice, exported=now, app=f"{APP_NAME} {VERSION}", language=language)
    earlier = None
    try:
        stored = store.read_results(a, practice)
    except (OSError, ValueError):
        stored = None
    if stored is not None:
        score = store.practice_score(practice.attempt, stored.doc)
        earlier = (f"{ct.format_number(score.score.percent)}%" if score.counted else "with no question counted") + \
            _rated_on(stored)

    def store_fn(data, source):
        results = ct.parse(data)
        found = store.find_results_practice(root, results)  # (K2, D13)
        if found is None:
            raise rating.RateFailed("The results aren't for this attempt")
        kept = store.store_results(found.assessment, found.practice, data, results, source)
        return found, kept, store.practice_score(found.practice.attempt, results)
    return (f"{a.report.title}, attempt {practice.number}", ct.write(doc),
            len(practice.attempt.drafted()), earlier, store_fn)


def _test_job(t, path, now, root):
    """The same for an attempt at a custom test: its open questions answered."""
    text, _name = _answers_text(t, path, now)
    attempt = next(a for a in custom_tests.list_attempts(t) if a.path == path)
    test = custom_tests.test_version(t, attempt.test_sha256)
    answered = sum(1 for q in test.questions if not q.is_choice and attempt.answer(q.number).text.strip())
    earlier = None
    try:
        stored = custom_tests.read_results(t, attempt)
    except (OSError, ValueError):
        stored = None
    if stored is not None:
        earlier = percent(stored.total) + _rated_on(stored)

    def store_fn(data, source):
        results = ct.parse(data)
        found = custom_tests.find_results_attempt(root, results)  # (G1, G2, D13)
        kept = custom_tests.store_results(found.test, found.attempt, data, results, source)
        return found, kept, results.total_score
    return f"{test.title}, attempt {attempt.number}", text, answered, earlier, store_fn


def _rated_on(stored):
    """' on 18 Dec, 11:02': when results were rated (or imported)."""
    when = stored.doc.rated.at if stored.doc.rated is not None else stored.imported
    return f" on {store.day_and_time(when.astimezone(), comma=True)}" if when is not None else ""


def _answers_refused(error):
    """Why the answers couldn't be written: for a question without a sample answer, which (P5)."""
    if isinstance(error, store.NoSample):
        return (f"Question {error.number} has no sample answer, so this attempt can't be rated. Import the report "
                "again once it has one.")
    return f"Couldn't write the answers: {getattr(error, 'strerror', None) or error}"


def _write_text(path, text):
    with atomic_write(path) as f:
        f.write(text)


def store_version(t, attempt):
    return custom_tests.test_version(t, attempt.test_sha256)


def _newest_for(tests_root, notes, path):
    """(test, book, chapters) of the test linked to the chapter at path that was imported
    last, or None."""
    tests, _broken = custom_tests.list_all(tests_root)
    books = library.scan(notes)
    found = []
    for t in tests:
        book, chapters = custom_tests.resolve(t.link, books, notes)
        if any(library.same_file(c.path, path) for c in chapters):
            found.append((t.imported or datetime.min.replace(tzinfo=timezone.utc), t, book, chapters))
    if not found:
        return None
    _when, t, book, chapters = max(found, key=lambda f: f[0])
    return t, book, chapters


def _review(t, attempt):
    """(the test the attempt was taken on, its results or None) for its review. Results
    that can't be read are left out, and said so in the log."""
    test = store_version(t, attempt)
    try:
        return test, custom_tests.read_results(t, attempt)
    except (OSError, ValueError) as e:
        log.warning("can't read the results of %s: %s", attempt.path, e)
        return test, None


def _trash_results(path):
    """The results' .txt to the Trash; its .json goes, as it is read from the .txt again."""
    trash_path(path)
    path.with_suffix(".json").unlink(missing_ok=True)


def _test_link(t, notes):
    """(the books, the test's book and chapters) for Link to Book and Chapters…"""
    books = library.scan(notes)
    return (books, *custom_tests.resolve(t.link, books, notes))


def _untrash(folder):
    """'restored', 'exists' (something is in its place again) or 'missing' (not in the Trash)."""
    if folder.exists():
        return "exists"
    return "restored" if restore_from_trash(folder) else "missing"


def _chapters(a, notes):
    books = library.scan(notes)
    return books, store.resolve(a.chapter, books, notes)


# -- handlers that find their window when the event comes (CR18) ---------------------------

def _close_request(win):
    return win.close_request()


def _activated(win, _pspec):
    if win.released:
        return
    win.front_changed()
    if win.is_active() and win.page is None and win.attempt_page is None:
        win.refresh()  # a sync tool, or the main window, may have changed something


def _popped(nav, page):
    win = nav.get_root()
    if isinstance(win, AssessmentsWindow):
        win._page_popped(page)


def _page_changed(nav, _pspec):
    win = nav.get_root()
    if isinstance(win, AssessmentsWindow):
        win.update_actions()


def _row_activated(row):
    win = row.get_root()
    if isinstance(win, AssessmentsWindow):
        if isinstance(row, TestRow):
            win.open_test_row(row)
        else:
            win.open_assessment(row.assessment, row.chapter)


def _pasted(ref, clipboard, result):
    try:
        text, error = clipboard.read_text_finish(result), None
    except GLib.Error as e:
        text, error = None, e
    win = ref()
    if win is None or win.released:
        return
    if error is not None:
        win.toast(f"Couldn't read the clipboard: {error.message}")
    else:
        win.import_text(text)


def _dropped(target, value, _x, _y):
    win = target.get_widget().get_root()
    return isinstance(win, AssessmentsWindow) and win.drop_files(value.get_files())


def _trash_button(folder, title):
    """A row's button that moves its assessment (folder) to the Trash."""
    button = Gtk.Button(icon_name="user-trash-symbolic", tooltip_text="Move to Trash", valign=Gtk.Align.CENTER,
                        css_classes=["flat"], action_name="win.remove",
                        action_target=GLib.Variant.new_string(str(folder)))
    button.update_property([Gtk.AccessibleProperty.LABEL], [f"Move “{title}” to Trash"])
    return button


# -- text ---------------------------------------------------------------------------------

def _chapter_label(chapter):
    if chapter is None:
        return "Not attached to a chapter"
    number = f"Chapter {chapter.number}" if chapter.number is not None else chapter.label
    return f"{chapter.path.parent.name} · {number}"


def _when(report):
    return f"{report.completed_at:%Y-%m-%d %H:%M}" if report.completed_at else report.completed


def _final(report):
    return f"{report.final_result}" + (f" ({report.final_percent}%)" if report.final_percent else "")


def _test_subtitle(t, book, chapters):
    """'Test · chapters 5, 6 · 4 questions · 15 min' (R37, I6)."""
    parts = ["Test"]
    if book is None and t.link is not None and t.link.book:
        parts.append(f"its book “{t.link.book}” is gone")
    elif chapters:
        parts.append(custom_tests.describe_chapters(chapters))
    f = t.facts
    parts.append(f"{f.questions} question{'' if f.questions == 1 else 's'}")
    if f.target is not None:
        parts.append(ct.format_duration(f.target))
    if t.attempts:
        parts.append(f"{t.attempts} attempt{'s' if t.attempts != 1 else ''}")
    if t.last_result is not None and not t.has_draft:
        parts.append(f"last {percent(t.last_result)}")
    if t.has_draft:
        parts.append(in_progress(t, attempt_page.NOW()))
    return " · ".join(parts)


def _row_subtitle(a, chapter):
    """'Chapter 3 · 2026-11-23 19:05 · 7.10 / 19 (37.4%) · 2 attempts, one in progress'."""
    r = a.report
    parts = []
    if chapter is not None and chapter.number is not None:
        parts.append(f"Chapter {chapter.number}")
    elif chapter is None and a.chapter is not None:
        parts.append(f"its chapter “{a.chapter.title or a.chapter.file}” is gone")
    if _when(r):
        parts.append(_when(r))
    parts.append(_final(r) if r.final_result is not None else "not graded")
    attempts = f"{a.attempts} attempt{'s' if a.attempts != 1 else ''}" if a.attempts else "no attempts yet"
    parts.append(attempts + (", one in progress" if a.has_draft else ""))
    if a.last_practice is not None and a.last_practice.counted:  # (R38's V5)
        parts.append(f"practice {ct.format_number(a.last_practice.score.percent)}%")
    return " · ".join(parts)
