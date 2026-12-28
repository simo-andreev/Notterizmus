"""Ctrl+Space: the spelling fixes and completions for a word, and the popup that lists
them. The notes (outline_assist.py) and the answers (answer_view.py) share it, so both
offer the same; each brings the words to complete from and how to replace a word."""
from __future__ import annotations

from gi.repository import Gdk, GLib, Graphene, Gtk

from ..completion import complete, dictionary_words
from ..spell import should_check
from .helpers import run_once, weak_handler
from .outline_menus import MenuRow, _digit, _number_rows
from .rows import _mods


def without(counts, word):
    """The counts with one `word` fewer: the one being typed doesn't count as a source."""
    counts[word] -= 1
    return +counts


def assist_sections(word, prefix, counts, spelling, replace, add, ignore):
    """[(title, [(label, callback|None)])] for the word at the cursor, of which prefix is
    before it. counts: (words nearest first: this text's Counter, the book's or None), only
    used with a prefix; spelling: the editor's richtext.Spelling; replace, add and ignore
    are called with the word picked."""
    sp = spelling.speller
    comps = []
    if prefix:
        words = dictionary_words(sp.tag_for(prefix)) if sp is not None else []
        comps = complete(prefix, *counts, words)
    sections = []
    if comps:
        sections.append(("Complete", [(c, lambda c=c: replace(c)) for c in comps]))
    # While a word is being completed it is "misspelled" only because it's unfinished,
    # so spelling fixes show when nothing completes it or the cursor is inside it.
    mid_word = len(prefix) < len(word)
    if (mid_word or not comps) and spelling.enabled and sp is not None \
            and should_check(word) and not sp.check(word):
        sugg = sp.suggest(word)
        rows = [(w, lambda w=w: replace(w)) for w in sugg]
        if not sugg:
            rows.append(("No spelling suggestions", None))
        rows.append((f"Add “{word}” to Dictionary", lambda: add(word)))
        rows.append(("Ignore", lambda: ignore(word)))
        sections.insert(0, ("Spelling", rows))
    return sections


class AssistPopover(Gtk.Popover):
    """Ctrl+Space at the cursor of view: spelling fixes and completions for the word there,
    from the editor's _assist_sections (CR49 in CODE_REVIEW.md); the editor's _assist_pop
    is this popup while it is open. Typing keeps going into the text and refills it; a
    number, Enter or Tab picks, Esc closes. area: the widget the view is seen in, in whose
    lower part the popup goes above the cursor."""

    def __init__(self, editor, view, area):
        super().__init__(has_arrow=False)
        self.add_css_class("menu")
        self.add_css_class("ntz-menu")
        self.editor, self.view, self.area = editor, view, area
        self.list = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, activate_on_single_click=True)
        self.numbered = {}
        self.set_child(self.list)
        self.set_parent(view)
        # Handlers hold it weakly: it's freed once closed (R29c, CR49's note).
        self.list.connect("row-activated", weak_handler(self._activated))
        keys = Gtk.EventControllerKey()
        keys.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
        keys.connect("key-pressed", weak_handler(self._on_key))
        self.add_controller(keys)
        self.connect("closed", weak_handler(self._on_closed))

    def open(self):
        first, _ = self.fill()
        self.popup()
        if first is not None:
            GLib.idle_add(run_once, first.grab_focus)

    def place(self):
        """Point at the cursor: above it in the lower part of the area, else below."""
        rect = self.view.cursor_rect()
        self.set_pointing_to(rect)
        ok, pt = self.view.compute_point(self.area, Graphene.Point().init(rect.x, rect.y))
        self.set_position(Gtk.PositionType.TOP if ok and pt.y > self.area.get_height() * 0.6
                          else Gtk.PositionType.BOTTOM)

    def _add_row(self, child, cb=None, kind=None):
        row = MenuRow(choice=kind == "choice", cb=cb, activatable=cb is not None, selectable=False,
                      can_focus=cb is not None)
        row.set_child(child)
        if kind:
            row.add_css_class(kind)
        self.list.append(row)
        return row

    def fill(self):
        """List what the word at the cursor gets now; returns (the first row that can be
        picked or None, whether there was anything)."""
        lb = self.list
        while (c := lb.get_first_child()) is not None:
            lb.remove(c)
        sections = self.editor._assist_sections(self.view)
        first = None
        for title, rows in sections:
            if lb.get_first_child() is not None:
                self._add_row(Gtk.Separator(), kind="sep")
            head = Gtk.Label(label=title, xalign=0, css_classes=["heading", "dim-label"])
            self._add_row(head, kind="head")
            for label, cb in rows:
                r = self._add_row(Gtk.Label(label=label, xalign=0), cb, kind="choice")
                r.set_sensitive(cb is not None)
                first = first or (r if cb else None)
        if not sections:
            self._add_row(Gtk.Label(label="No suggestions", xalign=0, css_classes=["dim-label"]))
        self.numbered = _number_rows(lb)
        self.place()
        return first, bool(sections)

    def _activated(self, _lb, row):
        self.pick(row)

    def pick(self, row):
        if row is None or row.cb is None:
            return
        self.popdown()
        cb, view = row.cb, self.view

        def run():
            cb()
            view.grab_focus()
        GLib.idle_add(run_once, run)

    def _on_key(self, _c, keyval, _kc, state):
        name = Gdk.keyval_name(keyval)
        ctrl, shift, alt = _mods(state)
        n = None if ctrl or alt else _digit(keyval)
        if n in self.numbered:
            self.pick(self.numbered[n])
            return True
        if name in ("Up", "Down", "Page_Up", "Page_Down", "Return", "KP_Enter", "space") and not ctrl:
            if name != "space":
                return False
            # a space ends the word: type it and close the popup
            self.view.get_buffer().insert_interactive_at_cursor(" ", -1, True)
            self.popdown()
            return True
        if name == "Tab":
            self.pick(self.list.get_focus_child())
            return True
        if name == "Escape":
            self.popdown()
            return True
        view = self.view
        buf = view.get_buffer()
        if name == "BackSpace":
            it = view.cursor_iter()
            if it.get_offset() > 0:
                start = it.copy()
                start.backward_char()
                buf.delete(start, it)
        else:
            uni = Gdk.keyval_to_unicode(keyval)
            if ctrl or alt or not uni or not chr(uni).isprintable():
                return False
            buf.insert_interactive_at_cursor(chr(uni), -1, True)
        first, any_ = self.fill()
        if not any_:
            self.popdown()
        elif first is not None:
            first.grab_focus()
        return True

    def _on_closed(self, _pop):
        self.editor._assist_pop = None
        self.view.grab_focus()
        GLib.idle_add(run_once, self.unparent)
