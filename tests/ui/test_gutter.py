"""Line numbers and page indicators (R36): the gutter, the page marks, the page count in
the subtitle, Go to Line (Ctrl+L), and the two choices remembered."""
import json

from notterizmus import pages
from notterizmus.guide import b, h, table
from notterizmus.layout import layout
from notterizmus.state import path as state_path

from . import support as ui

LONG = ("Garbage collection pauses are short when most objects die young, because the "
        "collector only has to copy the survivors out of the nursery, and that is cheap. ")


class GutterTest(ui.UITestCase):
    def counted(self):
        """The numbers the editor shows, and what the page model says they should be."""
        ui.settle()
        want = pages.paginate(layout(self.win.doc.root, self.win.rules), self.win.rules)
        return [r.number for r in self.ed.pages.rows], [r.number for r in want.rows]

    def assertCounted(self):
        shown, want = self.counted()
        self.assertEqual(shown, want)
        self.assertEqual(len(self.ed.line_widgets), len(shown), "one number per row")

    def number_point(self, node_or_widget):
        """A point on the number of a row, in the gutter."""
        w = ui.row(node_or_widget) if not isinstance(node_or_widget, ui.Gtk.Widget) else node_or_widget
        p = ui.point_in(w, self.ed.gutter)
        return self.ed.gutter.get_width() / 2, p[1] + 6

    def saved(self, key):
        return json.loads(state_path().read_text()).get(key)

    # -- numbers -----------------------------------------------------------------------------

    def test_shown_by_default_with_a_number_for_every_printed_line(self):
        doc = ui.open_chapter([h("One", h("Two", b("first")), b("second")), h("Three", b(LONG))])
        self.assertTrue(self.ed.gutter.get_visible())
        self.assertTrue(self.ed.marks.get_visible())
        self.assertGreater(self.ed.gutter.get_width(), 0)
        shown, want = self.counted()
        self.assertEqual(shown, want)
        kinds = [ln.kind for ln in self.ed.lines]
        self.assertIn("spacer", kinds)
        self.assertIn("blank", kinds)
        self.assertNotIn(None, shown, "spacer and blank lines have numbers too")
        long_row = self.ed.line_index[doc.root.children[1].children[0].id]
        self.assertEqual(self.ed.pages.rows[long_row].count, 2, "the long item takes two lines on paper")
        self.assertEqual(shown[-1], shown[-2] + 1)
        ui.frames(2)  # drawn without an error

    def test_numbers_follow_edits_and_undo(self):
        doc = ui.open_chapter([h("Top", b("one"), b("two")), h("Next", b("three"))])
        one = doc.root.children[0].children[0]
        ui.focus(one)
        ui.press(ui.row(one).view, "Return")
        self.assertCounted()
        self.assertEqual(len(self.ed.lines), 7)
        ui.press(self.ed.cur_view, "Tab")
        self.assertCounted()
        ui.type_text(self.ed.cur_view, LONG)
        before = self.ed.pages.lines
        self.assertCounted()
        self.assertEqual(self.ed.pages.lines, 8, "typing that wraps on paper adds a line")
        self.ed.undo()
        self.assertCounted()
        self.assertLess(self.ed.pages.lines, before)
        ui.press(self.ed.cur_view, "Return", ctrl=True)
        self.assertCounted()

    def test_numbers_dont_change_with_the_window_or_the_text_size(self):
        ui.open_chapter([h("Size", b(LONG * 2), b("short"), table([["a", "b"], ["c", LONG]]))])
        shown, _ = self.counted()
        self.win.set_zoom(180, save=False, announce=False)
        ui.settle()
        self.assertEqual(self.counted()[0], shown)
        self.win.set_zoom(100, save=False, announce=False)
        ui.settle()

    def test_the_numbers_move_with_their_rows_when_the_text_size_changes(self):
        """A chapter shorter than the window keeps the outline's height when the text grows
        a step, so only the rows are laid out again: the numbers must still follow them."""
        ui.open_chapter([h("Size " + LONG[:60], b("first " + LONG[:90]), b("second")), h("Two", b("third"))])
        gutter = self.ed.gutter
        try:
            for pct in (110, 120, 100):
                self.win.set_zoom(pct, save=False, announce=False)
                ui.settle()
                ui.frames(2)
                drawn = dict(gutter._drawn)
                self.assertEqual(len(drawn), len(self.ed.line_widgets), "every row drawn")
                for i, w in enumerate(self.ed.line_widgets):
                    self.assertEqual(drawn[i], gutter._baseline(w), f"row {i} at {pct}%")
        finally:
            self.win.set_zoom(100, save=False, announce=False)
            ui.settle()

    def test_the_gutter_follows_the_text_size(self):
        ui.open_chapter([h("Size", b("short"))])
        normal = self.ed.gutter.get_width()
        self.win.set_zoom(200, save=False, announce=False)
        ui.settle()
        self.assertGreater(self.ed.gutter.get_width(), normal * 1.5)
        self.win.set_zoom(100, save=False, announce=False)
        ui.settle()
        self.assertEqual(self.ed.gutter.get_width(), normal)

    def test_the_gutter_widens_at_line_1000(self):
        ui.open_chapter([h("Lines", b("one"))])
        three = self.ed.gutter.get_width()
        self.ed.gutter.pages_changed(self.ed.pages, pages.Pages(lines=999))
        ui.frames(2)
        self.assertEqual(self.ed.gutter.get_width(), three, "three digits up to 999")
        self.ed.gutter.pages_changed(self.ed.pages, pages.Pages(lines=1000))
        ui.frames(2)
        self.assertGreater(self.ed.gutter.get_width(), three)
        self.ed.update_pages()
        ui.frames(2)
        self.assertEqual(self.ed.gutter.get_width(), three)

    def test_the_numbers_sit_on_their_rows(self):
        doc = ui.open_chapter([h("One", b("first"), b(LONG * 2)), h("Two")])
        gutter = self.ed.gutter
        for node in (doc.root.children[0], doc.root.children[0].children[1], doc.root.children[1]):
            row = ui.row(node)
            top = ui.point_in(row, gutter)[1]
            base = gutter._baseline(row)
            self.assertTrue(top < base < top + row.prefix.get_height(), "on the row's first line")

    # -- clicks and selection ------------------------------------------------------------------

    def test_a_click_on_a_number_puts_the_cursor_there(self):
        doc = ui.open_chapter([h("One", h("Sub", b("second")), b("first")), h("Two", b("third"))])
        ui.pointer_to(self.win)
        second = doc.root.children[0].children[0].children[0]
        ui.real_click(self.ed.gutter, *self.number_point(second))
        ui.wait_for(lambda: self.ed.current is second, "the cursor in the clicked row")
        self.assertEqual(ui.row(second).view.cursor_offset(), 0)
        spacer = next(i for i, ln in enumerate(self.ed.lines) if ln.kind == "spacer")
        ui.past_double_click()
        ui.real_click(self.ed.gutter, *self.number_point(self.ed.line_widgets[spacer]))
        after = self.ed.lines[spacer + 1].node
        ui.wait_for(lambda: self.ed.current is after, "the item after a spacer line")

    def test_a_drag_down_the_gutter_selects_the_items_it_passes(self):
        doc = ui.open_chapter([h("One", b("a"), b("b"), b("c")), h("Two")])
        ui.pointer_to(self.win)
        a, _b, c = doc.root.children[0].children
        x, y1 = self.number_point(a)
        _x, y2 = self.number_point(c)
        ui.past_double_click()
        ui.real_drag((self.ed.gutter, x, y1), (self.ed.gutter, x, y2))
        ui.wait_for(lambda: self.ed.sel == doc.root.children[0].children, "a, b and c selected")
        self.assertEqual(self.ed.strong_lines(), {self.ed.line_index[n.id] for n in self.ed.sel})

    def test_shift_click_extends_the_selection_to_that_line(self):
        doc = ui.open_chapter([h("One", b("a"), b("b"), b("c")), h("Two")])
        a, bb, c = doc.root.children[0].children
        ui.focus(a)
        self.ed.extend_to_line(self.ed.line_index[c.id])
        self.assertEqual(self.ed.sel, [a, bb, c])
        self.ed.extend_to_line(self.ed.line_index[doc.root.children[0].id])
        self.assertEqual(self.ed.sel, [doc.root.children[0], a], "from where it began")

    # -- Go to Line ------------------------------------------------------------------------------

    def open_go_to_line(self):
        """Ctrl+L, for real; the dialog's entry once it has the focus."""
        ui.real_key("l", ctrl=True)
        ui.wait_for(lambda: self.win.get_visible_dialog() is not None, "Go to Line")
        dlg = self.win.get_visible_dialog()
        entry = next(w for w in ui.walk(dlg) if isinstance(w, ui.Adw.EntryRow))
        ui.wait_for(lambda: self.win.get_focus() in list(ui.walk(entry)), "the entry to take the focus")
        return entry

    def go_to_line(self, text):
        entry = self.open_go_to_line()
        entry.set_text("")
        ui.real_type(text)
        ui.real_key("Return")
        ui.wait_for(lambda: self.win.get_visible_dialog() is None, "the dialog to close")
        ui.wait_editor()

    def test_go_to_line(self):
        doc = ui.open_chapter([h("One", b("first"), b(LONG)), h("Two", b("last"))])
        long = doc.root.children[0].children[1]
        number = self.ed.pages.rows[self.ed.line_index[long.id]].number
        self.go_to_line(str(number + 1))
        self.assertIs(self.ed.current, long)
        self.assertEqual(ui.row(long).view.cursor_offset(),
                         self.ed.pages.rows[self.ed.line_index[long.id]].starts[1],
                         "where its second printed line starts")
        self.assertEqual(self.ed.cursor_line(), number + 1)
        self.go_to_line("9999")
        self.assertIs(self.ed.current, doc.root.children[1].children[0], "past the end: the last line")
        self.go_to_line("1")
        self.assertIs(self.ed.current, doc.root.children[0])

    def test_escape_leaves_the_cursor_where_it_was(self):
        doc = ui.open_chapter([h("One", b("first"), b("second"))])
        second = doc.root.children[0].children[1]
        ui.focus(second, 3)
        entry = self.open_go_to_line()
        self.assertEqual(entry.get_text(), str(self.ed.cursor_line()), "it starts at the cursor's line")
        ui.real_key("Escape")
        ui.wait_for(lambda: self.win.get_visible_dialog() is None, "the dialog to close")
        ui.wait_editor()
        self.assertIs(self.ed.current, second)
        self.assertEqual(ui.row(second).view.cursor_offset(), 3)

    # -- pages -------------------------------------------------------------------------------------

    def test_page_marks_and_the_count_in_the_subtitle(self):
        doc = ui.open_chapter([h("Many", *[b(f"item {i}") for i in range(60)])], book="Pages")
        ui.settle()
        self.assertEqual(len(self.ed.pages.breaks), 1)
        self.assertEqual([lbl.get_label() for lbl in self.ed.marks._labels], ["page 2"])
        count = f"{self.ed.pages.count:.1f}"
        self.assertEqual(self.win.wtitle.get_subtitle(), f"Pages · page 1 of ≈ {count}")
        ui.focus(doc.root.children[0].children[-1])
        ui.wait_for(lambda: self.win.wtitle.get_subtitle() == f"Pages · page 2 of ≈ {count}",
                    "the cursor's page in the subtitle")
        self.win.lookup_action("page-breaks").activate(None)
        self.assertFalse(self.ed.marks.get_visible())
        self.assertEqual(self.win.wtitle.get_subtitle(), f"Pages · ≈ {count} pages")

    def test_page_marks_move_no_row(self):
        ui.open_chapter([h("Many", *[b(f"item {i}") for i in range(60)])])
        before = {id(w): y for w, y in ui.row_positions().items()}
        self.win.lookup_action("page-breaks").activate(None)
        ui.frames(3)
        self.assertEqual({id(w): y for w, y in ui.row_positions().items()}, before)
        self.win.lookup_action("page-breaks").activate(None)
        ui.frames(3)
        self.assertEqual({id(w): y for w, y in ui.row_positions().items()}, before)

    def test_a_page_that_begins_inside_an_item_says_so(self):
        ui.open_chapter([h("Many", *[b(f"item {i}") for i in range(42)], b(LONG))])
        self.assertEqual(self.ed.pages.breaks[0][1], 1)
        self.assertEqual(self.ed.marks._labels[0].get_label(), "page 2 · inside the item")

    # -- showing and hiding -----------------------------------------------------------------------

    def test_keys(self):
        parse = ui.Gtk.accelerator_parse
        self.assertEqual([parse(a) for a in self.app.get_accels_for_action("win.line-numbers")],
                         [parse("<Control><Shift>l")])
        self.assertEqual([parse(a) for a in self.app.get_accels_for_action("win.go-to-line")],
                         [parse("<Control>l")])
        self.assertEqual(self.app.get_accels_for_action("win.page-breaks"), [])

    def test_both_choices_are_remembered(self):
        ui.open_chapter([h("Show", b("one"))])
        self.win.lookup_action("line-numbers").activate(None)
        self.assertFalse(self.ed.gutter.get_visible())
        self.assertIs(self.saved("line_numbers"), False)
        self.win.lookup_action("page-breaks").activate(None)
        self.assertFalse(self.ed.marks.get_visible())
        self.assertIs(self.saved("page_breaks"), False)
        self.win.lookup_action("line-numbers").activate(None)
        self.win.lookup_action("page-breaks").activate(None)
        self.assertTrue(self.ed.gutter.get_visible() and self.ed.marks.get_visible())
        self.assertIs(self.saved("line_numbers"), True)
        self.assertIs(self.saved("page_breaks"), True)

    def test_ctrl_shift_l_hides_the_numbers_from_the_text(self):
        doc = ui.open_chapter([h("Show", b("one"))])
        ui.focus(doc.root.children[0].children[0])
        ui.real_key("l", ctrl=True, shift=True)
        ui.wait_for(lambda: not self.ed.gutter.get_visible(), "the gutter hidden")
        self.assertEqual(self.ed.cur_view.get_plain(), "one", "the key typed nothing")
        ui.real_key("l", ctrl=True, shift=True)
        ui.wait_for(lambda: self.ed.gutter.get_visible(), "the gutter shown again")
