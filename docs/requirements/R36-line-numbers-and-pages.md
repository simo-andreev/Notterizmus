# R36 — Line numbers and page indicators

Requirements, written 2026-12-07. Status: **agreed** 2026-12-07 (see
[Agreed answers](#agreed-answers)); **built** 2026-12-07, released in 1.12.0. N1's check
against a real print is still to do. Roadmap entry:
[ROADMAP.md → R36](../../ROADMAP.md#richer-notes--not-started).

## Summary

A gutter to the left of the outline numbers the chapter's lines as they would be
printed, and can be hidden. Alongside it, the editor estimates how the chapter falls on
A4 pages: it shows the approximate page count and marks where each page begins. Both are
shown by default.

```
  1 │ Ⅰ) Memory model
  2 │ │    • Every object lives on the heap.
  3 │ │
  4 │ ├ Ⅰ.1) Stack frames
  5 │ │      • Locals, the return address and the saved registers: an item long
    │ │        enough to wrap on paper takes two numbers, 5 and 6.
  7 │ │
  ┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄ page 2
  8 │ └ Ⅰ.2) Escape analysis
```

The window's subtitle reads `Book name · page 2 of ≈ 6.4`.

## Why

- Long chapters (192 items today, up to ~500 planned for) are hard to place yourself in;
  a line number gives a position to say and come back to ("around line 140"), and a size
  at a glance.
- The notes end up as one long text in TopCoding and may be printed or handed in with a
  page budget. Knowing roughly how many A4 pages a chapter fills, and where they break,
  shows when a section has grown too long, without leaving the app.

## Terms

- **Row**: one row of the editor, which is one line of the chapter's layout
  (`layout.Line`): an item, a spacer line (`│ │`), a blank line, a table, a drawing, or
  a block from a newer version. These are the lines Copy for TopCoding writes, one `<br>`
  each (tables and drawings excepted).
- **Printed line**: a line of the chapter as it would be printed (D3). A row takes one or
  more printed lines once its text wraps at the page's width; a table takes its rows'
  lines; a drawing takes its height in lines; a block from a newer version takes none.
- **Line number**: the number of a printed line, from 1. A row shows the number of its
  first printed line.
- **Gutter**: the column to the left of the outline that shows line numbers.
- **Page model**: the GTK-free estimate of how printed lines fill A4 pages (P1–P7).
- **Page break**: where each page after the first begins, by the page model.

## Decisions

| # | Decision | Why |
|---|---|---|
| D1 | **Numbers count printed lines** (answer 1): every line that would take space on a printed page gets a number. Spacer and blank lines have numbers; an item that wraps on paper has as many numbers as printed lines, the row showing the first (the next row's number skips the rest); a block from a newer version has none. How an item wraps on screen doesn't matter. | Line N is where a printed copy has it, and lines and pages tell the same story: about 44 numbers per page. The page's width is fixed, so numbers don't change with the window's width or the text size (R5); they change only when the text, the layout or the page rules do. |
| D2 | **Pages are estimated, never measured from a real print.** The app has no printing; the model is arithmetic on characters and lines, with its constants in `rules.toml`. Everything about pages says "≈", and line numbers past a wrapped line are as approximate as the wrapping. | A real measurement needs a print engine and TopCoding's font metrics. The estimate only has to be close enough to steer by (N1); R36b is the way to exact wrapping if it isn't. |
| D3 | **What is paged is the printed text** (answer 2): Copy for TopCoding's text in Roboto 11 pt on A4 with 2 cm margins, as a browser prints TopCoding's note. Lines wrap at the page's width, not the editor's. | That is where the notes end up. The editor's own wrapping depends on the window. |
| D4 | **Nothing is stored in the chapter.** Numbers and pages are computed from the layout every time; whether the gutter and the page marks are shown is a setting in `state.json`. | No file-format change; old versions read and write chapters unchanged. |
| D5 | **The gutter is drawn, not made of widgets in each row.** One widget beside the outline paints the numbers at the rows' positions. | Rows must never be removed and re-added (PROJECT_CONTEXT.md), and spacer and blank lines are bare labels. A drawn gutter leaves every row as it is and costs one paint per frame, not a widget per line. |
| D6 | **Both shown by default** (answer 4): the gutter and the page marks are on until turned off. | Asked for; the features are found by seeing them. |
| D7 | **Page counts have one decimal** (answer 5): `≈ 6.4 pages`. | Shows a page filling up between whole numbers. |

## Requirements

### Line numbers

- **G1** A gutter left of the outline shows each row's line number (D1), right-aligned,
  with its baseline on the baseline of the row's first screen line, in the theme's dimmed
  text colour and tabular digits.
- **G2** Every row that takes space on paper has a number: items, spacer and blank lines,
  tables (at their top) and drawings (at their top). A block from a newer version, left
  out of Copy for TopCoding, has no number and doesn't advance the count.
- **G3** The gutter is as wide as the largest number needs, plus padding, and never less
  than three digits wide, so it doesn't jump at 10 or 100. It grows at 1000.
- **G4** Numbers follow every change (P10): typing that makes an item wrap onto another
  printed line (every number below moves by one), Enter, deleting, Tab and Shift+Tab
  (spacer lines come and go), paste, undo and redo, and switching chapters.
- **G5** The number of the row with the cursor is drawn in the normal text colour, so it
  stands out from the others. With an item selection, the numbers of the selected rows do
  the same.
- **G6** A click on a number puts the cursor at the start of that row's text (the first
  cell of a table; on a drawing or a spacer or blank line, the nearest item after it).
  Shift+click extends the item selection to that row, as Shift+click on text does. A drag
  down the gutter selects the items it passes, as a drag over the text does.
- **G7** The gutter follows the text size (R5): the numbers use the outline's font size.
- **G8** The gutter is hidden from screen readers (as RV22 hides connectors); the line
  number is announced as part of the row's description instead ("line 42"), once RV21
  names rows.
- **G9 Go to Line**: **Ctrl+L** opens a small dialog with an entry (`Line, 1–312`),
  holding the cursor's line to start with; a number and Enter move the cursor to that printed line: in an item, to the character where that printed
  line starts by the page model's wrapping (P3); in a table, drawing, spacer or blank
  line, as G6 does. A number past the end goes to the last line. Works with the gutter
  hidden. Escape closes the entry and leaves the cursor where it was.

### Showing and hiding

- **G10** **Show Line Numbers** (Ctrl+Shift+L) shows or hides the gutter: a check item
  in the main menu, also in Search Commands. **On by default** (D6).
- **G11** **Show Page Breaks** shows or hides the page marks (P8): a check item in the
  main menu, also in Search Commands, with no key. **On by default**. It needs no gutter:
  with the gutter hidden, the marks are drawn across the text alone.
- **G12** Both choices are remembered in `state.json` (`line_numbers`, `page_breaks`;
  missing means on, and `state.py` reads a value of the wrong kind as missing) and apply
  to every chapter, the Getting Started chapter included (its text says how to turn them
  off and on).
- **G13** The page count (P9) is shown whether or not the marks and the gutter are.

### Page model

Lives in a new GTK-free module, `notterizmus/pages.py`.

- **P1 Page.** A4, 210 × 297 mm, 20 mm margins on each side: a text area of
  170 × 257 mm. Rules: `pages.width_mm`, `pages.height_mm`, `pages.margin_mm`.
- **P2 Text.** Roboto 11 pt (`pages.font_pt`) with a line height of 1.5
  (`pages.line_height`): 257 mm ÷ (11 pt × 1.5 = 5.82 mm) → **44 lines per page**.
- **P3 Wrapping.** A row's exported text (prefix and text, as Copy for TopCoding writes
  it) takes as many printed lines as it needs at the text width, the width summed per
  character from a small table of Roboto's advance widths at 1 em (digits, Latin and
  Cyrillic lower and upper case, space, the connector and marker glyphs, and an average
  for anything else). It breaks at the last space before the edge, as a browser does; a
  word longer than the line breaks where it overflows. A continuation starts at the left
  margin, as in TopCoding's paste (one `<p>` with `<br>` lines: no hanging indent). Bold
  widens by 5 %. The model keeps where each printed line starts in the item's text, for
  G9.
- **P4 Blank and spacer lines** take one printed line each (they're `<br>` lines in the
  export).
- **P5 Tables** take, per table row, the tallest cell's wrapped lines (P3, with the column
  width = text width ÷ columns minus 2 mm padding): those are its line numbers. On the
  page each table row also takes 2 mm for its padding and borders. A table may break
  between its rows, never inside a row; the page break then falls inside the table's row
  in the editor (P8).
