"""OutlineEditor, part: spelling fixes and word completion (Ctrl+Space)."""
from __future__ import annotations

import weakref

from ..completion import count_words, node_texts
from ..model import Run
from .assist import AssistPopover, assist_sections, without


class AssistMixin:
    """Mixed into OutlineEditor (outline.py); uses its state."""

    # -- spelling ------------------------------------------------------------------------

    def set_spelling(self, speller, enabled):
        self.spelling.speller = speller
        self.spelling.enabled = enabled
        for v in self.all_views():
            v.recheck_spelling()

    def _spell_replace(self, word):
        self._replace_word(word)

    def _replace_word(self, word):
        """Replace the word recorded in self._ctx, keeping its bold/italic."""
        ref, s, e = self._ctx or (lambda: None, 0, 0)
        view = ref()
        if view is None:
            return
        buf = view.get_buffer()
        it = buf.get_iter_at_offset(s)
        fmt = (it.has_tag(view.tag_bold), it.has_tag(view.tag_italic))
        view.grab_focus()
        view.select_range(s, e)
        with self._op():
            view.insert_runs([Run(word, *fmt)])

    def _spell_add(self, word):
        if self.spelling.speller:
            self.spelling.speller.add(word)  # (_words_changed)

    def _spell_ignore(self, word):
        if self.spelling.speller:
            self.spelling.speller.ignore(word)  # (_words_changed)

    def _words_changed(self):
        """A word was added or ignored, here or in an answer (spell.watch)."""
        for v in self.all_views():
            v.recheck_spelling()

    # -- Ctrl+Space: spelling fixes and word completion ------------------------------------

    def _assist_sections(self, view):
        """[(title, [(label, callback|None)])] for the word at the cursor."""
        self._ctx = None
        it = view.cursor_iter()
        wb = view.word_bounds(it)
        if wb is None:
            return []
        s, e = wb
        text = view.get_plain()
        word, prefix = text[s:e], text[s:it.get_offset()]
        self._ctx = (weakref.ref(view), s, e)  # not kept for a closed chapter's view
        if self._assist_counts is None and prefix:
            # Once per popup: while it is open only the word being typed changes, and that
            # word isn't counted. Every key used to count the chapter's words again and look
            # at every other chapter of the book (CR34 in CODE_REVIEW.md).
            current = count_words(node_texts(self.doc.root))
            path = self.doc.path
            book = self._book_words.counts(path.parent, exclude=path) if path else None
            self._assist_counts = (without(current, word), book)
        return assist_sections(word, prefix, self._assist_counts, self.spelling,
                               self._replace_word, self._spell_add, self._spell_ignore)

    def show_assist(self, view):
        """Popup at the cursor with spelling fixes and completions (AssistPopover)."""
        self.clear_carets()
        pop = AssistPopover(self, view, self)
        self._assist_pop = pop
        self._assist_counts = None  # counted afresh for this popup
        pop.open()
        return pop
