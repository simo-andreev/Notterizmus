"""The page model (R36): how the chapter would fall on printed A4 pages (no GTK).

What is paged is Copy for TopCoding's text as a browser prints TopCoding's note: Roboto at
`pages.font_pt` on A4 with `pages.margin_mm` margins, the rules' [pages] section. Nothing
is measured: a line's width is summed from Roboto's advance widths (WIDTHS) and wrapped
as a browser wraps white-space: pre-wrap text, so everything here is an estimate ("≈").

paginate() gives each layout line (an editor row) the number of its first printed line
and how many it takes, and says where each page begins:

- an item, spacer or blank line takes one printed line per wrapped line; a wrapped line
  continues at the left margin (the export is one <p> with <br> lines: no hanging indent);
- a table takes, per table row, its tallest cell's wrapped lines (each cell gets an equal
  share of the width) and CELL_PAD_MM; it may break between its rows, never inside one;
- a drawing takes its own size, scaled down to the text width, at most a page; one that
  doesn't fit the rest of a page moves to the next one whole;
- a block from a newer version, and an empty drawing, take nothing (neither is printed).

Pager keeps each line's wrapping between calls, keyed by its text, so that after a
keystroke only the line typed in is wrapped again (N3 in docs/requirements/R36-…).
"""
from __future__ import annotations

import bisect
import math
import re
import unicodedata
from dataclasses import dataclass, field

from . import drawing

MM_PER_PT = 25.4 / 72
MM_PER_PX = 25.4 / 96   # a drawing's unit is a CSS pixel
CELL_PAD_MM = 2.0       # a table row's padding and border, above and below its text
BOLD = 1.05             # bold text is this much wider

# Roboto Regular's advance widths, in 1/2048 em. Characters it doesn't have (box drawing,
# Roman numerals) come from the browser's fallback font: see char_em.
_UNITS = 2048
_GROUPS = (
    (507, "  "), (1150, "0123456789$"), (349, "'"), (402, ","), (434, ";"), (484, ":"),
    (498, "|"), (527, "!"), (539, "."), (544, "[]"), (553, "-"), (632, "`"), (640, '"“”'),
    (400, "‘’"), (692, "{}"), (700, "()"), (843, "/\\"), (855, "^"), (882, "*"), (924, "_"),
    (967, "?"), (1040, "<>"), (1124, "=+"), (1258, "#"), (1273, "&"), (1393, "~"), (1500, "%"),
    (1838, "@"), (740, "•"), (1100, "–"), (1600, "—…"), (1640, "→←"),
    # Latin
    (486, "il"), (477, "j"), (654, "t"), (677, "r"), (694, "f"), (945, "y"), (968, "v"),
    (991, "xz"), (1013, "k"), (1031, "s"), (1046, "c"), (1058, "e"), (1088, "a"),
    (1101, "hu"), (1104, "n"), (1122, "bgp"), (1126, "d"), (1129, "q"), (1141, "o"),
    (1502, "w"), (1754, "m"),
    (557, "I"), (1103, "L"), (1131, "J"), (1132, "F"), (1164, "E"), (1218, "S"), (1222, "T"),
    (1227, "Z"), (1229, "Y"), (1260, "R"), (1275, "B"), (1283, "K"), (1284, "X"), (1292, "P"),
    (1302, "V"), (1328, "U"), (1333, "C"), (1336, "A"), (1343, "D"), (1395, "G"), (1408, "OQ"),
    (1460, "HN"), (1787, "M"), (1817, "W"),
    # Cyrillic
    (763, "г"), (945, "у"), (991, "х"), (1030, "т"), (1040, "з"), (1046, "с"), (1058, "е"),
    (1065, "ч"), (1070, "ь"), (1072, "к"), (1080, "я"), (1088, "а"), (1092, "в"),
    (1122, "ийнпр"), (1130, "бл"), (1141, "о"), (1150, "дц"), (1260, "ъ"), (1450, "м"),
    (1460, "ф"), (1500, "ю"), (1540, "ш"), (1546, "ж"), (1600, "щ"),
    (1103, "Г"), (1164, "Е"), (1220, "З"), (1222, "Т"), (1250, "У"), (1270, "Ь"), (1275, "БВ"),
    (1284, "Х"), (1290, "КЯ"), (1292, "Р"), (1333, "С"), (1336, "А"), (1340, "Ч"), (1400, "Д"),
    (1408, "О"), (1440, "Л"), (1460, "ИЙНП"), (1500, "Ц"), (1560, "Ъ"), (1600, "Ф"),
    (1787, "М"), (1850, "Ж"), (1900, "Ю"), (1950, "Ш"), (2000, "Щ"),
)
WIDTHS = {ch: units / _UNITS for units, chars in _GROUPS for ch in chars}
BOX_EM = 0.602      # box drawing (the tree's connectors), from the fallback font
OTHER_EM = 0.56     # anything else Roboto may not have
WIDE_EM = 1.0       # CJK and other wide characters

