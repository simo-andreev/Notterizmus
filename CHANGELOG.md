# Changelog

## 1.15.1 — 2026-12-28

- When a rating fails, its message has **Try Again**, which asks once more for the same attempt. If Tests and Assessments was closed meanwhile, the main window's message has it too.
- When Claude Code isn't signed in, its sign-in has expired or it is too old, the message has **Open Terminal**: it opens your terminal with the command typed, for you to run with Enter. The message stays, for Try Again afterwards. Without a terminal, the command is copied.
- An attempt that isn't rated has a **Rate** button in Practice Scores, on its results page and in a test's review, no longer only in a menu.
- **Practice Scores** and an attempt's results open much larger, using most of the window's height, and a button in their header expands them to nearly the window's width. The choice is remembered.

## 1.15.0 — 2026-12-28

- Answers to assessments and tests get the notes' **Ctrl+Space**: it completes the word at the cursor, or lists fixes for a misspelled one, in the same popup. Words come from the page's prompts and your answers and from the linked chapters, then the book's other chapters, then the dictionary; never from a hidden sample answer or a test's key.
- A word you add to the dictionary or ignore loses its underline everywhere at once, in the notes and in the answers. Each window used to keep its own list, so the other went on underlining it.
- Picking a spelling suggestion in an answer puts the cursor after the word, as in the notes.

## 1.14.2 — 2026-12-28

- 1.14.1's build failed in the PPA, because one test expected Bulgarian local time; the test is fixed. The app is the same as 1.14.1. Not uploaded: 1.15.0 has it, so if you had 1.13.0 from the PPA, everything in 1.14 below is new to you too.

## 1.14.1 — 2026-12-21

- Line numbers and page marks stay on their rows when you change the text size. In a chapter shorter than the window, they used to stay where the rows were at the previous size, so the numbers drifted away from their lines and the page marks fell between the wrong rows. The numbers and page count themselves never changed with the text size, and still don't: they count lines as printed, at 11 pt.

## 1.14.0 — 2026-12-19

- **Practice scores**: **Practice Scores…** in an assessment's menu lists your finished practice attempts, newest first, with their scores in TopCoding's colors, or "not rated". Each opens its results: every practised answer's practice score beside the score TopCoding gave your original answer, the feedback, the questions you didn't practise, and what to learn. An attempt's score counts the questions you answered, each out of 1, as TopCoding does, leaving out answers changed after their Reveal.
- **Rate with Claude…** has Claude Code rate a practice attempt in the background, with the app's own copy of the rater skill: from an attempt in Practice Scores, or **Rate** on Finish Attempt's message. It asks first, saying what it sends, as which account, and that it counts toward your Claude plan. A practice attempt is rated twice and the mean kept, so the score stays steady. A bar shows how long it has run, with **Cancel**; closing the Tests and Assessments window doesn't stop it, and quitting asks first. When it's done, a message gives the score, with **Show**. It needs the `claude` command, signed in; not installed, not signed in, too old, a usage limit or an expired sign-in are said in words. Not in the snap or a Flatpak.
- A test's review has **Rate with Claude…** too, for its open questions, rated once.
- Without Claude Code, **Export Answers…** and **Copy Answers** on a practice attempt give it to Claude by hand, without your original answers or scores, and the results Claude returns import as a test's do.
- The question list shows last time's practice score beside its word count, "Last time: 0.85 · 24 words", in its color, and **Earlier Attempts** shows each answer's score and feedback. The list shows the last practice percentage on the assessment's row.
- **Reveal** saves at once, and only an answer changed after its Reveal is marked "changed after Reveal".
- The formatting rules have a new `[rater]` section: the command, the model, and how long a rating may take (10 minutes).
- **The rater skill** (`notterizmus-tests` plugin 0.3.0) rates practice attempts, and is recalibrated on 17 graded TopCoding reports to TopCoding's grading since December 2026, which checks the sample answer's points one by one. Update the plugin in Claude Code for rating by hand; Rate with Claude… uses the app's own copy.

## 1.13.0 — 2026-12-09