- **P6 Drawings** take their height at their own size (a unit of the scene is a CSS
  pixel), scaled down to the text width when wider, from the scene's bounding box
  (`drawing.size`, no rendering), capped at one page; their line numbers are that height
  rounded up to whole lines. An empty drawing takes nothing. A drawing
  that doesn't fit the rest of a page moves to the next one whole, as a browser does for
  an image; the empty rest of the page has no numbers.
- **P7 Output.** `pages.paginate(lines, rules) -> Pages`: for each row, its first line
  number (None for a block from a newer version) and how many printed lines it takes, with
  the wrap offsets of items; the page breaks, each as the row it falls in and, for an
  item or table, the printed line inside it; and the page count, a float with one decimal
  (whole pages plus the used share of the last). Pure and deterministic: the same lines
  and rules give the same answer.

### Page marks and count

- **P8** With **Show Page Breaks** on, a dashed rule is drawn above each row that starts
  a page, across the gutter and the text column, with `page 2`, `page 3`… at its right end
  in the dimmed colour. A page that starts inside a row (a wrapped item, a table) is
  marked above that row, and its label says so: `page 3 · inside the item` (or
  `the table`). (A label rather than the tooltip first planned: the marks take no input,
  and a label is read without hovering.) The rule takes no space: rows don't move when marks are turned on or off (it
  is drawn over the row spacing).