_TOKENS = re.compile(r"[ \t]+|[^ \t]+")


def char_em(ch):
    """The width of one character, in em."""
    w = WIDTHS.get(ch)
    if w is not None:
        return w
    if "─" <= ch <= "╿":
        w = BOX_EM
    elif unicodedata.east_asian_width(ch) in "WF":
        w = WIDE_EM
    else:
        parts = unicodedata.normalize("NFKC", ch)  # Ⅲ → III, ﬁ → fi
        w = sum(WIDTHS.get(c, OTHER_EM) for c in parts) if parts != ch and parts.isascii() else OTHER_EM
    WIDTHS[ch] = w
    return w


def width_em(text, bold=False):
    return sum(char_em(c) for c in text) * (BOLD if bold else 1)


def wrap(segs, width):
    """Where each printed line starts, as offsets into the text of segs [(text, bold)], for
    lines at most `width` em wide. Breaks after a run of spaces (which hangs past the edge,
    as in pre-wrap); a word longer than a line breaks where it overflows."""
    text = "".join(t for t, _b in segs)
    widths = []
    for t, b in segs:
        try:
            w = [WIDTHS[c] for c in t]
        except KeyError:  # a character met for the first time
            w = [char_em(c) for c in t]
        widths += [x * BOLD for x in w] if b else w
    if sum(widths) <= width:  # most lines: no need to look for breaks
        return [0]
    starts, x = [0], 0.0
    for m in _TOKENS.finditer(text):
        a, b = m.span()
        w = sum(widths[a:b])
        if text[a] in " \t" or x + w <= width:
            x += w
        elif w <= width:
            starts.append(a)
            x = w
        else:  # longer than a line: on a line of its own, broken where it overflows
            if x > 0:
                starts.append(a)
                x = 0.0
            for i in range(a, b):
                if x > 0 and x + widths[i] > width:
                    starts.append(i)
                    x = 0.0
                x += widths[i]
    return starts


@dataclass(frozen=True)
class Geometry:
    """The page as the rules' [pages] section sets it, in mm and in lines."""
    text_w_mm: float
    text_h_mm: float
    line_mm: float
    em_mm: float

    def __init__(self, p):
        margin = p["margin_mm"]
        object.__setattr__(self, "text_w_mm", p["width_mm"] - 2 * margin)
        object.__setattr__(self, "text_h_mm", p["height_mm"] - 2 * margin)
        object.__setattr__(self, "em_mm", p["font_pt"] * MM_PER_PT)
        object.__setattr__(self, "line_mm", self.em_mm * p["line_height"])

    @property
    def text_w_em(self):
        return self.text_w_mm / self.em_mm

    @property
    def capacity(self):
        """How many lines a page holds (not a whole number: what is left over is a gap)."""
        return self.text_h_mm / self.line_mm


@dataclass(slots=True)
class Row:
    """One layout line's printed lines."""
    number: int | None = None  # the line number of its first printed line; None: none
    count: int = 0             # printed lines (line numbers) it takes
    starts: tuple = (0,)       # items: offsets in its text where each printed line starts
    pages: tuple = ()          # the page (from 1) of each part: an item's printed lines,
    #                            a table's rows, the drawing or the spacer line


@dataclass
class Pages:
    rows: list = field(default_factory=list)    # [Row], one per layout line
    count: float = 0.0                          # pages, to one decimal
    breaks: list = field(default_factory=list)  # [(row index, part)] where each page after the first begins
    lines: int = 0                              # printed lines in all

    def page_of(self, index, offset=0):
        """The page of row `index`, at text offset `offset` for an item."""
        if 0 <= index < len(self.rows) and self.rows[index].pages:
            row = self.rows[index]
            if len(row.starts) == len(row.pages) and len(row.pages) > 1:
                return row.pages[max(0, bisect.bisect_right(row.starts, offset) - 1)]
            return row.pages[0]
        for row in reversed(self.rows[:max(0, index)]):  # takes no space: where the line before it is
            if row.pages:
                return row.pages[-1]
        return 1

    def line_at(self, n):
        """(row index, offset in its text) of printed line n; the nearest line when n is
        outside 1…lines."""
        numbered = [(r.number, i) for i, r in enumerate(self.rows) if r.number is not None]
        if not numbered:
            return 0, 0
        n = max(1, min(n, self.lines))
        k = bisect.bisect_right(numbered, (n, len(self.rows))) - 1
        first, index = numbered[max(0, k)]
        row = self.rows[index]
        part = n - first
        if 0 < part < len(row.starts) and len(row.starts) == row.count:
            return index, row.starts[part]
        return index, 0


