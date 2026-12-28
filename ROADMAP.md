# Notterizmus roadmap

Written 2026-11-06 after 1.1.0; brought up to date on 2026-11-19, for 1.6.0.
Items have IDs so we can refer to them.

Sizes: **S** one focused change · **M** several changes across modules ·
**L** needs a research spike before it can be sized.

## Decisions so far

- **Audience**: mainly you, and maybe other students on the TopCoding course
  later. Distribution (R17–R22) comes after the daily-use items, but before the
  app is shared with the course.
- **Order**: daily-use items come before drawings.
- **What slows you down now**: learning the controls. R23 and R24 were added to
  the daily-use items for that.
- **Source code**: public, on GitHub and Launchpad (R22).
- **Stores**: both the Snap Store and Flathub (R17, R21).
- **App ID**: `dev.simo_andreev.notterizmus`, all lowercase, from your domain
  `simo-andreev.dev` (R25). Flathub allows a dash only in the last part of an
  ID, so the domain's dash becomes an underscore, and Flathub turns it back into
  a dash when it verifies the domain. The ID passes the AppStream, desktop-file
  and GLib checks without warnings; the current ID gets a pedantic AppStream
  hint for its capital letter.
- **Sidebar follow-ups** (after R1): resizing the sidebar (R27), renaming a book
  (R28), and renaming and reordering chapters (added to R2).