- **P9 Page count.** The window's subtitle reads `Book · ≈ 6.4 pages` (`≈ 1.0 page` from
  0.95 to 1.04; `≈ 0.0 pages` for an empty chapter). While the page marks are shown, it
  reads `Book · page 3 of ≈ 6.4`, the page the cursor is on (by G9's wrap offsets, the
  page of the printed line the cursor is in).
- **P10 Updating.** Line numbers, marks and the count are one computation and update
  together, on the next frame after a change (several changes in one frame compute once),
  never inside the key handler; at once after switching chapters. Only rows whose text or
  prefix changed are wrapped again (N3).
- **P11** Copy for TopCoding, the file and the clipboard are unchanged: numbers and marks
  are only drawn (no numbers or page-break characters are exported).

### Discoverability

- **P12** Per the project rule for new controls: `commands.COMMANDS` (Show Line Numbers
  Ctrl+Shift+L, Show Page Breaks, Go to Line Ctrl+L), the Shortcuts dialog, README.md,
  FEATURES.md and the Getting Started chapter (a short section on what the numbers count,
  what "≈" means, Go to Line, and how to hide both).

## Non-functional

- **N1 Accuracy.** For the user's largest real chapter and the 500-item test chapter, the
  estimated count is within **±10 %** of a real print, taken once by the user: Copy for
  TopCoding pasted into TopCoding's **assignment 2522, chapter 999** (never chapters 11,
  12 or 15), printed from Chrome to PDF on A4 with default margins. The page breaks of
  that print are within ±3 printed lines of the marks. If not, the constants in P1–P3 are
  calibrated from that print before release.
