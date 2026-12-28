"""The outline editor: renders the document as rows and handles structure, history,
selection, clipboard, menus and multi-cursor editing.

This module keeps the widget itself: building and refreshing rows, focus and scrolling.
The rest lives in mixins next to it, one theme each: outline_undo, outline_keys,
outline_items, outline_selection, outline_clipboard, outline_menus, outline_assist,
outline_carets and outline_lines. They share this object's state, all of it set in __init__ (CR39 in
CODE_REVIEW.md). Read freely; change it only through the module named first:

- doc, rules: the chapter and the formatting rules (outline; the window sets them).
- rows: node id -> row widget; current, cur_view: the item and text view with the cursor
  (outline: refresh and focus; undo when it restores a snapshot).
- sel, sel_anchor, sel_head: the item selection (selection: set_selection; items, keys
  and menus clear it or set its ends).
- _wstack: the scopes Alt+W went through (selection; keys clears it).
- _menu_node: the item a menu acts on while it runs (menus; items reads it).
- _ctx: (view, start, end) of the word the spelling menu or Ctrl+Space replaces
  (assist and menus).
- _click_time: when the last click came (menus: on_click), so that scrolling to the
  cursor right after it keeps the text under the pointer (outline).
- mc_views: the views with extra carets (carets; undo clears it).
- _suspend: >0 inside an operation, so changes aren't committed one by one (undo).
- _focus_hint: the item and offset a refresh is about to focus (outline), which a
  snapshot taken before it lands records (undo).
- spelling: the views' spell checking (assist: set_spelling, which the window calls).
- lines, line_widgets, line_index: the layout's lines, the widget of each, and the line
  of each node id (outline: refresh); pages: their printed lines and pages (lines:
  update_pages); gutter, marks: the line numbers and page rules (gutter.py).
- spell_menu, on_escape: set by the window, read by menus and keys.
- Kept to one module: history (_undo, _redo, _cur, _last_group, _last_time, _tg, _tg_n)
  in undo; _assist_pop, _assist_counts and _book_words in assist;
  _ctrl_time and _ctrl_armed in keys; _drawing_win in items; _drag and _drag_tick in
  selection; _pager, _pager_rules, _pages_src and _cursor_src in lines.

Every change to the document goes through `with self._op():` (or editor.change() from
outside the editor, e.g. a table row), so it is one undo step and is saved."""
from __future__ import annotations

import time
import weakref

from gi.repository import Adw, Gio, GLib, GObject, Graphene, Gtk

from .. import spell
from ..completion import BookWords
from ..layout import layout
from ..model import Node, editable_order, is_text, set_kind
from .gutter import Gutter, Lines, PageMarks
from .helpers import set_class
from .richtext import Spelling
from .rows import PrefixLabel, TextRow, _prefix_markup, row_type
from .outline_undo import UndoMixin
from .outline_keys import KeysMixin
from .outline_items import ItemsMixin
from .outline_selection import SelectionMixin
from .outline_clipboard import ClipboardMixin
from .outline_menus import MenusMixin
from .outline_assist import AssistMixin
from .outline_carets import CaretsMixin
from .outline_lines import LinesMixin


