"""The answer editor of assessments and custom tests (assessment_page.py, attempt_page.py):
a plain-text view whose words are checked for spelling as the notes' are, with the same
right-click suggestions and the same Ctrl+Space (assist.py), over one buffer per question,
so each keeps its own undo history."""
from __future__ import annotations

from gi.repository import Gdk, Gio, GLib, Gtk

from .. import spell
from ..completion import count_words
from .assist import AssistPopover, assist_sections, without
from .helpers import weak_handler
from .richtext import CursorMixin, add_spell_tag, mark_misspelled, spelling_section, word_at

SPELL_DELAY = 400  # ms after the last change, as in the notes (richtext.RichText.schedule_spell)


class DraftBuffer(Gtk.TextBuffer):
    """The answer to question `number` in this attempt. Each question has its own, so each
    keeps its own undo history."""

    def __init__(self, number, text):
        super().__init__(enable_undo=True)
        self.number = number
        self.tag_spell = add_spell_tag(self)
        self.set_text(text)  # (not undoable: it was there when the page opened)


def answer_words(texts, chapters, book_words):
    """(current, book) for Ctrl+Space in an answer, as the notes have them: the words of
    the page's own texts (its prompts and answers; never what Reveal or the review shows)
    and of its chapters, then those of the chapters' books (book_words:
    completion.BookWords). chapters: their files."""
    current = count_words(texts)
    for path in chapters:
        current.update(book_words.chapter(path))
    book = count_words(())
    for folder in {path.parent for path in chapters}:
        book.update(book_words.counts(folder))
    return current, book


