"""Line numbers beside the outline and page marks over it (R36).

Both are drawn, not made of widgets in each row: rows are never taken out and put back
(PROJECT_CONTEXT.md), and spacer and blank lines are bare labels. Each frame they read
the rows' positions (the editor's `line_widgets`, one widget per layout line) and the
editor's `pages` (pages.Pages, one Row per layout line).

- Gutter: the column of numbers left of the outline. It draws only the rows in view, so
  it is drawn again when the outline scrolls, and when `Lines` (the box that holds it
  and the outline) is laid out again, since rows may have moved.
- Rows can also move without `Lines` being laid out again: after a change of text size
  the rows re-wrap in a later layout, and when the chapter is shorter than the window
  the outline keeps its height, so GTK re-allocates only the rows. Both widgets
  therefore check, after each frame's layout, whether the rows they drew are still
  where they drew them (FollowsRows).
- PageMarks: over the gutter and the outline (an overlay that takes no input), a dashed
  rule above each row where a page begins, with a "page N" label at its right end. The
  labels are Gtk.Labels (styled by CSS, `.page-mark`) that it draws where the rules are.

Both hold the editor, never a row (R29c in PROJECT_CONTEXT.md).
"""
from __future__ import annotations

from gi.repository import Gdk, Graphene, Gtk, Pango

MIN_DIGITS = 3        # the gutter doesn't widen at line 10 or 100 (G3)
PAD_START, PAD_END = 8, 12  # px around the numbers; the outline's own padding follows
DIM = 0.45            # alpha of numbers other than the cursor's row and the selected ones
DASH, GAP = 4, 4      # px of the page rule's dashes
RULE_END = 20         # px the rule stops short of the outline's right edge (in its padding)
DRAG_START = 3        # px a press moves before it selects lines rather than clicks one


def _point(widget, target, x=0.0, y=0.0):
    ok, p = widget.compute_point(target, Graphene.Point().init(x, y))
    return p if ok else None


def _tnum(layout):
    attrs = Pango.AttrList()
    attrs.insert(Pango.attr_font_features_new("tnum=1"))
    layout.set_attributes(attrs)
    return layout


class FollowsRows:
    """For a widget drawn at the rows' positions: after each frame's layout, draw again if
    a row it drew has moved since. `_drawn` holds (row index, y) for what the last
    snapshot used, indexes rather than rows so that no row is held (R29c);
    `_row_y(widget)` gives that y now."""

    def _follow_rows(self):
        self._drawn = []
        self._clock = self._clock_id = None
        self.connect("map", lambda *_: self._watch_layout())
        self.connect("unmap", lambda *_: self._unwatch_layout())

    def _watch_layout(self):
        self._unwatch_layout()
        clock = self.get_frame_clock()
        if clock is not None:
            # after the root's own handler, which lays the widgets out
            self._clock, self._clock_id = clock, clock.connect_after("layout", self._after_layout)

    def _unwatch_layout(self):
        if self._clock_id is not None:
            self._clock.disconnect(self._clock_id)
        self._clock = self._clock_id = None
        self._drawn = []

    def _after_layout(self, _clock):
        widgets = self.editor.line_widgets
        for i, y in self._drawn:
            if i >= len(widgets) or self._row_y(widgets[i]) != y:
                self._drawn = []
                self.queue_draw()
                return


class Lines(Gtk.Box):
    """The gutter and the outline side by side. When the rows are laid out again, the
    numbers and page rules move with them."""
    __gtype_name__ = "NtzLines"

    def __init__(self, gutter, outline, marks):
        super().__init__(orientation=Gtk.Orientation.HORIZONTAL)
        self.gutter, self.marks = gutter, marks
        outline.set_hexpand(True)
        self.append(gutter)
        self.append(outline)

    def do_size_allocate(self, width, height, baseline):
        Gtk.Box.do_size_allocate(self, width, height, baseline)
        self.gutter.queue_draw()
        self.marks.queue_draw()


