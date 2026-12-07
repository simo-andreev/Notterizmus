"""The page model (R36): printed line numbers and A4 pages, estimated (no GTK)."""
import copy
import unittest

from notterizmus import pages
from notterizmus.layout import Line, Seg, layout
from notterizmus.model import Node, Run
from notterizmus.rules import DEFAULTS, Rules


def H(text, *kids):
    return Node("heading", [Run(text)], children=list(kids))


def B(text, *kids, bold=False):
    return Node("bullet", [Run(text, bold=bold)], children=list(kids))


def rules(**over):
    data = copy.deepcopy(DEFAULTS)
    data["pages"].update(over)
    return Rules(data)


def item(text, prefix="", bold=False):
    return Line("item", [Seg(prefix, "connector")] if prefix else [], Node("bullet", [Run(text, bold=bold)]))


def paginate(lines, r=None):
    return pages.paginate(lines, r or Rules())


def drawing(width, height):
    rect = {"type": "rectangle", "x": 10, "y": 20, "width": width, "height": height}
    return Line("drawing", [], Node("drawing", data={"elements": [rect], "appState": {}, "files": {}}))


def table(rows, header=True):
    return Line("table", [], Node("table", data={"rows": [[[Run(c)] for c in r] for r in rows], "header": header}))


LONG_EN = ("Garbage collection pauses are short when most objects die young, because the "
           "collector only has to copy the survivors out of the nursery, and that is cheap. ")
LONG_BG = ("Събирането на боклука спира програмата за кратко, когато повечето обекти умират "
           "млади, защото колекторът копира само оцелелите извън детската градина. ")


class GeometryTest(unittest.TestCase):
    def test_a4_defaults(self):
        g = pages.Geometry(Rules()["pages"])
        self.assertAlmostEqual(g.text_w_mm, 170)
        self.assertAlmostEqual(g.text_h_mm, 257)
        self.assertAlmostEqual(g.line_mm, 11 * 25.4 / 72 * 1.5)
        self.assertEqual(int(g.capacity), 44, "44 lines per page (P2)")

    def test_rules_change_every_constant(self):
        g = pages.Geometry(rules(width_mm=148.0, height_mm=210.0, margin_mm=10.0, font_pt=10.0,
                                 line_height=1.2)["pages"])
        self.assertAlmostEqual(g.text_w_mm, 128)
        self.assertAlmostEqual(g.text_h_mm, 190)
        self.assertAlmostEqual(g.line_mm, 10 * 25.4 / 72 * 1.2)


class WrapTest(unittest.TestCase):
    def setUp(self):
        self.g = pages.Geometry(Rules()["pages"])

    def test_short_text_is_one_line(self):
        self.assertEqual(pages.wrap([("Short", False)], self.g.text_w_em), [0])

    def test_breaks_after_a_space_and_continues_at_the_margin(self):
        text = LONG_EN * 2
        starts = pages.wrap([(text, False)], self.g.text_w_em)
        self.assertGreater(len(starts), 2)
        for s in starts[1:]:
            self.assertEqual(text[s - 1], " ", "a wrapped line starts after a space")
            self.assertNotEqual(text[s], " ")
        widths = [pages.width_em(text[a:b].rstrip()) for a, b in zip(starts, starts[1:])]
        for w in widths:
            self.assertLessEqual(w, self.g.text_w_em)
            self.assertGreater(w, self.g.text_w_em * 0.8, "lines are filled before they wrap")

    def test_about_ninety_letters_of_english_per_line(self):
        starts = pages.wrap([(LONG_EN * 3, False)], self.g.text_w_em)
        per_line = starts[1] - starts[0]
        self.assertTrue(75 <= per_line <= 105, per_line)

    def test_cyrillic_has_widths_of_its_own(self):
        starts = pages.wrap([(LONG_BG * 3, False)], self.g.text_w_em)
        self.assertGreater(len(starts), 2)
        self.assertTrue(70 <= starts[1] <= 105, starts[1])
        self.assertNotEqual(pages.char_em("ж"), pages.char_em("?"), "not the fallback width")

    def test_a_word_longer_than_the_line_breaks_where_it_overflows(self):
        word = "x" * 400
        starts = pages.wrap([("see " + word, False)], self.g.text_w_em)
        self.assertGreaterEqual(len(starts), 4)
        self.assertEqual(starts[1], 4, "the long word starts a line of its own first")

    def test_bold_is_wider(self):
        plain = len(pages.wrap([(LONG_EN * 20, False)], self.g.text_w_em))
        bold = len(pages.wrap([(LONG_EN * 20, True)], self.g.text_w_em))
        self.assertGreater(bold, plain)

    def test_roman_numerals_are_as_wide_as_their_letters(self):
        self.assertAlmostEqual(pages.char_em("Ⅲ"), 3 * pages.char_em("I"))


