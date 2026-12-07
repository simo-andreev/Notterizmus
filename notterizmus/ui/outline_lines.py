"""OutlineEditor, part: line numbers and pages (R36): counting the chapter's printed lines
and pages (pages.py), the gutter and page marks that show them (gutter.py), and going to
a line (Ctrl+L, a click on a number).

refresh() hands over the layout's lines and the widget of each (lines, line_widgets,
line_index); after a refresh or any change, update_pages() counts again on the next
frame, never in the key handler, and emits "pages-changed" (the window's subtitle)."""
from __future__ import annotations

import bisect

from gi.repository import GLib

from ..pages import Pager
from .rows import TableRow, TextRow


class LinesMixin:
    """Mixed into OutlineEditor (outline.py); uses its state."""

    def _setup_lines(self):
        self.connect("changed", lambda *_: self._lines_changed())
        self.get_vadjustment().connect("value-changed", lambda *_: self.gutter.queue_draw())

    # -- counting ------------------------------------------------------------------------

    def _lines_changed(self):
        """Count again on the next frame (once for any number of changes in it)."""
        if self._pages_src is not None:
            return
        if self.get_mapped():
            self._pages_src = ("tick", self.add_tick_callback(self._pages_tick))
        else:
            self._pages_src = ("idle", GLib.idle_add(self._pages_tick))

    def _pages_tick(self, *_):
        self._pages_src = None
        self.update_pages()
        return False

    def update_pages(self):
        """Count the printed lines and pages of the chapter as it is now."""
        if self._pages_src is not None:  # counted now: the pending count isn't needed
            kind, src = self._pages_src
            if kind == "tick":
                self.remove_tick_callback(src)
            else:
                GLib.source_remove(src)
            self._pages_src = None
        if self.doc is None:
            return
        if self._pager is None or self._pager_rules is not self.rules:
            self._pager, self._pager_rules = Pager(self.rules), self.rules
        old, self.pages = self.pages, self._pager.paginate(self.lines)
        self.gutter.pages_changed(old, self.pages)
        self.marks.pages_changed(old, self.pages)
        self.emit("pages-changed")

    def cursor_page(self):
        """The page the cursor is on (by the page model's wrapping)."""
        if self.pages is None or self.current is None:
            return 1
        i = self.line_index.get(self.current.id)
        if i is None:
            return 1
        row = self.rows.get(self.current.id)
        offset = row.view.cursor_offset() if isinstance(row, TextRow) else 0
        return self.pages.page_of(i, offset)

    def cursor_line(self):
        """The number of the printed line the cursor is on, or None."""
        if self.pages is None or self.current is None or self.current.id not in self.line_index:
            return None
        r = self.pages.rows[self.line_index[self.current.id]]
        if r.number is None:
            return None
        row = self.rows.get(self.current.id)
        if isinstance(row, TextRow) and len(r.starts) == r.count:
            return r.number + bisect.bisect_right(r.starts, row.view.cursor_offset()) - 1
        return r.number

    def _cursor_moved(self):
        """The cursor moved: the page it is on may have changed (the window's subtitle) and
        so has the row whose number stands out."""
        if self._cursor_src is None:
            self._cursor_src = GLib.idle_add(self._cursor_moved_now)

    def _cursor_moved_now(self):
        self._cursor_src = None
        self.gutter.queue_draw()
        if self.pages is not None:
            self.emit("pages-changed")
        return False

    def strong_lines(self):
        """Indexes of the rows whose numbers stand out: the cursor's, or the selected ones."""
        ids = [n.id for n in self.sel] if self.sel else [self.current.id] if self.current is not None else []
        return {self.line_index[i] for i in ids if i in self.line_index}

    # -- showing -------------------------------------------------------------------------

    def set_line_numbers(self, on):
        self.gutter.set_visible(on)

    def set_page_breaks(self, on):
        self.marks.set_visible(on)
        if self.pages is not None:
            self.emit("pages-changed")

    def page_breaks_shown(self):
        return self.marks.get_visible()

    # -- going to a line (G6, G9) ------------------------------------------------------------

    def _item_near(self, index):
        """The row index of the item at or after line `index` that the cursor can go to, else
        the nearest before it (spacer and blank lines, drawings, blocks from a newer version
        have no text)."""
        kinds = ("item", "table")
        after = (j for j in range(index, len(self.lines)) if self.lines[j].kind in kinds)
        before = (j for j in range(index - 1, -1, -1) if self.lines[j].kind in kinds)
        return next(after, next(before, None))

    def focus_line(self, index, offset=0):
        """Put the cursor in row `index`: at `offset` in an item's text, in a table's first
        cell, or in the nearest item for a line without text."""
        if not 0 <= index < len(self.lines):
            return
        j = self._item_near(index)
        if j is None:
            return
        if j != index:
            offset = 0
        self.clear_carets()
        self.clear_selection()
        node = self.lines[j].node
        row = self.rows.get(node.id)
        if isinstance(row, TableRow):
            row.focus_cell(0, 0, 0)
        elif row is not None:
            self._focus_node(node, offset)

    def go_to_line(self, number):
        """Ctrl+L: the cursor to printed line `number` (the last line when past the end)."""
        if self.doc is None:
            return
        if self.pages is None or self._pages_src is not None:
            self.update_pages()
        index, offset = self.pages.line_at(number)
        self.focus_line(index, offset)

    def _line_nodes(self, a, b):
        order = {id(n) for n in self._order()}
        lo, hi = sorted((a, b))
        return [ln.node for ln in self.lines[lo:hi + 1] if ln.node is not None and id(ln.node) in order]

    def select_lines(self, a, b):
        """A drag down the gutter from row a to row b selects the items between."""
        nodes = self._line_nodes(a, b)
        if not nodes:
            return
        first, last = (nodes[0], nodes[-1]) if a <= b else (nodes[-1], nodes[0])
        self.sel_anchor, self.sel_head = first, last
        self.set_selection(nodes)
        self.gutter.queue_draw()

    def extend_to_line(self, index):
        """Shift+click on a number: the item selection from where it began (or the cursor's
        item) to that row, as Shift+click on text does."""
        anchor = self.sel_anchor if self.sel else self.current
        a = self.line_index.get(anchor.id) if anchor is not None else None
        if a is None:
            self.focus_line(index)
            return
        nodes = self._line_nodes(a, index)
        if not nodes:
            return
        target = nodes[-1] if index >= a else nodes[0]
        self.sel_anchor, self.sel_head = anchor, target
        self.set_selection(nodes)
        self.gutter.queue_draw()