class AnswerView(CursorMixin, Gtk.TextView):
    """The answer editor, showing one question's DraftBuffer at a time. Its words are
    checked with `spelling` (richtext.Spelling) as the notes' are, and a right-click on an
    underlined one (or the Menu key, Shift+F10 at the cursor) offers the same suggestions,
    Add to Dictionary and Ignore (richtext.spelling_section), as actions answer.*.
    Ctrl+Space completes the word at the cursor from words() (answer_words) and the
    dictionary, or lists its fixes. A replacement is one step Ctrl+Z undoes."""
    __gtype_name__ = "NtzAnswerView"

    def __init__(self, spelling, words, **props):
        super().__init__(**props)
        self.spelling = spelling
        self._words = weak_handler(words)  # (the page's method: held weakly, like a handler)
        self._assist_pop = None     # the open Ctrl+Space popup
        self._assist_counts = None  # its word counts
        self._spell_src = None
        self._watched = None  # (buffer, handler id): the buffer shown, checked again as it changes
        self._word = None     # (start, end): the misspelled word the menu was opened on
        group = Gio.SimpleActionGroup()
        for name, method in (("spell-replace", self._replace), ("spell-add", self._add),
                             ("spell-ignore", self._ignore)):
            action = Gio.SimpleAction.new(name, GLib.VariantType.new("s"))
            action.connect("activate", weak_handler(method))
            group.add_action(action)
        noop = Gio.SimpleAction.new("noop", None)
        noop.set_enabled(False)  # "No Suggestions"
        group.add_action(noop)
        self.insert_action_group("answer", group)
        # Before GTK's own handler shows the menu, as in the notes (rows.py)
        click = Gtk.GestureClick(button=Gdk.BUTTON_SECONDARY, propagation_phase=Gtk.PropagationPhase.CAPTURE)
        click.connect("pressed", weak_handler(self._pressed))
        self.add_controller(click)
        keys = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        keys.connect("key-pressed", weak_handler(self._key_pressed))
        self.add_controller(keys)
        self.connect("notify::buffer", weak_handler(self._buffer_set))
        spell.watch(self._words_changed)

    def _buffer_set(self, *_):
        self._close_assist()  # it was for the other question's word
        if self._watched is not None:
            buf, handler = self._watched
            buf.disconnect(handler)
        buf = self.get_buffer()
        self._watched = (buf, buf.connect("changed", weak_handler(self.schedule_spell)))
        self.recheck_spelling()  # a question comes with its underlines

    def schedule_spell(self, *_):
        if self._spell_src:
            GLib.source_remove(self._spell_src)
        self._spell_src = GLib.timeout_add(SPELL_DELAY, weak_handler(self._spell_now))

    def _spell_now(self):
        self._spell_src = None
        self.recheck_spelling()
        return GLib.SOURCE_REMOVE

    def recheck_spelling(self):
        buf = self.get_buffer()
        if isinstance(buf, DraftBuffer):
            mark_misspelled(buf, buf.tag_spell, self.spelling)

    def stop(self):
        """The page is going: no check is due after it."""
        self._close_assist()
        if self._spell_src:
            GLib.source_remove(self._spell_src)
            self._spell_src = None
        if self._watched is not None:
            buf, handler = self._watched
            buf.disconnect(handler)
            self._watched = None

    def _words_changed(self):
        """A word was added or ignored, here or in the notes (spell.watch)."""
        if self._watched is not None:
            self.recheck_spelling()

    # -- Ctrl+Space ---------------------------------------------------------------------

    def show_assist(self):
        """Popup at the cursor with spelling fixes and completions, the notes' own."""
        self._assist_counts = None  # counted afresh for this popup
        self._assist_pop = AssistPopover(self, self, self.get_root())
        self._assist_pop.open()

    def _close_assist(self):
        if self._assist_pop is not None:
            self._assist_pop.popdown()

    def _assist_sections(self, _view):
        it = self.cursor_iter()
        self._word = self.word_bounds(it)
        if self._word is None:
            return []
        start, end = self._word
        text = self.get_plain()
        word, prefix = text[start:end], text[start:it.get_offset()]
        if self._assist_counts is None and prefix:
            current, book = self._words()
            self._assist_counts = (without(current, word), book)
        return assist_sections(word, prefix, self._assist_counts, self.spelling,
                               self._replace_word, self._add_word, self._ignore_word)

    # -- the menu ---------------------------------------------------------------------

    def _pressed(self, _gesture, _n, x, y):
        bx, by = self.window_to_buffer_coords(Gtk.TextWindowType.WIDGET, int(x), int(y))
        ok, it = self.get_iter_at_location(bx, by)
        self.prepare_menu(it if ok else None)

    def _key_pressed(self, _ctl, keyval, _code, state):
        if keyval == Gdk.KEY_Menu or (keyval == Gdk.KEY_F10 and state & Gdk.ModifierType.SHIFT_MASK):
            buf = self.get_buffer()
            self.prepare_menu(buf.get_iter_at_mark(buf.get_insert()))
        elif keyval == Gdk.KEY_space and state & Gdk.ModifierType.CONTROL_MASK \
                and not state & (Gdk.ModifierType.SHIFT_MASK | Gdk.ModifierType.ALT_MASK):
            self.show_assist()
            return True
        return False

    def prepare_menu(self, it):
        """Fill the right-click menu (shown below GTK's cut, copy and paste) for the word at
        it: suggestions if it is underlined."""
        menu = Gio.Menu()
        self._word = None
        buf = self.get_buffer()
        if self.spelling.active and it is not None and isinstance(buf, DraftBuffer) and it.has_tag(buf.tag_spell):
            text = buf.get_text(*buf.get_bounds(), True)
            bounds = word_at(text, it.get_offset())
            if bounds is not None:
                self._word = bounds
                menu.append_section(None, spelling_section(self.spelling.speller, text[slice(*bounds)], "answer"))
        self.set_extra_menu(menu)

    def _replace(self, _action, param):
        self._replace_word(param.get_string())

    def _replace_word(self, word):
        if self._word is None:
            return
        (start, end), self._word = self._word, None
        buf = self.get_buffer()
        if end > buf.get_char_count():
            return
        buf.begin_user_action()
        buf.delete(buf.get_iter_at_offset(start), buf.get_iter_at_offset(end))
        it = buf.get_iter_at_offset(start)
        buf.insert(it, word)
        buf.place_cursor(it)  # after it, as in the notes
        buf.end_user_action()
        self.grab_focus()

    def _add(self, _action, param):
        self._add_word(param.get_string())

    def _add_word(self, word):
        if self.spelling.speller is not None:
            self.spelling.speller.add(word)  # (_words_changed)

    def _ignore(self, _action, param):
        self._ignore_word(param.get_string())

    def _ignore_word(self, word):
        if self.spelling.speller is not None:
            self.spelling.speller.ignore(word)  # (_words_changed)