- **N2 Code layout.** `pages.py` (GTK-free, unit-tested) with the advance-width table;
  the gutter is a new widget `ui/gutter.py` placed beside `OutlineEditor.box` inside the
  clamp, which reads the rows' allocations (`compute_bounds` against the box) in its
  snapshot; the page marks are drawn by the same widget and an overlay over the box that
  takes no input (`can_target=False`). The editor's part (counting, going to a line, the
  selection from the gutter) is the mixin `ui/outline_lines.py`. Settings and actions go
  in `ui/window_zoom.py` beside the text size (both are about how the chapter is shown);
  Go to Line's dialog in `ui/window_dialogs.py`.
- **N3 Performance**, with the 500-item chapter on the UI tests' display:
  - painting the gutter: ≤ 1 ms per frame, visible rows only;
  - a keystroke with both shown: ≤ 1 ms more than with both hidden. Wrap results are
    cached per row by its exported text and formatting, so a keystroke wraps one row and
    then makes one O(rows) pass for numbers and pages; no row is re-measured (CR33);
  - paginating a whole chapter (open, rules changed): ≤ 10 ms.
- **N4 Memory.** The gutter holds the editor, never rows or views (R29c); the
  `tests/ui/test_freeing.py` checks still pass with the gutter shown.
- **N5 Layout.** The gutter takes its width from the text column inside the clamp, and
  the window's minimum width (the sidebar breakpoint, `window_sizing`) accounts for it.

## Tests

- Unit (`tests/test_pages.py`): an empty chapter is 0.0 pages; 44 one-word items fill
  exactly one page and the 45th starts page 2 at line 45; an item that wraps into two
  printed lines makes the next row's number skip one; wrap offsets of a long English and
  a long Bulgarian line (Cyrillic widths); a word longer than the line; bold; continuation
  lines at full width; a table that breaks between rows; a drawing that moves whole to the
  next page and one taller than a page; spacer and blank lines numbered; a block from a
  newer version unnumbered; rules overriding every constant; the count's decimal;
  determinism.
- Unit (`tests/test_rules.py`): the `pages` section is checked like the others (numbers,
  positive; `rules._problem`).
- Unit (`tests/test_state.py`): missing or wrong-kind `line_numbers` and `page_breaks`
  read as on.
- UI (`tests/ui/test_gutter.py`): both shown on a fresh state; numbers match
  `pages.paginate` after Enter, Tab, Shift+Tab, delete, paste, undo, and after typing
  makes an item wrap on paper; the numbers don't change when the window is resized or
  zoomed; the gutter widens at line 1000; a click on a number places the cursor and
  Shift+click selects; Ctrl+L goes to a printed line inside a wrapped item; Ctrl+Shift+L
  hides and shows the gutter and the choice survives a restart (`state.json`); page marks
  appear and disappear without any row moving (`record_frames`); the subtitle shows the
  cursor's page and count after a change. `support.reset_window` restores both to on.
- Export: Copy for TopCoding is byte-for-byte the same with the gutter and the marks shown
  (P11).

## Out of scope

- Printing or exporting to PDF from the app.
- Page sizes other than A4 through the UI (the rules can change the constants).
- Numbering screen (wrapped-in-the-window) lines.
- Numbers stored in the file, or shown in Copy for TopCoding.
- Numbers or page marks in the Assessments window.

## Later (R36b–R36c)

| ID | Item | Size |
|---|---|---|
| R36b | **Measured wrapping**: lay the export out with Pango in Roboto at the page's width (off screen) instead of the width table, for exact printed lines; only if N1's calibration can't reach ±10 %. | M |
| R36c | **Per-section size**: in the item menu or a tooltip on a heading's label, how many lines and ≈ pages that section takes. | S |

## Agreed answers

The draft's open questions, answered by the user on 2026-12-07:

1. **What gets a number?** "Every line that would take space on a printed page" →
   D1, G2.
2. **What page is meant?** The text printed → D3.
3. **Keys.** Ctrl+Shift+L (Show Line Numbers) and Ctrl+L (Go to Line) are acceptable;
   neither is used in the app's code. Show Page Breaks has no key (G11).
4. **Defaults.** Both on by default → D6, G10–G12.
5. **Precision of the count.** One decimal → D7, P9.