- **Practice tests**: import a test written by Claude's new test generator skill (the `notterizmus-tests` plugin in `claude/`). The Assessments window is now **Tests and Assessments**, and lists tests beside your TopCoding reports, by book. **Import Test or Report…** in the menu (still a drop on the window, and now **Paste Test or Results** in its menu) tells a test from a report by its content. After an import, the app asks which book and chapters the test goes with, offering the ones the test names, and the link follows them through renames and moves. The test's page shows what it is, without the questions: its questions by kind, points, target time and how choice questions are scored. A changed version of a test asks to replace it, keeping the earlier one; the trash button moves a test to the Trash, with **Undo**.
- **Take a test against the clock**: **Start Attempt** on a test's page starts a real exam clock, shown in the header bar as time left, then time over, in green, yellow and red, with a message when it turns yellow and when time's up. Choice questions have radio or check buttons, which the keys a–j pick; open ones the spell-checked answer editor. Answers are saved as you go and merged across computers, and reopening the test goes back into the attempt. **Finish Attempt** scores the choice questions and shows the review, with the right answers, the explanations, the sample answers and the time each question took. Attempts are listed on the test's page and can be moved to the Trash; **Discard Attempt** drops one in progress, with **Undo**.
- **Export Answers…** saves a finished attempt as an answers file, in the folder you used last, for Claude to rate; **Copy Answers** puts the same text on the clipboard, to paste into a chat.
- **A chapter's tests**: right-click a chapter in the chapter list for **Tests for This Chapter…** and **Import Test for This Chapter…**; both are in Search Commands for the open chapter.
- **Import results**: the rater's results file imports like a test, checked against its attempt; the review shows the scores, the feedback and what to learn, and the totals show on the test's page and in the list. **Remove Results** takes them away, with **Undo**.
- **The rater skill**: the `notterizmus-tests` plugin (0.2.0) adds **notterizmus-test-rater**, which rates an exported attempt for Claude: it keeps the app's choice scores, scores the open questions against their key points, and writes a results file with feedback and what to learn. Calibrated on graded TopCoding reports.
- The formatting rules have a new `[tests]` section: `choice_scoring`, how right and wrong picks count in tests' choice questions.
- Opening another assessment while one is open, from the chapter list or by importing it, now shows it; the window used to go back to the list instead.

## 1.12.0 — 2026-12-07

- Line numbers on the left of the chapter, and where its A4 pages would break. The numbers count the lines the chapter would take printed: spacer and blank lines have numbers, and an item long enough to wrap on paper takes one per printed line, so the window's width and the text size never change them. **Ctrl+Shift+L** shows or hides them, **Ctrl+L** goes to a line, a click on a number puts the cursor there, and a drag down the numbers selects items.
- A dashed line marks where each page would begin (“page 2”, or “page 2 · inside the item”), and the window's subtitle gives the page count: “Book · page 3 of ≈ 6.4” for the page the cursor is on, or “≈ 6.4 pages” with the page breaks hidden (menu → **Show Page Breaks**). It's an estimate for Copy for TopCoding's text printed from the browser in Roboto 11 pt on A4 with 2 cm margins; the new `[pages]` section of the formatting rules changes the page, margins, font size and line height.

## 1.11.0 — 2026-12-02

- In a graded assessment, the eye button on a question in the list shows its original score there without revealing your answer, the sample answer or the feedback, and the same button hides it again. The eye button in the header bar shows every question's score at once, and turns them all off again. The scores are in TopCoding's colors, and the color button turns those off as for revealed scores. Showing a score doesn't count as revealing the question, and it isn't saved: each time you open an assessment, the scores start hidden.

## 1.10.0 — 2026-11-28