class NumbersTest(unittest.TestCase):
    def test_empty_chapter(self):
        p = paginate([])
        self.assertEqual(p.count, 0.0)
        self.assertEqual(p.lines, 0)
        self.assertEqual(p.breaks, [])

    def test_every_line_has_the_next_number(self):
        lines = layout(Node("root", children=[H("One", H("Two", B("b")), B("a")), H("Three")]), Rules())
        p = paginate(lines)
        kinds = [ln.kind for ln in lines]
        self.assertIn("spacer", kinds)
        self.assertIn("blank", kinds)
        self.assertEqual([r.number for r in p.rows], list(range(1, len(lines) + 1)),
                         "spacer and blank lines are numbered too")

    def test_an_item_that_wraps_on_paper_takes_two_numbers(self):
        p = paginate([item("first"), item(LONG_EN), item("third")])
        self.assertEqual(p.rows[1].count, 2)
        self.assertEqual([r.number for r in p.rows], [1, 2, 4])
        self.assertEqual(p.lines, 4)

    def test_the_prefix_counts_toward_the_first_line(self):
        text = LONG_EN[:len(LONG_EN) - 3]
        alone = paginate([item(text)]).rows[0].count
        indented = paginate([item(text, " " * 40)]).rows[0].count
        self.assertGreaterEqual(indented, alone)
        self.assertEqual(paginate([item(LONG_EN[:60], " " * 80)]).rows[0].count, 2)

    def test_wrap_offsets_are_in_the_item_text(self):
        p = paginate([item(LONG_EN, "│    • ")])
        starts = p.rows[0].starts
        self.assertEqual(starts[0], 0)
        self.assertEqual(LONG_EN[starts[1] - 1], " ")

    def test_blocks_from_a_newer_version_take_no_space(self):
        unknown = Line("unknown", [], Node("mindmap"))
        p = paginate([item("a"), unknown, item("b")])
        self.assertEqual([r.number for r in p.rows], [1, None, 2])
        self.assertEqual(p.rows[1].count, 0)

    def test_an_empty_drawing_takes_no_space(self):
        empty = Line("drawing", [], Node("drawing", data={"elements": [], "appState": {}, "files": {}}))
        p = paginate([item("a"), empty, item("b")])
        self.assertEqual([r.number for r in p.rows], [1, None, 2])

    def test_a_drawing_takes_its_height_in_lines(self):
        g = pages.Geometry(Rules()["pages"])
        p = paginate([drawing(200, 100), item("after")])
        height_mm = 100 * 25.4 / 96
        self.assertEqual(p.rows[0].count, -(-height_mm // g.line_mm))
        self.assertEqual(p.rows[1].number, p.rows[0].count + 1)

    def test_a_wide_drawing_is_scaled_to_the_text_width(self):
        g = pages.Geometry(Rules()["pages"])
        p = paginate([drawing(2000, 1000)])
        height_mm = 1000 * (g.text_w_mm / 2000)
        self.assertEqual(p.rows[0].count, -(-height_mm // g.line_mm))

    def test_a_table_has_a_number_per_printed_line_of_its_rows(self):
        p = paginate([item("a"), table([["Name", "Value"], ["x", LONG_EN]]), item("b")])
        self.assertEqual(p.rows[1].number, 2)
        self.assertGreater(p.rows[1].count, 2, "the long cell wraps in its half of the width")
        self.assertEqual(p.rows[2].number, 2 + p.rows[1].count)

    def test_line_at(self):
        p = paginate([item("first"), item(LONG_EN), table([["a"], ["b"]]), item("last")])
        self.assertEqual(p.line_at(1), (0, 0))
        self.assertEqual(p.line_at(2), (1, 0))
        self.assertEqual(p.line_at(3), (1, p.rows[1].starts[1]))
        self.assertEqual(p.line_at(4), (2, 0))
        self.assertEqual(p.line_at(5), (2, 0), "inside a table: the table")
        self.assertEqual(p.line_at(6), (3, 0))
        self.assertEqual(p.line_at(99), (3, 0), "past the end: the last line")
        self.assertEqual(p.line_at(0), (0, 0))


class PagesTest(unittest.TestCase):
    def test_44_lines_fill_a_page_and_the_45th_starts_the_next(self):
        p = paginate([item("word")] * 44)
        self.assertEqual(p.count, 1.0)
        self.assertEqual(p.breaks, [])
        p = paginate([item("word")] * 45)
        self.assertEqual(p.breaks, [(44, 0)])
        self.assertEqual(p.rows[44].pages, (2,))
        self.assertEqual(p.rows[44].number, 45)
        self.assertEqual(p.count, 1.0, "one line of 44 on the second page")
        self.assertEqual(paginate([item("word")] * 66).count, 1.5)

    def test_one_decimal(self):
        self.assertEqual(paginate([item("word")] * 10).count, 0.2)

    def test_a_page_can_start_inside_a_wrapped_item(self):
        p = paginate([item("word")] * 43 + [item(LONG_EN)])
        self.assertEqual(p.breaks, [(43, 1)])
        self.assertEqual(p.rows[43].pages, (1, 2))
        self.assertEqual(p.page_of(43, 0), 1)
        self.assertEqual(p.page_of(43, p.rows[43].starts[1]), 2)
        self.assertEqual(p.page_of(43, len(LONG_EN)), 2)

    def test_a_table_breaks_between_its_rows(self):
        p = paginate([item("word")] * 42 + [table([["a"], ["b"], ["c"], ["d"]])])
        self.assertEqual(len(p.breaks), 1)
        index, part = p.breaks[0]
        self.assertEqual(index, 42)
        self.assertGreater(part, 0, "inside the table, between two of its rows")
        self.assertEqual(p.rows[42].pages[0], 1)
        self.assertEqual(p.rows[42].pages[-1], 2)

    def test_a_drawing_that_doesnt_fit_moves_whole_to_the_next_page(self):
        p = paginate([item("word")] * 40 + [drawing(400, 300), item("after")])
        self.assertEqual(p.breaks, [(40, 0)])
        self.assertEqual(p.rows[40].pages, (2,))
        self.assertEqual(p.rows[41].pages, (2,))
        self.assertEqual(p.rows[40].number, 41, "the empty rest of the page has no numbers")

    def test_a_drawing_taller_than_a_page_takes_one_page(self):
        p = paginate([drawing(300, 5000), item("after")])
        self.assertEqual(p.rows[0].pages, (1,))
        self.assertEqual(p.rows[1].pages, (2,))
        self.assertEqual(p.breaks, [(1, 0)])

    def test_page_of_rows_that_take_no_space(self):
        unknown = Line("unknown", [], Node("mindmap"))
        p = paginate([item("word")] * 45 + [unknown])
        self.assertEqual(p.page_of(45), 2, "the page of the line before it")
        self.assertEqual(paginate([unknown]).page_of(0), 1)

    def test_smaller_pages_hold_fewer_lines(self):
        p = paginate([item("word")] * 45, rules(height_mm=148.0))
        self.assertGreater(len(p.breaks), 1)

    def test_deterministic_and_cached(self):
        lines = layout(Node("root", children=[H("Title", B(LONG_EN), B(LONG_BG, bold=True)) for _ in range(3)]),
                       Rules())
        pager = pages.Pager(Rules())
        first = pager.paginate(lines)
        again = pager.paginate(lines)
        self.assertEqual(first, again)
        self.assertEqual(first, pages.paginate(lines, Rules()))
        lines[1].node.runs = [Run("changed")]
        self.assertEqual(pager.paginate(lines).rows[1].count, 1, "a changed text is wrapped again")

    def test_format_count(self):
        self.assertEqual(pages.format_count(0.0), "≈ 0.0 pages")
        self.assertEqual(pages.format_count(1.0), "≈ 1.0 page")
        self.assertEqual(pages.format_count(6.4), "≈ 6.4 pages")
        self.assertEqual(pages.format_count(12.0), "≈ 12.0 pages")


if __name__ == "__main__":
    unittest.main()