class OutlineEditor(UndoMixin, KeysMixin, ItemsMixin, SelectionMixin, ClipboardMixin, MenusMixin,
                    AssistMixin, CaretsMixin, LinesMixin, Gtk.ScrolledWindow):
    __gtype_name__ = "NtzOutlineEditor"
    __gsignals__ = {
        "changed": (GObject.SignalFlags.RUN_FIRST, None, ()),
        "message": (GObject.SignalFlags.RUN_FIRST, None, (str,)),
        # the printed lines and pages were counted again, or the cursor moved (R36)
        "pages-changed": (GObject.SignalFlags.RUN_FIRST, None, ()),
        # message, button label, callback
        "toast": (GObject.SignalFlags.RUN_FIRST, None, (str, str, object)),
    }

    def __init__(self, rules):
        super().__init__(hscrollbar_policy=Gtk.PolicyType.NEVER, vexpand=True)
        self.rules = rules
        self.spelling = Spelling()  # set_spelling(); given to every text view the rows make
        self.box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        self.box.add_css_class("outline")
        # line numbers on its left, page rules over both (R36)
        self.gutter = Gutter(self)
        self.marks = PageMarks(self)
        lines = Gtk.Overlay(child=Lines(self.gutter, self.box, self.marks))
        lines.add_overlay(self.marks)
        self.set_child(Adw.Clamp(maximum_size=1200, tightening_threshold=900, child=lines))
        # GTK only scrolls to a newly focused widget as a whole (and not at all for rows
        # that have no position yet); ensure_visible() follows the cursor instead.
        self.get_child().set_scroll_to_focus(False)
        self._ensure_view = None
        self._ensure_tick = None
        self._focus_pending = None
        self._focus_wait = None
        self._ensure_tries = 0
        self._click_time = 0.0
        self.rows = {}
        self._labels = []  # reusable spacer/blank line labels
        self._line_h = 0   # height of one text line, once known
        self.on_escape = None  # set by the window: Escape the editor itself doesn't use
        self.doc = None
        self.current = None
        self.cur_view = None
        self._menu_node = None
        # item selection
        self.sel = []
        self.sel_anchor = self.sel_head = None
        self._drawing_win = None  # the drawing window it opened last (drawing_window())
        self._remeasure, self._remeasure_src = [], None  # rows to re-measure soon (refresh)
        self._wstack = []
        self._setup_drag_select()
        # history
        self._undo, self._redo = [], []
        self._cur = None
        self._last_group = None
        self._last_time = 0.0
        self._suspend = 0
        self._focus_hint = None
        self._tg = None   # current typing group (see _text_group)
        self._tg_n = 0
        # multi-cursor
        self._ctrl_time = 0.0
        self._ctrl_armed = False
        self.mc_views = []
        self._ctx = None
        self._assist_pop = None
        self.spell_menu = None  # set by the window (language list)
        self._book_words = BookWords()
        spell.watch(self._words_changed)
        self._assist_counts = None  # the open popup's word counts (outline_assist)
        # line numbers and pages (outline_lines)
        self.lines, self.line_widgets, self.line_index = [], [], {}
        self.pages = None
        self._pager = self._pager_rules = None
        self._pages_src = self._cursor_src = None
        self._setup_actions()
        self._setup_lines()

    # -- actions --------------------------------------------------------------------

    def _setup_actions(self):
        g = Gio.SimpleActionGroup()

        def add(name, cb, ptype=None, enabled=True):
            a = Gio.SimpleAction.new(name, GLib.VariantType.new(ptype) if ptype else None)
            a.connect("activate", lambda _a, p: cb(p.unpack() if p is not None else None))
            a.set_enabled(enabled)
            g.add_action(a)

        add("bold", lambda _: self._format_cmd("bold"))
        add("italic", lambda _: self._format_cmd("italic"))
        add("add", lambda w: self.add_component(self._menu_node or self.current, w), "s")
        add("delete-item", lambda _: self.delete_node(self._menu_node or self.current))
        add("select-scope", lambda _: self.expand_selection())
        add("select-all", lambda _: self.select_all())
        add("paste-plain", lambda _: self._paste_plain_cmd())
        add("undo", lambda _: self.undo())
        add("redo", lambda _: self.redo())
        add("copy-items", lambda _: self.copy_items())
        add("cut-items", lambda _: self.copy_items(cut=True))
        add("delete-items", lambda _: self.delete_items(self.sel))
        add("spell-replace", self._spell_replace, "s")
        add("spell-add", self._spell_add, "s")
        add("spell-ignore", self._spell_ignore, "s")
        add("edit-drawing", lambda _: self.edit_drawing(self._menu_node or self.current))
        add("copy-drawing", lambda _: self.copy_drawing(self._menu_node or self.current))
        add("noop", lambda _: None, enabled=False)
        kind = Gio.SimpleAction.new_stateful("set-kind", GLib.VariantType.new("s"), GLib.Variant.new_string(""))
        kind.connect("activate", lambda a, p: self._set_kind_cmd(p.unpack()))
        g.add_action(kind)
        self.actions = g
        self.insert_action_group("ed", g)

    # -- loading / rendering ----------------------------------------------------

    def load(self, doc):
        self._end_drag()
        self.rows = {}
        self._labels = []
        self.doc = doc
        self.current = self.cur_view = None
        self.sel, self.mc_views = [], []
        self.pages = None  # the last chapter's, until this one is counted
        self._ensure_nonempty()
        first = next((n for n in editable_order(doc.root) if is_text(n)), None)
        self.refresh(focus=first, offset=-1)
        self._undo, self._redo = [], []
        self._cur = self._snapshot()
        self._last_group = None

    def set_rules(self, rules):
        self.rules = rules
        if self.doc:
            self.refresh()

    def _ensure_nonempty(self):
        if not self.doc.root.children:
            self.doc.root.append(Node("heading"))

    def _row(self, node):
        cls = row_type(node.kind)
        row = self.rows.get(node.id)
        if row is None or type(row) is not cls:
            row = cls(self, node)
            self.rows[node.id] = row
            self.size_new_views(row.views())
            self._remeasure.append(row)
        return row

    def size_new_views(self, views):
        """A new text view first estimates its line height too small and corrects it a
        frame later, nudging everything below. Start it at one real line instead."""
        if not self._line_h:
            ref = next((v for v in self.all_views() if v.get_realized()), None)
            if ref is None:
                return
            h = ref.create_pango_layout("Ag").get_pixel_size()[1]
            self._line_h = h + ref.get_top_margin() + ref.get_bottom_margin()
        for v in views:
            v.set_size_request(v.get_size_request()[0], self._line_h)

    def all_views(self):
        for row in self.rows.values():
            yield from row.views()

    def text_size_changed(self):
        """After zooming: forget the one-line height measured for the old size, and drop it
        as the rows' minimum height (they're laid out already; rows added later measure
        it again). Not re-measured here: the new font only takes effect in the frame's
        layout phase, so measuring now would give the old size."""
        self._line_h = 0
        for v in self.all_views():
            v.set_size_request(v.get_size_request()[0], -1)
        self._requeue_views()
        self.gutter.font_changed()

    def refresh(self, focus=None, offset=None):
        if focus is None and self.current is not None and self.current.id in self.rows:
            row = self.rows[self.current.id]
            if isinstance(row, TextRow):
                focus, offset = self.current, row.cursor_offset()
        self.clear_carets()
        # Build the wanted widget order, reusing row widgets and spacer labels, then
        # reorder the box in place: rows never leave the window, so they keep their
        # measured heights and nothing on screen jumps.
        live = set()
        wanted = []
        nlabels = 0
        lines = layout(self.doc.root, self.rules)
        index = {}
        for ln in lines:
            if ln.kind in ("item", "table", "drawing", "unknown"):
                index[ln.node.id] = len(wanted)
                row = self._row(ln.node)
                if row.set_prefix(ln.prefix):
                    self._remeasure.append(row)
                for k in ("heading", "bullet"):
                    set_class(row, f"kind-{k}", ln.node.kind == k)
                live.add(ln.node.id)
                wanted.append(row)
            else:
                if nlabels < len(self._labels):
                    lbl = self._labels[nlabels]
                else:
                    lbl = PrefixLabel()
                    self._labels.append(lbl)
                nlabels += 1
                for k in ("spacer", "blank"):
                    set_class(lbl, k, ln.kind == k)
                markup = _prefix_markup(ln.prefix) or " "
                if lbl.shown != markup:
                    lbl.set_markup(markup)
                    lbl.shown = markup
                wanted.append(lbl)
        del self._labels[nlabels:]
        wanted_ids = {id(w) for w in wanted}
        c = self.box.get_first_child()
        while c is not None:
            nxt = c.get_next_sibling()
            if id(c) not in wanted_ids:
                self.box.remove(c)
            c = nxt
        prev = None
        for w in wanted:
            if w.get_parent() is self.box:
                if w.get_prev_sibling() is not prev:
                    self.box.reorder_child_after(w, prev)
            else:
                self.box.insert_child_after(w, prev)
            prev = w
        for k in [k for k in self.rows if k not in live]:
            del self.rows[k]
        self.lines, self.line_widgets, self.line_index = lines, wanted, index
        self._lines_changed()
        self.sel = [n for n in self.sel if n.id in live]
        self._apply_sel_css()
        # New text views measure their height before they know their width (so a long
        # line wraps as if very narrow) and GTK doesn't re-measure them by itself. Only
        # those, and rows whose prefix changed, and one pending timeout for any number of
        # refreshes: every view of the chapter, once per refresh, cost a 500-item chapter
        # 500 re-measures for each Enter or Tab, more with key repeat (CR33).
        if self._remeasure and self._remeasure_src is None:
            self._remeasure_src = GLib.timeout_add(20, self._remeasure_rows)
        if focus is not None:
            self.current = focus
            self._focus_hint = (focus.id, offset)
            GLib.idle_add(self._focus_node, focus, offset)

    def _remeasure_rows(self):
        self._remeasure_src = None
        rows, self._remeasure = self._remeasure, []
        for row in rows:
            if self.rows.get(row.node.id) is row:  # still shown
                for v in row.views():
                    v.queue_resize()
        return False

    def _requeue_views(self):
        """Re-measure every text view: after the text size changed."""
        for v in self.all_views():
            v.queue_resize()
        return False

    def _focus_node(self, node, offset):
        row = self.rows.get(node.id)
        if row:
            views = row.views()
            if views and views[0].get_width() <= 1 and self.get_root() is not None:
                # Not laid out yet. Placing the cursor now makes GTK lay the line out at
                # zero width (one letter per line); wait for the frame that sizes it.
                self._focus_pending = (node, offset)
                if self._focus_wait is None:
                    self._focus_wait = self.add_tick_callback(self._focus_when_sized)
                return False
            row.focus(0 if offset is None else offset)
            self.current = node
            # When the focus was in this row already (undo keeps the row and its focus),
            # no focus event follows to say which view has the cursor: say it here.
            focused = next((v for v in views if v.is_focus()), None)
            if focused is not None:
                self.cur_view = focused
        self._focus_hint = None
        return False

    def _focus_when_sized(self, _widget, _clock):
        node, offset = self._focus_pending
        row = self.rows.get(node.id)
        views = row.views() if row else []
        if views and views[0].get_width() <= 1:
            return True
        self._focus_wait = None
        self._focus_node(node, offset)
        return False

    # -- notifications from rows -------------------------------------------------

    def set_current(self, node, view=None):
        self.current = node
        self.cur_view = view
        self._cursor_moved()
        if view is not None:
            self.ensure_visible(view)

    # -- keep the cursor on screen -------------------------------------------------------

    def track_cursor(self, view):
        """Scroll to the cursor whenever it moves or the text changes in a focused view."""
        buf = view.get_buffer()
        ref = weakref.ref(view)  # the view owns the buffer: holding it would keep it forever (rows.row_of)

        def scroll(buf, mark=None):
            v = ref()
            if v is not None and v.has_focus() and (mark is None or mark == buf.get_insert()):
                self.ensure_visible(v)
                self._cursor_moved()

        buf.connect_after("mark-set", lambda b, _it, m: scroll(b, m))
        buf.connect_after("changed", lambda b: scroll(b))

    def ensure_visible(self, view):
        """Scroll so `view`'s cursor is on screen. Runs on the coming frames, once pending
        layout has given new rows their size and position."""
        self._ensure_view = view
        self._ensure_tries = 0
        if self._ensure_tick is None:
            self._ensure_tick = self.add_tick_callback(self._ensure_step)

    def _ensure_step(self, _widget, _clock):
        self._ensure_tries += 1
        v = self._ensure_view
        if v is None or self._scroll_to_cursor(v) or self._ensure_tries > 12:
            self._ensure_tick = None
            return False
        return True

    def _scroll_to_cursor(self, v):
        """True once the cursor is inside the visible area or can't be measured."""
        if v.get_root() is None or not v.get_mapped():
            return True
        if v.get_height() <= 0:
            return False  # not laid out yet
        content = self.get_child().get_child()
        loc = v.get_iter_location(v.cursor_iter())
        x, y = v.buffer_to_window_coords(Gtk.TextWindowType.WIDGET, loc.x, loc.y)
        ok, pt = v.compute_point(content, Graphene.Point().init(x, y))
        if not ok:
            return False
        # Keep some context around the cursor, except right after a mouse click, so
        # clicking near the window edge doesn't shift the text under the pointer.
        clicked = time.monotonic() - self._click_time < 0.4
        margin = 0 if clicked else max(self._line_h, 20) * 1.5
        top, bottom = pt.y - margin, pt.y + loc.height + margin
        adj = self.get_vadjustment()
        value, page, upper = adj.get_value(), adj.get_page_size(), adj.get_upper()
        if top < value:
            adj.set_value(max(0.0, top))
        elif bottom > value + page:
            want = bottom - page
            adj.set_value(min(want, upper - page))
            if want > upper - page + 0.5:
                return False  # the content hasn't grown to its new size yet
        return True

    def on_text_changed(self, row):
        if not self._suspend:
            text = row.view.get_plain()
            for trig, (kind, marker) in self.rules.triggers().items():
                if text.startswith(trig + " ") and row.view.cursor_offset() == len(trig) + 1:
                    GLib.idle_add(self._apply_trigger, row, len(trig) + 1, kind, marker)
                    break
        self._commit(self._text_group(row.node, row.view))

    def _apply_trigger(self, row, nchars, kind, marker):
        with self._op():
            err = set_kind(row.node, kind, marker)
            if err is None:  # a trigger that can't apply stays as it was typed (CR20)
                buf = row.view.get_buffer()
                buf.delete(buf.get_start_iter(), buf.get_iter_at_offset(nchars))
                self.refresh(focus=row.node, offset=0)
        if err:
            self.emit("message", err)
        return False