class Gutter(FollowsRows, Gtk.Widget):
    __gtype_name__ = "NtzGutter"

    def __init__(self, editor):
        # hidden from screen readers, as the connectors are (G8)
        super().__init__(css_classes=["outline-gutter"], accessible_role=Gtk.AccessibleRole.PRESENTATION)
        self.editor = editor
        self._font = None
        self._layouts = {}   # number text -> (layout, width, baseline in px), for this font
        self._digits = MIN_DIGITS
        self._digit_w = 0
        self._drag = None    # (row index pressed, shift held, selecting)
        drag = Gtk.GestureDrag()
        drag.connect("drag-begin", self._drag_begin)
        drag.connect("drag-update", self._drag_update)
        drag.connect("drag-end", self._drag_end)
        self.add_controller(drag)
        self.set_cursor_from_name("default")
        self._follow_rows()

    # -- size ------------------------------------------------------------------------------

    def _check_font(self):
        font = self.get_pango_context().get_font_description().to_string()
        if font != self._font:
            self._font = font
            self._layouts = {}
            self._digit_w = _tnum(self.create_pango_layout("0")).get_pixel_size()[0]

    def font_changed(self):
        """After zooming: measure again with the new size (it takes effect in the layout)."""
        self._font = None
        self.queue_resize()

    def pages_changed(self, old, new):
        digits = max(MIN_DIGITS, len(str(new.lines if new else 0)))
        if digits != self._digits:
            self._digits = digits
            self.queue_resize()
        if old is None or new is None or [r.number for r in old.rows] != [r.number for r in new.rows]:
            self.queue_draw()

    def do_measure(self, orientation, _for_size):
        if orientation == Gtk.Orientation.VERTICAL:
            return 0, 0, -1, -1
        self._check_font()
        w = PAD_START + self._digit_w * self._digits + PAD_END
        return w, w, -1, -1

    # -- drawing ---------------------------------------------------------------------------

    def _layout(self, text):
        got = self._layouts.get(text)
        if got is None:
            layout = _tnum(self.create_pango_layout(text))
            got = (layout, layout.get_pixel_size()[0], layout.get_baseline() / Pango.SCALE)
            self._layouts[text] = got
        return got

    def _visible(self):
        """(top, bottom) of what the outline shows, in the gutter's coordinates."""
        ed = self.editor
        content = ed.get_child().get_child() if ed.get_child() is not None else None
        p = _point(self, content) if content is not None else None
        adj = ed.get_vadjustment()
        if p is None:
            return 0, self.get_height()
        return adj.get_value() - p.y, adj.get_value() + adj.get_page_size() - p.y

    def _first_visible(self, widgets, top):
        """Index of the first row whose bottom is at or below `top` (rows are in order)."""
        lo, hi = 0, len(widgets)
        while lo < hi:
            mid = (lo + hi) // 2
            p = _point(widgets[mid], self)
            if p is not None and p.y + widgets[mid].get_height() < top:
                lo = mid + 1
            else:
                hi = mid
        return lo

    def _baseline(self, widget):
        """Where the first line of a row's prefix sits, in the gutter's coordinates."""
        label = widget if isinstance(widget, Gtk.Label) else getattr(widget, "prefix", None)
        if label is not None:
            p = _point(label, self)
            if p is not None:
                _x, oy = label.get_layout_offsets()
                return p.y + oy + label.get_layout().get_baseline() / Pango.SCALE
        p = _point(widget, self)
        return None if p is None else p.y + self._layout("0")[2]

    _row_y = _baseline

    def do_snapshot(self, snapshot):
        ed = self.editor
        pages, widgets = ed.pages, ed.line_widgets
        self._drawn = []
        if pages is None or len(pages.rows) != len(widgets):
            return  # not counted yet: the next frame has them
        self._check_font()
        top, bottom = self._visible()
        color = self.get_color()
        dim = color.copy()
        dim.alpha *= DIM
        strong = ed.strong_lines()
        right = self.get_width() - PAD_END
        for i in range(self._first_visible(widgets, top), len(widgets)):
            w = widgets[i]
            p = _point(w, self)
            if p is None or not w.get_visible():
                continue
            if p.y > bottom:
                break
            number = pages.rows[i].number
            if number is None:
                continue
            base = self._baseline(w)
            if base is None:
                continue
            self._drawn.append((i, base))
            layout, width, ascent = self._layout(str(number))
            snapshot.save()
            snapshot.translate(Graphene.Point().init(right - width, base - ascent))
            snapshot.append_layout(layout, color if i in strong else dim)
            snapshot.restore()

    # -- clicks and drags (G6) ---------------------------------------------------------------

    def _row_at(self, y):
        widgets = self.editor.line_widgets
        if not widgets:
            return None
        i = self._first_visible(widgets, y)
        return min(i, len(widgets) - 1)

    def _drag_begin(self, gesture, _x, y):
        i = self._row_at(y)
        if i is None:
            gesture.set_state(Gtk.EventSequenceState.DENIED)
            return
        shift = bool(gesture.get_current_event_state() & Gdk.ModifierType.SHIFT_MASK)
        self._drag = [i, shift, False]
        gesture.set_state(Gtk.EventSequenceState.CLAIMED)

    def _drag_update(self, gesture, dx, dy):
        if self._drag is None:
            return
        _ok, _x, y = gesture.get_start_point()
        if not self._drag[2] and abs(dy) < DRAG_START and abs(dx) < DRAG_START:
            return
        self._drag[2] = True
        j = self._row_at(y + dy)
        if j is not None:
            self.editor.select_lines(self._drag[0], j)

    def _drag_end(self, gesture, _dx, _dy):
        d, self._drag = self._drag, None
        if d is None or d[2]:
            return
        i, shift, _selecting = d
        if shift:
            self.editor.extend_to_line(i)
        else:
            self.editor.focus_line(i)