def format_count(count):
    return f"≈ {count:.1f} page" + ("" if f"{count:.1f}" == "1.0" else "s")


class Pager:
    """paginate() with each line's wrapping kept for the next call."""

    def __init__(self, rules):
        self.geometry = Geometry(rules["pages"])
        self._cache = {}

    def paginate(self, lines):
        cache, self._cache = self._cache, {}
        cap = self.geometry.capacity + 1e-9
        rows, breaks = [], []
        number, page, y = 1, 1, 0.0
        for i, ln in enumerate(lines):
            key = _key(ln)
            got = cache.get(key) if key is not None else None
            if got is None:
                got = self._measure(ln) + (ln.node.data if ln.kind == "drawing" else None,)
            if key is not None:
                self._cache[key] = got
            starts, count, heights, _keep = got  # (_keep: a drawing's data, so its id isn't reused)
            parts = []
            for part, h in enumerate(heights):
                if y > 0 and y + h > cap:
                    page, y = page + 1, 0.0
                    breaks.append((i, part))
                y += h
                parts.append(page)
            rows.append(Row(number if count else None, count, starts, tuple(parts)))
            number += count
        count = page - 1 + y / self.geometry.capacity if number > 1 or y else 0.0
        return Pages(rows, round(count, 1), breaks, number - 1)

    def _measure(self, ln):
        """(starts, line numbers, heights of its parts in lines) for one layout line."""
        g = self.geometry
        if ln.kind in ("item", "spacer", "blank"):
            segs = [(s.text, s.bold) for s in ln.segs()]
            if ln.kind == "spacer":
                segs = [(t.rstrip(), b) for t, b in segs]  # as Copy for TopCoding writes it
            starts = wrap(segs, g.text_w_em)
            skip = len(ln.prefix_text()) if ln.kind == "item" else 0
            text_starts = tuple(max(0, s - skip) for s in starts)
            return text_starts, len(starts), (1.0,) * len(starts)
        if ln.kind == "table":
            rows = ln.node.data.get("rows") or []
            ncol = max((len(r) for r in rows), default=1) or 1
            col = max(1.0, (g.text_w_mm / ncol - CELL_PAD_MM) / g.em_mm)
            counts = [max([len(wrap([(r.text, r.bold) for r in cell], col)) for cell in row] or [1])
                      for row in rows]
            heights = tuple((n * g.line_mm + CELL_PAD_MM) / g.line_mm for n in counts)
            return (0,), sum(counts), heights
        if ln.kind == "drawing":
            w, h = drawing.size(ln.node.data)
            if drawing.is_empty(ln.node.data) or h <= 0:
                return (0,), 0, ()
            scale = min(1.0, g.text_w_mm / (w * MM_PER_PX)) if w > 0 else 1.0
            lines = min(h * MM_PER_PX * scale, g.text_h_mm) / g.line_mm
            return (0,), math.ceil(lines - 1e-9), (lines,)
        return (0,), 0, ()  # a block from a newer version isn't printed


def _key(ln):
    """What a line's printed lines depend on, or None for a line not worth keeping."""
    kind = ln.kind
    if kind == "item":
        return kind, tuple([(s.text, s.bold) for s in ln.prefix]), tuple([(r.text, r.bold) for r in ln.node.runs])
    if kind in ("spacer", "blank"):
        return kind, tuple([(s.text, s.bold) for s in ln.prefix])
    if kind == "table":
        rows = ln.node.data.get("rows") or []
        return kind, tuple(tuple(tuple((r.text, r.bold) for r in cell) for cell in row) for row in rows)
    if kind == "drawing":
        return kind, id(ln.node.data)  # a drawing's data is never changed in place
    return None


def paginate(lines, rules):
    """The chapter's printed lines and pages, for its layout lines (layout.layout)."""
    return Pager(rules).paginate(lines)