- **Ubuntu releases**: 20.04 onwards, using options A + D from
  [Ubuntu support](#ubuntu-support). The PPA covers 26.04 and newer, and the
  snap covers 20.04–24.04.
- **Platforms**: Linux only for now. A Windows or macOS port would add a lot of
  complexity to a tool that may end up used only by you.

## Where things stand

As of 2026-12-28:

- 1.15.1 is ready to upload: Try Again and Open Terminal when a rating fails, a Rate
  button on attempts not rated, and a larger Practice Scores that expands.
- 1.15.0 was uploaded to the PPA on 2026-12-28, its build still waiting: Ctrl+Space in the answers to assessments and tests, as in
  the notes, and words added or ignored passing in both; and all of 1.14, with the test
  fixed that failed 1.14.1's build. 1.14.2, with only that fix, was never uploaded.
- 1.14.1 was uploaded to the PPA on 2026-12-21, but its build failed there (a test
  expected Bulgarian local time), so the PPA kept 1.13.0: practice scores (R38), with Rate with
  Claude…, which has Claude Code rate practice attempts and tests' attempts; the rater
  skill recalibrated to TopCoding's December grading (plugin 0.3.0); and line numbers
  kept on their rows after a text-size change. 1.14.0 was never uploaded.
- 1.13.0 was uploaded to the PPA on 2026-12-09: practice tests (R37), written by the
  `notterizmus-tests` plugin for Claude, taken against the clock, exported for the
  rater skill and its results imported back; a chapter's tests from the chapter list.
  1.9.0 to 1.12.0 are in CHANGELOG.md.
- 1.8.2 was uploaded to the PPA on 2026-11-27, for Ubuntu 26.04 only: data safety
  (phase 1 of PLAN.md): a banner and retries when a save fails, a question before
  closing with changes not saved, saving at logout and on signals, conflict copies,
  and failures written to the journal. Its build on Launchpad is still to be confirmed.
- 1.8.1 was uploaded the day before: follow-ups to assessment practice (R35): a button
  for each chapter's assessment in the chapter list, scores in TopCoding's colors, and
  a resizable question list.
- 1.8.0 was uploaded the day before: assessment practice (R35), pastes that replace
  the selected text, and bullets after a numbered sub-item set apart.
- 1.7.0 was on the PPA before it, built 2026-11-19 (its log shows the
  unit tests ran: 426 tests, OK): phases 5–7 of CODE_REVIEW.md (performance, the test
  suite, code health), top-level bullets (CR11's decision) and TopCoding's header cells
  (CR28).
- 1.6.0 was on the PPA before it, built 2026-11-19: phases 1–4 of
  CODE_REVIEW.md, with R16, R29f, R29g, R32 and R33. 1.4.2 and 1.5.0 had failed
  to build there (CR1), so the PPA served 1.4.0 until now, and 1.5.0's changes
  reach it with 1.6.0. Users on 26.10 get nothing from it yet (R19), and 24.04
  and older need the snap (R17).
- One user so far; one book, six chapters, the largest with 192 items. One
  chapter has three drawings and is the largest file: 257 KB, 137 KB of it the
  drawings' scenes.
- Strong: outline editing, clean paste into TopCoding, bilingual spelling and
  word completion.
- Closed since 1.1.0: the chapter list (R1), find (R3), earlier versions (R4),
  unknown block types (R6), drawings (R12), UI tests (R13) and the editor split
  (R14).
- Gaps found in the README's known limits and in the reviews:
  - An item is a single paragraph (R7).
  - Connectors drift in TopCoding's proportional font (R11).
  - Undo is lost on close; Earlier Versions (R4) is the way back.
  - Drawings haven't been pasted for real between the app and TopCoding, in
    either direction (R30).
  - The UI is English only (R20).
  - The app doesn't show up in App Center search (R17).
  - The GitHub repository has no CI (R22).

## Bugs to fix

| ID | Bug | Why | Size |
|---|---|---|---|
| R32 | **Ctrl+I with nothing selected doesn't toggle italic** for the text typed next (reported 2026-11-18). The Getting Started chapter says it should (`guide.py`, "Formatting and undo"). Check Ctrl+B in the same state too | Italic has to be typed first and selected afterwards | S. **Fixed** in 1.6.0 as CR9 (CODE_REVIEW.md), for the likely cause: an input method setting the cursor again in place. To confirm on the desktop with your input method |

## Proposed releases

The groups were first planned as 1.2, 1.3 and 2.0. The daily-use items shipped
in 1.2.0 and 1.3.0 and drawings in 1.4.0, so the groups are now named by theme
and get a version number when they ship.

### Daily-use gaps — done in 1.2.0 and 1.3.0

| ID | Item | Why | Size |
|---|---|---|---|
| R23 | **Getting Started chapter**: F1, the menu or the start page opens a practice chapter that explains each control as an outline you can edit, with the keys in bold | You're still learning the controls. The shortcuts dialog lists the keys but doesn't show them in use | S. **Done** in 1.2.0 |
| R24 | **Command search**: one shortcut opens a search over every command; type a few letters to find and run one, with its shortcut shown next to it | You can use a feature before you remember its key, and you see the key each time you use it | M. **Done** in 1.3.0: Ctrl+Shift+P |
| R1 | **Chapter sidebar**: books and chapters in a collapsible side panel; click to open; Ctrl+PgUp / Ctrl+PgDn for the previous or next chapter | The file dialog is the only way to switch, and it gets slower with every chapter | M. **Done** in 1.2.0; F9 shows or hides it |
| R2 | **Chapter rename and order**: rename a chapter or change its number; reorder chapters by dragging them in the sidebar (or Alt+↑/↓ there); move one to another book or to Trash. Reordering renumbers the files (`<NN> <Title>.notz`) and the number stored in each chapter | The number and title are fixed at creation and are part of the filename, so chapters can't be renamed or put in a different order | M. **Done** in 1.2.0: F2 opens Chapter Properties; reordering hands out the book's existing numbers |
| R28 | **Rename a book** from the sidebar: renames its folder and the book name stored in each of its chapters; refuses a name another book already has | A book's name is fixed when its first chapter is created | S. **Done** in 1.2.0 (F2 on a book in the list) |
| R27 | **Resizable sidebar**: drag the edge between the chapter list and the text; the width is remembered. The split view used now has no drag handle, so this needs one of our own (or a `Gtk.Paned` in the wide layout, keeping the overlay for narrow windows) | Long book or chapter titles get cut off at the fixed width | S. **Done** in 1.2.0: a handle over the edge; double-click resets |
| R3 | **Find and replace** in the chapter (Ctrl+F, Ctrl+H): matches highlighted across items, with case and whole-word options | There is no find at all | M. **Done** in 1.3.0 |
| R4 | **Rolling backups**: keep the last few saved versions of each chapter and restore one from the menu | Autosave overwrites the only copy. A bad paste followed by closing the app can't be undone | S. **Done** in 1.3.0: Earlier Versions in the menu |
| R5 | **Zoom**: Ctrl+= / Ctrl+- / Ctrl+0, remembered | Text size is fixed in CSS | S. **Done** in 1.3.0; also Ctrl + scroll and a menu row |
| R6 | **Unknown block types**: show them as a read-only "made with a newer version" row and leave them out of Copy for TopCoding | A file with a drawing (R12) opened in an older version would otherwise show an empty item; text typed there isn't saved | S. **Done** in 1.2.0. Also keeps unknown fields of known items (1.1 dropped them) |

### Practicing assessments

| ID | Item | Why | Size |
|---|---|---|---|
| R35 | **Assessment practice** (asked 2026-11-25): import a TopCoding chapter assessment's report from the `.txt` its page downloads, graded or not; practice each question from a blank answer, with your original answer, the score, the sample answer and the feedback behind Reveal; drafts saved as you type, finished attempts kept and compared with the sample answer | Recall practice for the chapter assessments, next to the chapter's notes | M. **Done** 2026-11-25, released in 1.8.0. Follow-ups: R35a–R35e in phase 2 of [PLAN.md](PLAN.md) (spell checking in the answer editor, the last score next to each question, removing an assessment, a key for the window, merging drafts edited on two computers) |
| R37 | **Custom tests** (asked 2026-12-08): a Claude skill generates a practice test as `.txt` (open, a/b/c/d and multiple-choice questions, with their key and a target time), from chapter notes, a topic, attached sources or weak spots. The app imports it, linked to a book and chapters (both optional). You take it against a real-time clock with green, yellow and red brackets, as often as you like, and the app scores the choice questions. A finished attempt is exported for a second skill to rate, and its results are imported if you want. Requirements and phases: [docs/requirements/R37-custom-tests.md](docs/requirements/R37-custom-tests.md); file formats: [docs/formats/custom-tests.md](docs/formats/custom-tests.md) | Practice on any chapter, with new questions each time and timed like the real assessments, instead of the one fixed assessment per chapter | L. **Agreed** 2026-12-09, with its file formats and their golden files; next in [PLAN.md](PLAN.md#phase-11-custom-tests-l), the skills first |
| R38 | **Rating assessment practice** (asked 2026-12-18): Claude rates your practice attempts at TopCoding assessments, each answer out of 1 as TopCoding's grader does, with feedback and what to learn, shown beside TopCoding's score for your original answer. Rate with Claude… runs the rater skill through Claude Code without a window (`claude -p`), with your OK each time; rating by hand (Export Answers, Import) works too. Custom-test attempts get Rate with Claude… as well (R37d, folded in). Requirements: [docs/requirements/R38-rating-practice.md](docs/requirements/R38-rating-practice.md) | Practice has no score today: you judge your answers against the sample yourself. The rater is calibrated on TopCoding's grades, so a practice score can be compared with the original | M–L. **Agreed** 2026-12-18, with its defaults; phase 1, the spike, done 2026-12-19, with the rater recalibrated to TopCoding's December grading; phases 2–6 (practice files and their results, the rater's practice rules, practice scores, Rate with Claude…, the docs) done the same day; 1.14.1, uploaded on 2026-12-21, failed to build in the PPA; 1.15.0, with that fixed, uploaded on 2026-12-28; left, the check by hand, in [PLAN.md](PLAN.md#phase-12-rating-assessment-practice-ml) |

### Richer notes — not started

| ID | Item | Why | Size |
|---|---|---|---|
| R7 | **Line breaks inside an item** (Shift+Enter): continuation lines are indented under the label, with `│` where the tree continues; exported as `<br>` | Listed known limit; quotes and short lists need it | M (touches model, layout, export and paste) |
| R8 | **Fold sections**: click a label or press Ctrl+. to fold; the folded state is saved per chapter and doesn't affect export | Long chapters | M |
| R9 | **Search the book** (or all books); results open the chapter at the match | Builds on how completion already reads the other chapters | M |
| R10 | **Drag to reorder**: drag an item by its prefix to move it or change its level | Alt+↑/↓ is the only way to move items | M |
| R11 | **Connectors that line up in TopCoding**: pad with Unicode spaces sized to Roboto's character widths so the `│` columns align | Listed known limit. `export.code_prefix` aligns them but adds a code background | L (spike: measure in the browser and confirm TopCoding keeps those spaces) |
| R33 | **`!` and `?` bullet types** for important points and for uncertain ones (added 2026-11-18): built-in markers next to `•`, `+` and `-`, typed as `! ` and `? ` at the start of an item and reached by Ctrl+Shift+Space. Today they can only be added by hand in Edit Formatting Rules | Marks what to remember and what to check later, and the marks travel with the notes to TopCoding | S. **Done** 2026-11-18, released in 1.6.0: `important` (`!`) and `question` (`?`) in `rules.DEFAULTS` and the rules template, after `-` in the menus and the Ctrl+Shift+Space cycle; pasted `! ` and `? ` lines become these bullets. A user's `[markers.question]`, which the template used to suggest, changes the built-in one instead of adding a second |
| R34 | **Section links** (added 2026-11-24): a section's title or label named in any item's text links to that section; Ctrl+click or F12 goes there, Alt+← comes back. Detected from the text, so the file format doesn't change. Requirements: [docs/requirements/R34-section-links.md](docs/requirements/R34-section-links.md) | Chapters refer back to earlier sections by name; reaching them means scrolling or Ctrl+F | M. **Draft**, open questions to agree; follow-ups R34b–R34d there |
| R36 | **Line numbers and page indicators** (asked 2026-12-07): a gutter that can be hidden, numbering every line that would take space on a printed page; an estimate of how many A4 pages the chapter fills (one decimal) and where each page begins. Both shown by default; nothing is stored in the file. Requirements: [docs/requirements/R36-line-numbers-and-pages.md](docs/requirements/R36-line-numbers-and-pages.md) | Long chapters need a position to refer to and come back to, and a sense of their size on paper | M. **Built** 2026-12-07, released in 1.12.0; the check against a real print (N1) is still to do; follow-ups R36b–R36c there |

### Drawings — done in 1.4.0

| ID | Item | Why | Size |
|---|---|---|---|
| R12 | **Excalidraw block**. Spike first: can a native app put Lexical's clipboard JSON (`application/x-lexical-editor`) on the clipboard so that Chrome on Linux passes it to TopCoding? Then choose how to edit drawings: an embedded Excalidraw (adds a WebKitGTK dependency) or opening excalidraw.com and pasting the drawing back | The planned block type; TopCoding has a native Excalidraw node | L. **Done** in 1.4.0: embedded Excalidraw in WebKitGTK, bundled for offline use; Ctrl+D. Paste spike (2026-11-17): TopCoding's Excalidraw node has no HTML import, so a chapter with a drawing is copied as Lexical clipboard JSON inside Chrome's `chromium/x-web-custom-data` (`lexical.py`), and since 1.4.1 inside Firefox's `application/x-moz-custom-clipdata` too; the editor accepts that JSON (synthetic paste, same text and tables as the HTML path). The real pastes are still to try (R30) |

### Drawing follow-ups

Added 2026-11-17, after drawings shipped in 1.4.0.

| ID | Item | Why | Size |
|---|---|---|---|
| R29 | **Excalidraw performance**. Measure first, as in R15: time to open the drawing window, typing and drawing delay inside it, time to Done, preview rendering when a chapter with several drawings opens, and the effect of large scenes (pasted images) on autosave, undo and Earlier Versions. Then fix what is slow. Candidates: keep one warm, hidden web view instead of starting a new one (and a new web process loading the 5.6 MB bundle) for every Ctrl+D or Edit Drawing; render previews in parallel or ahead of time; keep scene data out of the undo snapshots. Undo turns the whole chapter into JSON after every edit, drawings included, and keeps up to 500 such snapshots | Drawings are new and untested at the scale of a real chapter; each one adds a WebKit page and its scene to every save and undo step. The one real chapter with drawings is 257 KB, 137 KB of it the scenes of its three drawings | S to measure, then M. **Measured** 2026-11-18, see [R29 measurements](#r29-measurements); R29a, R29c, R29b and R29d done, released in 1.5.0; R29e measured and left as it is; R29f (drawing on NVIDIA's driver) and R29g (blurry drawing in wide windows) done, released in 1.6.0 |
| R30 | **Excalidraw copy and paste polish**. First confirm the two untried real pastes: the app → TopCoding in Chrome (Ctrl+V into the notes editor), and TopCoding → the app (a real Ctrl+C there, read by `lexical.pasted_items`; released in 1.5.0). Fix what they turn up. Then, to be agreed: paste a selection copied in Excalidraw itself (excalidraw.com or the drawing window) as a new drawing; offer a copied drawing as a PNG too, for apps that don't take Excalidraw scenes; and match the header cells TopCoding makes from HTML (we write `headerState` 1 everywhere, it uses 3 in the first column) | Copy and paste is how drawings reach TopCoding, and both directions are built only from synthetic pastes and checked node shapes | M. Header cells match TopCoding's since 2026-11-19 (CR28 in CODE_REVIEW.md), not released. The two real pastes work, both directions, in Chrome and Firefox (checked 2026-11-19); what is left is the polish to be agreed |

#### R29 measurements

Measured 2026-11-18 with `tests/ui/measure_drawings.py` (how to run it is at its
top), on the UI tests' private display. That display draws without a GPU, so times
inside Excalidraw are upper bounds; the Python side is the same as on the desktop.
The chapters have about 100 items of notes and either 3 or 8 drawings of 110 elements
(like the larger drawing in your chapter 10), or 3 drawings with a pasted 1 MB picture
each. A copy of chapter 10 itself (180 KB, 2 drawings) was measured as well.

Fine as it is:
- Inside the drawing window, an input is drawn 40–65 ms later whatever the scene (110
  or 440 elements, or a 1 MB picture). Excalidraw's own handling takes 0–2 ms (12 ms
  to move all 440 elements); most of the rest is the test display's frame pacing.
  That held only for the test display's small window: on the desktop, with NVIDIA's
  driver, drawing was far slower (R29f below).
- Autosave takes at most 30 ms (21 ms for the 4 MB chapter with pictures), loading a
  chapter at most 15 ms, an Earlier Versions copy at most 3 ms, restoring one at most
  40 ms, and undo or redo at most 10 ms.
- Previews that aren't in the cache take 0.6–1.2 s for the first and about 0.35 s for
  each further one. That happens only when a chapter changed elsewhere, on a new
  machine, or after 300 newer previews, so rendering them in parallel isn't needed.
- Earlier Versions keeps about 54 copies of a chapter edited 2 hours a day for 30 days:
  9.5 MB for chapter 10, 215 MB for the chapter with 3 pictures.

#### Code review phase 5 measurements

Measured 2026-11-19 for phase 5 of CODE_REVIEW.md, before and after each change, with
`tests/ui/measure_drawings.py` (its chapters and its new sections) on the UI tests'
display, and plain Python for the helpers:

| What | Before | After |
|---|---|---|
| Earlier Versions with 54 copies of the 4 MB chapter: until the dialog shows (CR32) | 893 ms | 67 ms, details filled in over the next 0.9 s |
| The same with 8 drawings (825 KB) | 557 ms | 46 ms |
| A chapter of 500 items: text views re-measured by Enter, Tab or undo (CR33) | about 500 | 0–3 |
| Ctrl+Space in a book of 30 chapters: each key typed while the popup is open (CR34) | 2.8 ms | 0.09 ms |
| Opening the chapter with three 1 MB pictures, blocked (CR35) | 243 ms | 218 ms |
| Joining a paste of 5,000 lines (CR36) | 16.8 s | 98 ms |
| Counting the words of a 100,000-word text (CR36) | 1.4 s | 75 ms |
| Chapter rows freed after the chapter list is rebuilt (CR18) | 0 of 2 | 2 of 2 |

The 500-item chapter settles in the same 320 ms either way on the test display, whose
frame pacing dominates; the saving is CPU.

To fix, in the order R29a, R29c, R29b, R29d, then R29e (R29f and R29g were found later):

| ID | Finding | Fix | Size |
|---|---|---|---|
| R29a | Every drawing window leaves its web process running after it closes: about 85 MB each until the app quits (12 opens: 1 GB). Closing only hides the window. The lambdas on its buttons hold it in a reference cycle that runs through GTK, where Python's garbage collector can't see it, so the window, its web view and the process stay | End the web process when the window closes (`terminate_web_process()`) and break the cycle so the window is freed. A UI test that counts web processes | S. **Done** 2026-11-18, released in 1.5.0: a closed window ends its web process and lets go of its widgets (`DrawingWindow._release`). The window also kept its focus widget, the web view, after the view was taken out, so focus is cleared first. UI test: `test_a_closed_window_ends_its_web_process_and_is_freed`. Freeing the last web view exposed a crash on quitting, which 1.4.0–1.4.2 already had when the preview page had closed (60 s after the last preview) and no drawing window had been opened (the leaked ones prevented it): WebKit's default web context was freed after Python had stopped. The pages now use the module's own context |
| R29b | Previews are made at twice the drawing's size, not twice the size they're shown at (at most 760×600): chapter 10's are 5150×1467 px, 30 MB each as a texture. Decoding them blocks the window for about 80 ms per drawing when a chapter opens (0.9 s for 8 drawings). Done takes 0.9 s for 110 elements, 0.4 s of it frozen, and 3.1 s for 440 elements, 1.3 s frozen; the page's PNG export is about half of that, and decoding the new preview is part of the frozen time | Export the PNG at no more than 1520×1200 px (twice the shown size) in `web/drawing/main.jsx`, rebuild the page, and change the preview key so the old large previews are replaced. Chapter 10's become 1520×433, about 11× fewer pixels | S, plus the page rebuild. **Done** 2026-11-18, released in 1.5.0: the page caps the PNG at `drawing.PREVIEW_PIXELS`, which Python passes it, and `PREVIEW_VERSION` 2 in the preview key has every cached preview made again once. Measured again: Done takes 133 ms for 110 elements and 176 ms for 440 (44 and 48 ms frozen); opening the chapter with 8 cached drawings blocks for 0.3 s instead of 0.9 s, and its previews take 31 MB instead of 237 MB |
| R29c | The rows of a chapter are never freed when another chapter opens (every kind of row; the same kind of cycle as R29a). A text row costs about 40 KB, but a drawing row keeps its preview texture: each reopening of the chapter with 8 drawings added 240 MB | Break the rows' cycles, or release a row when the editor drops it. A UI test that counts live rows | S–M. **Done** 2026-11-18, released in 1.5.0: handlers on a row's widgets look the row up when the event comes (`rows.row_of`), and handlers on a text view's buffer hold the view weakly. That also frees the cells a table replaces when a row or column is added. Measured again: opening the chapter with 8 drawings three times kept the app at 405–436 MB (it grew from 705 to 1190 MB before). UI tests: `tests/ui/test_freeing.py` |
| R29d | Undo keeps the whole chapter as text, drawings included, for each of up to 500 steps. One step is 244 KB for chapter 10 (119 MB at 500 steps), 1.1 MB with 8 drawings (536 MB) and 8 MB with the 3 pictures (3.9 GB; the Cyrillic makes Python store 2 bytes per character). Every keystroke writes that text: 1.5 ms for chapter 10, 19 ms with the pictures | Keep the scenes out of the snapshot text: a snapshot refers to each drawing's scene, shared between steps until the drawing changes | M. **Done** 2026-11-18, released in 1.5.0: a snapshot's text leaves drawings' data out and the snapshot holds each drawing's data dict itself (`outline_undo._content`), which is never changed in place. Measured again, a step is 31–32 KB whatever the drawings (15–16 MB at 500 steps instead of up to 3.9 GB), a keystroke costs 0.4 ms instead of up to 20 ms, and undo or redo about 2 ms |
| R29e | Opening the drawing window takes 0.9 s (1.25 s the first time): 0.25 s to load the page and 0.65 s for Excalidraw to start, about the same for 2 elements as for a picture | Keep one hidden page with Excalidraw already started and hand it the scene; that keeps one web process (about 85 MB) while the app runs. Measure on the desktop first: the 0.65 s may be shorter there | M. **Decided** 2026-11-18: left as it is. On the desktop (GNOME on Wayland, with a GPU) it takes the same 0.88–0.94 s, and 2.2 s the first time in a session. Of a warm open, about 170 ms is starting the web process and requesting the page, 100 ms evaluating the bundle, 430 ms React mounting Excalidraw (JavaScript, before anything is painted) and 160 ms until it has finished loading. A page kept running would cut it to roughly 0.1–0.3 s, but costs one web process (about 150 MB) while it is kept |
| R29f | Found 2026-11-18 on the desktop, after R29: drawing in the window is sluggish. Ubuntu's WebKitGTK doesn't use the GPU when NVIDIA's own driver is loaded (this machine: RTX 2070 Super, driver 595). That is a Debian patch, made after older drivers showed blank pages; upstream WebKit declined it. So the page is drawn on the CPU and every frame is copied to the app: a pen stroke updated 8 times a second (124–142 ms a frame) in a 2000×1300 window and 5 times in 2480×1380, with the web process using a whole core. The test display draws without a GPU anyway, so R29's measurement couldn't see this | Set `WEBKIT_FORCE_DMABUF_RENDERER=1`, which skips only that check, when NVIDIA's driver is loaded and the user hasn't set WebKit's own switches. GTK's default Vulkan renderer then can't take the compressed buffers WebKit hands it, so it copies each frame through the CPU (the app at 120–190% CPU while drawing): use GTK's GL renderer (`GSK_RENDERER=gl`) there too, unless the user has chosen one | S. **Done** 2026-11-18, released in 1.6.0: `gpu.prefer_gpu` (moved there from `drawing_web` by CR1). A stroke now draws at 60 frames a second with the app at 9% CPU, and the drawing window and the editor were checked to look right. `scripts/measure-drawing-stroke.py` measures a stroke on the real display. The UI tests name their displays' renderers, so they don't depend on the machine's driver |
| R29g | Found 2026-11-18 after R29f: with the GPU on, the drawing looked blurry in the drawing window, smeared sideways. WebKit 2.52's compositor draws a canvas wider (or taller) than 2048 pixels about half a pixel off when that size is odd: 2049 and 2493 pixels were blurred, 2048, 2050, 2200 and 2492 sharp. Only Excalidraw's canvas, not the page's text, and not on the CPU path. WebKit bug 317744 (the Skia compositor leaves a layer's origin out when it draws content in tiles) looks like the cause. The drawing window is 80 pixels narrower than the main window, so its width was often odd | Give the web view an even width and height; the pixel left over shows the window's background | S. **Done** 2026-11-18, released in 1.6.0: `drawing_web._EvenSize`, a layout manager on the bin around the view. Sharp at 2201 and 2493 pixels and after maximizing, and a stroke still draws at 60 frames a second. UI test: `EvenSizeTest`. Drop it once WebKit fixes the offset |

### Review assistant

| ID | Item | Why | Size |
|---|---|---|---|
| R31 | **Built-in LLM review box**: a panel beside the chapter where a language model reviews the notes, for example gaps against the chapter's headings, unclear or wrong statements, and spelling and grammar in English and Bulgarian. Suggestions are shown for you to accept one at a time, each as an undo step; nothing is changed without you. Spike first: which provider and model, where the API key is kept, how the chapter is sent (the app makes no network requests today, and the project has no pip dependencies, so plain HTTPS from the standard library), what is sent (text only, or drawings as pictures too) and what it costs | A second reader for the notes before they go to TopCoding | L (spike: provider, privacy and cost, see Open questions) |

## Foundations (alongside the daily-use items)

| ID | Item | Why | Size |
|---|---|---|---|
| R13 | **UI tests**: turn this project's test-harness scripts (drive keys, step the GTK main loop, check row positions frame by frame) into `tests/ui/` that run without a visible window | The hidden cursor and the tall first item were caught by hand | M. **Done**: `scripts/ui-tests.sh`; real key presses through Broadway since 1.3.1 |
| R14 | **Split `ui/outline.py`** into keys, selection, clipboard, menus, multi-cursor and undo modules, with no change in behavior | Every item above lands in this one file | M. **Done** in 1.3.1: `outline.py` plus eight `outline_*.py` mixins, methods moved unchanged |
| R15 | **Large-chapter check**: generate a 500-item chapter and measure open time, typing delay and memory. Only if it's slow, create rows lazily | Every item is its own GtkTextView; the largest real chapter has 192 items (56 on 2026-11-06) | S to measure |
| R16 | **Changes on disk**: notice when the open file changes outside the app (Syncthing, Nextcloud, a second machine) and offer to reload | Chapters are plain JSON in Documents, so they're easy to sync. Without this, an autosave could silently overwrite the other copy | S. **Done** 2026-11-19 as CR10 (CODE_REVIEW.md), released in 1.6.0: before writing, a save that finds the file changed since it was opened or saved asks Reload or Keep Mine, and the other version goes to Earlier Versions either way. It notices at the next save, not the moment the file changes |

## Distribution and reach

| ID | Item | Why | Size |
|---|---|---|---|
| R25 | **New app ID** `dev.simo_andreev.notterizmus`. Rename 11 files (desktop entry, metainfo, MIME definition, 8 icons) and update the ID wherever `git grep dev.simo.Notterizmus` finds it (`APP_ID`, `debian/install`, `debian/copyright`, `snap/snapcraft.yaml`, `install.sh`, the renamed files themselves, docs). Add a `<replaces>` entry for the old ID `dev.simo.Notterizmus` to the metainfo so App Center treats the PPA upgrade as the same app. The `.notz` MIME type and `~/.config/notterizmus` stay as they are | Flathub accepts only IDs whose domain you control, and it doesn't allow a rename shortly after acceptance, so the new ID has to come first | S |
| R26 | **A page on `simo-andreev.dev`** (for example GitHub Pages on that domain) that links to the app and serves Flathub's verification file at `/.well-known/org.flathub.VerifiedApps.txt`. A DNS TXT record at `_flathub.simo-andreev.dev` also works for verification | The domain has no website yet. Flathub wants the domain reachable over HTTPS and prefers a page linking it to the app; the page can also be the app's homepage in App Center | S |
| R19 | **Every current Ubuntu release in the PPA**: copy each app version to 26.10 (`stonking`) and to each new Ubuntu release as it comes out (Launchpad copies the built package; nothing is rebuilt) | 26.10 users can't install the app today | S per release |
| R22 | **Public source repository**: GitHub for issues and CI (unit tests, lintian, release checks); Launchpad imports it, so snap builds (R17) and the PPA live next to the code | Needed for R17, R18 and R21, and for bug reports from others | S. **Partly done**: public on GitHub (`simo-andreev/Notterizmus`) with issues on; no CI yet; the Launchpad import isn't checked |
| R17 | **Snap Store**: Launchpad builds the snap from the repository and uploads it to the store, so publishing doesn't need snapcraft and LXD on your machine (they're still the quickest way to test). App Center search then finds the app, and the snap covers Ubuntu 20.04–24.04 | Today App Center lists the app only once it's installed, and the PPA can't reach older releases | M (needs your store account) |
| R18 | **Store listing**: screenshots and a short feature list in the AppStream metadata | Shown by App Center, the Snap Store and Flathub; screenshots need a public URL (R22) | S |
| R21 | **Flathub**: GNOME runtime, the English and Bulgarian dictionaries bundled, and access to the Documents folder (checked against the localized path, as was done for the snap) | Reaches Linux Mint, Fedora and other distributions where snaps are rare | M |
| R20 | **Translations**: gettext and a Bulgarian UI | Your desktop is in Bulgarian, and course students would expect it too | M |

## Ubuntu support

What each release ships, checked on Launchpad on 2026-11-06, compared with
what the app needs: GTK 4.12, libadwaita 1.8 (1.5 apart from the shortcuts
dialog) and Python 3.11.

| Release | Support | GTK | libadwaita | Python | Native package possible? |
|---|---|---|---|---|---|
| 20.04 `focal` | Ubuntu Pro (ESM) only since 2025 | none | none | 3.8 | No |
| 22.04 `jammy` | until 2027 | 4.6 | 1.1 | 3.10 | Only with fallbacks for about ten widgets |
| 24.04 `noble` | until 2029 | 4.14 | 1.5 | 3.12 | Yes, with a fallback for the shortcuts dialog |
| 26.04 `resolute` | until 2031 | 4.22 | 1.9 | 3.14 | Yes (today) |
| 26.10 `stonking` | until mid-2027 | 4.24 | 1.10 | 3.14 | Yes, by copying the package |

| Option | Covers | Pros | Cons | Work |
|---|---|---|---|---|
| **A. PPA for current releases** (R19) | 26.04, 26.10 and newer | No code changes; native look and speed | Nothing before 26.04, so 24.04 LTS users are left out | S per release |
| **B. A plus 24.04 in the PPA** | adds 24.04 | Native on the previous LTS; small code change | Every release must also be tested on GTK 4.14, where the text-view workarounds may behave differently; slightly older look; newer libadwaita widgets need fallbacks | S–M once, then a test pass per release |
| **C. B plus 22.04 in the PPA** | adds 22.04 | Native on 22.04 | Fallbacks for about ten widgets and the scrolling code, Python 3.10, GTK 4.6's older text view; doubles testing for a release whose standard support ends in 2027 | L, ongoing |
| **D. Snap for older releases** (R17) | 20.04 and newer, with one build | Same GTK and libadwaita as 26.04 everywhere; snapd is preinstalled on Ubuntu; App Center search finds it; updates arrive automatically; the only way to reach 20.04 | The first install also downloads the shared GNOME runtime (`gnome-core26`, about 500 MB); slower first start; settings live in `~/snap/notterizmus/` (notes stay in Documents); installing both the snap and the PPA package gives two icons | M once |
| **E. Flathub** (R21) | 20.04 and newer, plus other distributions | Reaches beyond Ubuntu | Not preinstalled on Ubuntu and not shown in App Center, so users install Flatpak and add Flathub first (on 20.04 from the Flatpak PPA, since the archive has Flatpak 1.6 from 2020) | M once |

**Chosen: A + D** (2026-11-06), with E coming later through R21. That covers
20.04 onwards with a single code path. B and C are dropped. When R19 and R17
land, the README's install section should say: PPA for 26.04 and newer, snap
for 20.04–24.04.

Publishing both the snap and the Flatpak has no major drawback. The costs are:
- two build manifests to keep working;
- dictionaries bundled in each;
- settings stored in a different folder per package type;
- the app ID change (R25), done once, before either store sees the app.

## Not planned

- General word processing or Markdown. The README keeps the scope to chapter notes.
- Built-in sync or accounts. The files are plain JSON in Documents, and R16
  makes folder-sync tools safe to use.
- Undo that survives closing the app. R4's backups cover recovery more simply;
  say if you still want it.
- Paste targets other than TopCoding (Google Docs, Notion). The HTML may already
  work there, but it's untested and not designed for.
- Windows and macOS. Linux only for now (decided 2026-11-06).
- Native PPA builds for 22.04 and 24.04. The snap covers them (options B and C
  under Ubuntu support).

## Suggested order

1. R23, then R13 and R6. R23 helps you right away. Tests come before the big
   changes, and R6 should be on users' machines well before any file contains a
   drawing. **Done.**
2. R2 and R28 (renaming and reordering), R27, R4, R24, then R3 and R5. **Done.**
3. R14, the split, once the tests cover the keys and clipboard. **Done.**
4. Before sharing with the course: R25 (the new ID), R19, R22 with R26, R17
   and R18, and later R21 and R20. R22 is partly done.
5. Richer notes in the order R7, R8, R9, R10, with R11 as a separate spike.
6. Drawings (R12). **Done** in 1.4.0, ahead of steps 4 and 5.
7. Added 2026-11-17 and not yet placed against steps 4 and 5: R30's two
   real-paste checks, which are quick; then R29's measurements, R30's fixes and
   R31's spike. R29 is done (2026-11-18): measured, fixes R29a–R29d made (released
   in 1.5.0), and R29e decided against. R29f and R29g, found later, are done
   (released in 1.6.0).
8. Added 2026-11-18: the R32 fix, at any time; R33 with the richer notes in
   step 5. Both are **done** and released in 1.6.0, R33 ahead of step 5 (R32 as
   CR9, to confirm on the desktop).
9. Added 2026-11-24: R34, after its open questions are agreed. Its book-wide
   follow-up (R34b) shares a title index with R9.
10. From 2026-11-27, the order is [PLAN.md](PLAN.md): it combines every open item here
    with the findings of REVIEW.md (the 1.7.0 review), data safety first.

## Open questions

- **R31, the review box**: which provider and model (a cloud API, or a local
  model that keeps notes on the machine)? Is a paid API key acceptable? "Not
  planned" rules out built-in accounts, and a provider key is close to one.
  What should a review check: content against the book, wording, spelling,
  the outline's structure?
- **R30**: which of the candidate polish items matter to you (Excalidraw → app
  paste, PNG copy)? Matching TopCoding's header cells is done (CR28).