class PageMarks(FollowsRows, Gtk.Widget):
    """The page rules, over the gutter and the outline (an overlay that takes no input)."""
    __gtype_name__ = "NtzPageMarks"

    def __init__(self, editor):
        super().__init__(can_target=False, can_focus=False, accessible_role=Gtk.AccessibleRole.PRESENTATION)
        self.editor = editor
        self._labels = []
        self._follow_rows()

    def _row_y(self, widget):
        p = _point(widget, self)
        return None if p is None else p.y

    def pages_changed(self, _old, new):
        """One label per page that begins somewhere: "page 2", or "page 2 · inside" when it
        begins inside a row (a wrapped item, a table)."""
        lines = self.editor.lines
        texts = []
        for n, (i, part) in enumerate(new.breaks if new else [], start=2):
            inside = ""
            if part:
                inside = " · inside the table" if lines[i].kind == "table" else " · inside the item"
            texts.append(f"page {n}{inside}")
        while len(self._labels) > len(texts):
            self._labels.pop().unparent()
        while len(self._labels) < len(texts):
            label = Gtk.Label(css_classes=["page-mark"])
            label.set_parent(self)
            self._labels.append(label)
        for label, text in zip(self._labels, texts):
            if label.get_label() != text:
                label.set_label(text)
        self.queue_draw()

    def do_dispose(self):
        while self._labels:
            self._labels.pop().unparent()
        Gtk.Widget.do_dispose(self)

    def do_measure(self, _orientation, _for_size):
        return 0, 0, -1, -1

    def do_size_allocate(self, _width, _height, _baseline):
        for label in self._labels:  # drawn where its rule is (do_snapshot)
            w = label.measure(Gtk.Orientation.HORIZONTAL, -1)[1]
            h = label.measure(Gtk.Orientation.VERTICAL, w)[1]
            label.allocate(w, h, -1, None)

    def do_snapshot(self, snapshot):
        ed = self.editor
        pages, widgets = ed.pages, ed.line_widgets
        self._drawn = []
        if pages is None or len(pages.rows) != len(widgets):
            return
        outline = _point(ed.box, self)
        if outline is None:
            return
        right = outline.x + ed.box.get_width() - RULE_END
        color = self.get_color()
        color.alpha *= 0.5
        for label, (i, _part) in zip(self._labels, pages.breaks):
            p = _point(widgets[i], self)
            if p is None:
                continue
            self._drawn.append((i, p.y))
            y = round(p.y - 1.5)  # in the 2 px between rows
            x = 4.0
            while x < right:
                snapshot.append_color(color, Graphene.Rect().init(x, y, min(DASH, right - x), 1))
                x += DASH + GAP
            lw, lh = label.get_width(), label.get_height()
            snapshot.save()
            snapshot.translate(Graphene.Point().init(right - lw, y - lh / 2))
            self.snapshot_child(label, snapshot)
            snapshot.restore()