- The match Find is on is easier to read in dark mode: it's solid orange with black text, as in web browsers. The white text on see-through orange was hard to read (3.8:1, under the 4.5:1 that text needs).
- A file that can't be opened says why in words: “Could not open 98 Notes.notz: this isn't a Notterizmus chapter file”, “…: it isn't there any more”, “…: it's a folder, not a file”. It used to show Python's own message, such as “Expecting ',' delimiter: line 1 column 81 (char 80)” or “'utf-8' codec can't decode byte 0x80 in position 128”. That message now goes to the log (`journalctl`).
- Screen readers such as Orca call the app “notterizmus”. They used to call it “__main__.py”, the name of the script that starts it.
- What the window remembers (the last chapter, spelling choices, text size, the chapter list, the window's size) is kept in `~/.local/state/notterizmus/state.json`, where GNOME expects state, instead of with the settings in `~/.config/notterizmus/`. The old file is read the first time, so nothing is forgotten, and left in place.
- Ctrl+W closes the window, as in other GNOME apps; in the Assessments window it closes that window, and your answer is saved first. Selecting a little more each time (the word, the item's text, the item, the section) moves to **Alt+W**, and going back a step to **Alt+Shift+W**.
- F10 opens the main menu, as in other GNOME apps. It is in the Keyboard Shortcuts window too.
- The window opens at the size it had when you closed it, and maximized if it was. It always opened at 1100 × 800.
- A chapter moved to the Trash takes its earlier versions with it, and **Undo** brings both back. They used to stay in `~/.local/share/notterizmus/backups/` for good, out of sight, even after the Trash was emptied. **Delete Versions…** in Earlier Versions moves all of the open chapter's copies to the Trash, after asking.

## 1.9.0 — 2026-11-28

- Assessment answers are spell-checked as you type, in the language of the chapter the assessment goes with (the one chosen for it, or else by its text), with the same right-click suggestions, **Add to Dictionary** and **Ignore** as the notes. A replaced word comes back with Ctrl+Z, and **Check Spelling** in the main menu turns it off and on for both windows.
- The question list shows what you did with each question in your last finished attempt, under its prompt: "Last time: 42 words" or "Last time: left blank", with "· revealed" if you revealed it. It never shows the original score or the sample answer: those still wait for **Reveal** in the attempt you're on.
- The trash button on an assessment in the Assessments window moves it, with its drafts and attempts, to the Trash; **Undo** on the message brings it back. A folder the app can't read has the button too. You used to have to delete the folder in `.assessments` yourself.
- Ctrl+Shift+T opens the Assessments window, at the open chapter's assessment if it has one, like **Assessments…** in the menu. It is in the Keyboard Shortcuts window and Search Commands too.
- A practice draft changed on two computers (through a sync tool) is now merged question by question. Each question takes the answer from the computer that changed it, and a question changed on both takes the newer edit. The other answer goes to **Earlier Attempts**, marked "set aside when drafts were merged". The open page shows the answers that came in, and Ctrl+Z takes one back. The whole other draft used to be kept as an attempt, so its answers were missing from the one you were working on.

## 1.8.2 — 2026-11-27

- Closing the window no longer loses your edits when the chapter can't be saved, for example in a read-only folder or on a full disk. The window stays open, your edits are written to `~/.local/share/notterizmus/unsaved/`, and you choose **Retry**, **Save a Copy…** or **Quit Without Saving**. It used to close without saving.
- A chapter that can't be saved now says so until it can: a banner under the header bar gives the reason and a **Retry** button, the title starts with "•", and the app retries by itself every few seconds, then every minute. A failed autosave used to be one 3-second toast that named a hidden temporary file.
- Opening another chapter while the open one can't be saved writes your edits to `~/.local/share/notterizmus/unsaved/` and says where. They used to be dropped without a word.
- Your typing is saved when the session ends (logging out, shutting down) and when the app is stopped by a signal (`kill`, Ctrl+C in the terminal it was started from, that terminal closing); until now the last second of typing was lost. Typing that never pauses is saved at least every 5 seconds; the save used to wait for an 800 ms pause.
- **Keep Mine** no longer overwrites the other program's version when Earlier Versions can't keep it (a full or read-only data folder): yours is saved beside it as `NN Title (conflict YYYY-MM-DD).notz`, and the window goes on editing that file. **Reload** keeps yours the same way. Both used to say the other version was in Earlier Versions when it wasn't.
- A renamed or renumbered chapter whose file can't be read back right after the change no longer raises an error and ends up saved twice, under its old name and its new one. The window follows it to its new name and says the file couldn't be read.
- Failures that used to pass without a trace are logged to the journal (the app's standard error), and `NOTTERIZMUS_DEBUG=1` logs more. When Earlier Versions can't be written, the app also says so once a session; the copies used to stop without a word.
- Earlier Versions copies are written in one step, like chapters, so a crash or power cut can't leave a half-written copy that Earlier Versions can't read. Temporary files left behind by a save that a crash interrupted are removed after a day.

## 1.8.1 — 2026-11-26

- **Assessments from the chapter list**: each chapter ends in a button that opens its assessment. A chapter without one gets a button that imports a report for that chapter, without asking which chapter, and opens it.
- Revealed scores are colored as TopCoding colors them: green from 0.8, amber from 0.5, red below, so an unanswered question is red. They also show in the question list now, and the original score at the top is colored by its percentage: green from 80%, amber from 65%. The color button in the header bar turns the colors off until the window opens again; the scores stay.
- The question list of an assessment can be dragged wider or narrower; its width was fixed. **Import Assessment Report…** in a chapter's right-click menu no longer asks which chapter.

## 1.8.0 — 2026-11-25

- **Assessments**: practice a TopCoding chapter assessment from the report you download from it as `.txt`. Menu → **Import Assessment Report…** reads the file, graded or not yet graded, and attaches it to the chapter it goes with. Each question starts with a blank answer; **Reveal** shows the answer you gave, its score, the sample answer and the feedback, and **Load My Original Answer** brings yours back. Answers are saved as you type; **Finish Attempt** keeps them in **Earlier Attempts**, where you can compare them with the sample answer. Importing the graded download of a report you imported before grading adds its scores and keeps your practice.

- Pasting over selected text replaces it, whatever is pasted. An outline, items copied in the app, or **One Item per Paragraph** after a paste used to keep the selected text and add the pasted items after it. Selecting all of an item's text and pasting an outline puts the outline in its place.

- Bullets that come after a numbered sub-item but belong to the item above it get a `│` spacer line before and after them, so they no longer read as that sub-item's. Turn it off with `spacer_around_parent_leaves = false` in `rules.toml`.

## 1.7.0 — 2026-11-19

- A top-level item can be a bullet: type `* ` (or another bullet's trigger) at its start, use Ctrl+Shift+Space or the item-type menu, or paste bullets there. A bullet after a numbered item is set apart by a blank line. Shift+Tab still turns a bullet into the next numbered item.
- Menus and the Ctrl+Space popup are let go once they close; each one used to stay in memory until the app quit, the Ctrl+Space popup with the text it was opened on.
- **Earlier Versions** opens at once on big chapters: 0.07 s instead of 0.9 s for 54 copies of a 4 MB chapter. Each copy's item count and "same as now" are filled in a moment later.
- Long chapters are lighter to edit: Enter, Tab and undo in a chapter of 500 items re-measure the few rows they change instead of every row. Ctrl+Space in a book of 30 chapters keeps up with typing (0.09 ms a key instead of 2.8 ms), and pasting 5,000 lines takes 0.1 s instead of 17 s.
- **Copy for TopCoding** with a drawing gives tables the same header cells TopCoding makes itself: the first cell of a header row is both a row and a column header.

## 1.6.0 — 2026-11-19

- **Changed on disk**: if another program changes the open chapter's file (a sync tool, a second machine), the app asks before saving over it. **Reload** takes that version, and Ctrl+Z brings yours back; **Keep Mine** saves yours. The other version stays in Earlier Versions either way.
- **`!` and `?` bullets** for important and uncertain points: type `! ` or `? ` at the start of an item, or choose them from its menu.
- With NVIDIA's driver, drawing uses the GPU: a stroke in the drawing window draws at 60 frames a second instead of 8. Drawings stay sharp in wide windows.
- Nothing typed is lost when another chapter opens (from Files, Undo after a move to the Trash, New Chapter); the last second of typing used to go.
- Saves reach the disk before they replace the chapter, and keep its permissions; every save used to make a chapter readable by you alone.
- Renumbering or reordering chapters puts everything back if it fails halfway, and a chapter left hidden by a crash in the middle of one is offered back at start-up. Earlier Versions follow chapters that swap places, untitled ones too, and keep their order in the hour that comes twice when daylight saving ends.
- **Paste as Plain Text** and **One Item per Paragraph** no longer undo what you typed after the paste. Pasted "Yes) …" stays text, Bulgarian letter labels ("а)", "б)") become numbered items, and clipboard data that can't be read falls back to its text.
- **New Chapter** takes long titles (the file name is shortened), makes chapter 10 when there is a chapter 100, says when it can't write the file, and a book whose name starts with a dot is listed.
- Top-level items stay numbered when `* ` is typed at their start or bullets are pasted there, and an item type that can't apply leaves what you typed.
- The drawing window asks before Cancel throws away any change, a new background included; a file opened while it is open waits; and its menu no longer offers Mermaid to Excalidraw or Web Embed, which can't work offline.
- Fixed: Shift+click after Ctrl+W or after clicking a drawing; toasts with “&” or “<” in a title; Delete Block on a block from a newer version; Getting Started's own words going unflagged in other chapters; Ctrl+B or Ctrl+I before typing with some input methods.
- A broken `state.json` can't keep the app from starting, and a `rules.toml` whose triggers clash or that names an unknown number format is reported.
- The package builds on Launchpad again (1.4.2 and 1.5.0 never did: their tests needed PyGObject), and it recommends the Bulgarian spelling dictionary.

## 1.5.0 — 2026-11-18

- **Paste** a copy of TopCoding's notes that includes a drawing, and the drawing arrives too, where it was among the items (Chrome and Firefox); before, only the text and tables did. Built from TopCoding's clipboard format and not yet tried with a real copy from TopCoding.
- **Delete** and **Ctrl+X** remove only the items selected. A selection that ended on a section heading used to take the items under that heading along, though it never reached them. Sub-items that weren't selected move up into the deleted item's place, and Copy takes only the selected items. Ctrl+W gains a step: the item, then the item with its sub-items, then the section.
- Drawings use far less memory: a closed drawing window ends its web process (about 85 MB each), a chapter's rows are freed when another chapter opens, previews are made no larger than they are shown (31 MB instead of 237 MB for 8 drawings), and undo steps share drawings instead of copying them (about 32 KB a step instead of up to 8 MB).
- **Done** in the drawing window takes about 0.15 s instead of 0.9–3.2 s, and a chapter with drawings opens faster.
- Quitting no longer crashes when drawing previews were made and no drawing window was opened; 1.4.0 to 1.4.2 did.
- Development: `tests/ui/measure_drawings.py` measures how fast drawings are; UI tests check that drawing windows and rows are freed.

## 1.4.2 — 2026-11-17

- **Ctrl+A** selects all items again while the Bulgarian (or another non-Latin) keyboard layout is on; before, it selected only the current item's text. The editor's other Ctrl and Alt shortcuts (Ctrl+B, Ctrl+I, Ctrl+W, Ctrl+Z and the rest) work on such layouts too.

## 1.4.1 — 2026-11-17

- **Copy for TopCoding** takes drawings along when TopCoding is open in Firefox too; before, only the text and tables arrived there.

## 1.4.0 — 2026-11-17

- **Drawings** (Ctrl+D, the menu, Alt+Insert or Search Commands): [Excalidraw](https://excalidraw.com) opens inside the app, offline. **Done** puts the drawing under the item as a picture; double-click it or use **Edit Drawing** to change it. Adding, changing and deleting a drawing are undo steps.
- **Copy** above a drawing, or a click on it and Ctrl+C, copies that drawing alone.
- **Copy for TopCoding** takes drawings along: a copy with a drawing also carries the TopCoding editor's own format, which is the only way it accepts drawings. Copies without drawings are unchanged.
- Needs WebKitGTK (`gir1.2-webkit-6.0`), installed with the package. The package is about 6 MB larger for the bundled Excalidraw.

## 1.3.2 — 2026-11-16

- Dragging the mouse from one item to another selects whole items (within one item it still selects text); near the top or bottom edge the outline scrolls and the selection keeps growing.
- A table copied on its own (from a web page, say), or together with plain text, is pasted after the current item instead of being lost.
- A chapter file that is damaged or isn't a chapter, or a `rules.toml` with a value of the wrong kind, is reported instead of keeping the app from starting; the defaults apply for the rules.
- Fields and a format name written by a newer version are kept when a chapter is saved; a save that fails leaves no temporary file behind.
- Renumbering or reordering chapters stops before moving anything if one of them can't be read; renaming a book carries on past a chapter it can't rewrite and says which.
- Deleting a top-level item turns its bullets into numbered items, as outdenting them would.
- After an undo, typing and shortcuts go to the item that has the cursor.
- Development: each UI test run is isolated in its own runtime folder, so runs can go in parallel; a hung test is stopped with a traceback, and Python warnings fail the run.

## 1.3.1 — 2026-11-14

- Text is drawn hinted (GTK's manual font rendering when the desktop is on automatic), so thin strokes stay visible: the top bar of "=" faded until it looked like "-".
- Escape closes the find bar from anywhere in it (the replace field and buttons too) and from the text, after extra cursors and item selection.
- Ctrl+F on a selected word starts at that word; Search Commands keeps the text selection for Bold and Italic; Enter right after typing in either search acts on what was typed.
- Earlier Versions keeps a long history: all of the last day, then one copy per hour for a week, per day for three months and per week after that, grouped by day in the dialog.
- Indenting or outdenting an item whose text wraps no longer makes the rows below jump for a frame.
- Development: the editor is split into themed modules (`ui/outline_*.py`); UI tests press real keys through GTK's Broadway server (100 tests).

## 1.3.0 — 2026-11-07

- Find (Ctrl+F) and replace (Ctrl+H or Ctrl+R) across the chapter, table cells included: every match highlighted, “3 of 12”, Enter / Shift+Enter or Ctrl+G / Ctrl+Shift+G, Match Case and Whole Words (Cyrillic too). Replacing keeps bold/italic; Replace All is one undo step.
- Earlier Versions (menu): a copy of each chapter is kept when it's opened and every 10 minutes while editing (newest 20, in `~/.local/share/notterizmus/backups`); preview and restore, undoable. Copies follow renamed chapters.
- Search Commands (Ctrl+Shift+P): find any command by name or keyword, run it with Enter; each shows its key. Key-only editor actions run by replaying their key.
- Text size: Ctrl+= / Ctrl+- / Ctrl+0, Ctrl + scroll wheel, or the “− 100% +” row in the menu (60–250%, remembered); only the chapter text changes.

## 1.2.0 — 2026-11-06

- Chapter list on the left (F9): books from the notes folder with their chapters in order; click to open, click a book to fold it. Ctrl+PgUp / Ctrl+PgDn open the previous or next chapter. Drag its edge to resize it (remembered; double-click for the default). In a narrow window it slides over the text.
- Chapter Properties (F2): rename a chapter, change its number (a number another chapter has is swapped) or move it to another book. F2 on a book renames it, folder and stored name.
- Reorder chapters by dragging them in the list or with Alt+↑ / Alt+↓; the book's existing numbers are handed out in the new order. Delete moves a chapter to the Trash, with Undo.
- Getting Started (F1): a fresh practice chapter that explains each control. F1 used to open About, which is now in the menu only.
- Chapters saved by a newer version open safely: unknown block types are shown read-only and left out of Copy for TopCoding, and unknown blocks and fields are saved back unchanged.
- Fix: no more GTK size warnings for table cells; the Hunspell `.aff` file is closed after reading.
- Development: UI tests that run off-screen (`scripts/ui-tests.sh`, on Weston or Broadway).

## 1.1.0 — 2026-11-05

- Ctrl+Space: spelling fixes and word completion (chapter, book, dictionary). Item type cycling moved to Ctrl+Shift+Space.
- Number hotkeys (1–9, 0) in the Alt+Insert, item and Ctrl+Space popups.
- Fix: the view now follows the cursor; Enter at the bottom of a full window no longer hides it.
- Notes stay in the real Documents folder when running as a snap.
- Snap recipe added (`snap/snapcraft.yaml`); not yet published.
- The About dialog takes its release notes from the AppStream metadata.

## 1.0.0 — 2026-11-04

First release. See [FEATURES.md](FEATURES.md) for the full feature list.

Packaged for Ubuntu and distributed through `ppa:simeonandreev/ppa-library`;
licensed GPL-3.0-or-later.
