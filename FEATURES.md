# Notterizmus 1.15 — Features

A GNOME desktop outline editor for book chapter notes, made to paste cleanly into
TopCoding (`app.topcoding.bg/assignments`).

## Outline and formatting
- Numbered items generated automatically: `Ⅰ)`, `Ⅰ.1)`, `Ⅰ.1.a)`, `Ⅰ.1.a.ⅰ)`, using single-character Unicode Roman numerals.
- Tree connectors (`├ └ │`), with spacer lines drawn automatically.
- Bullets: `•` note, `+` pro, `-` con, `!` important, `?` question. Bullets nest by indentation.
- Typing triggers at the start of an item: `# ` numbered, `* ` bullet, `+ ` pro, `- ` con, `! ` important, `? ` question. Ctrl+Shift+Space cycles the type. A top-level item can be numbered or a bullet.
- Bold and italic (Ctrl+B / Ctrl+I), on a selection or for text you are about to type.
- Tables with row and column controls, an optional header row, and Tab to move between cells.
- Drawings (Ctrl+D, the menu, Alt+Insert or Search Commands): [Excalidraw](https://excalidraw.com) opens inside the app, offline. **Done** puts the drawing under the item as a picture; **Edit Drawing** or a double-click opens it again. **Copy** above a drawing (or a click on it and Ctrl+C) copies that drawing alone, for TopCoding or another chapter. Adding, changing and deleting a drawing are undo steps. The drawing itself (not the picture) is saved in the chapter file.
- Configurable rules in `~/.config/notterizmus/rules.toml`:
  - numbering format per level
  - connector characters and spacing
  - spacer and blank lines
  - your own bullet markers

## Learning the controls
- **Search Commands** (Ctrl+Shift+P, or the menu): type a few letters of any command, in any order (“move up”, “rename”, “table”), and run it with Enter. Each result shows its key. Commands that are keys in the editor (indent, move item, Ctrl+Space…) do exactly what the key does.
- **Getting Started** (F1, the menu, or the start page) opens a practice chapter that explains each control as an outline, with exercises to try in place. Each time you open it, it starts fresh; it's kept apart from your notes.

## Editing
- Enter adds an item. Tab / Shift+Tab indent and outdent. Alt+↑/↓ moves an item.
- Enter on an empty bullet under `Ⅰ.1.a)` turns it into `Ⅰ.1.b)`. Ctrl+Enter adds the next numbered item at the current level.
- Alt+Insert opens an "add" menu that previews the labels new items will get: next, sub-level, parent-level, bullets, table, drawing.
- The Alt+Insert, item-prefix and Ctrl+Space popups number their first ten choices 1–9, 0; pressing the digit (top row or keypad) picks it.
- Clicking an item's prefix opens a menu to change its type, add items next to it, or delete it.
- Right-click menu: spelling suggestions, formatting, item type, add, selection, plain paste, undo/redo.
- Find (Ctrl+F) and replace (Ctrl+H or Ctrl+R) across the chapter, table cells included: every match highlighted, “3 of 12”, Enter / Shift+Enter (or Ctrl+G / Ctrl+Shift+G) for the next and previous match, Match Case and Whole Words (Cyrillic too). Replacing keeps the bold or italic of the replaced text; Replace All is one undo step. Esc closes the bar from anywhere in it (leaving the cursor on the match) or from the text (leaving the cursor where it is).
- Undo/redo across the whole chapter, covering text and structure. Each step is one word, one run of deletions, or one structural change.
- Alt+W / Alt+Shift+W expands and shrinks the selection: word → item text → item → section → everything.
- Ctrl+A selects all items. Shift+↑/↓ at the first or last line, or Shift+click, extends an item selection.
- Dragging the mouse from one item to another selects whole items (within one item it selects text). Past the top or bottom of the window the outline scrolls and the selection keeps growing.
- Selected items can be copied, cut, deleted, indented or formatted together. Only the selected items are affected: delete or cut a numbered item without the items under it, and they move up into its place.
- Multiple cursors: tap Ctrl twice, keep it held, then press ↑/↓. Typing, Backspace, Delete and cursor keys apply at every cursor.
- The editor's Ctrl and Alt shortcuts (Ctrl+A, Ctrl+B, Ctrl+Z and the rest) work on non-Latin keyboard layouts too, such as Bulgarian.

## Clipboard
- **Copy for TopCoding** (Ctrl+Shift+C) copies HTML that TopCoding's editor keeps as-is: spacing, bold, italic and real tables, with plain text as a fallback. A chapter with drawings is also offered in the editor's own clipboard format, which carries them as Excalidraw scenes (`[Drawing]` in the plain text).
- Ctrl+V works out the outline structure when pasting:
  - from the app's own output
  - from TopCoding's HTML; a copy there that has a drawing is read from the editor's own clipboard format instead, so the drawings arrive too (Chrome and Firefox)
  - from hand-written notes (`Ⅱ.1)`, `II.1)`, `2.1)`, bullets)

  Pasted items are renumbered to fit where they land.
- Text with no outline markers, such as paragraphs from a PDF, goes into the current item as one paragraph. Words hyphenated across lines are re-joined. A notification offers **One Item per Paragraph**.
- A table copied on its own (from a web page, say), or together with such text, is added after the current item. So is a drawing copied by itself in TopCoding.
- Ctrl+Shift+V pastes as plain text, joined into the current item.
- Items copied inside the app paste back with their exact structure.

## Spelling
- Uses Enchant/Hunspell, the engine GNOME apps use.
- A language button in the header bar. The language is remembered per chapter, and new chapters pick theirs from their text.
- Mixed alphabets: Latin words are checked with an English dictionary and Cyrillic words with a Bulgarian one.
- Suggestions, "Add to Dictionary" (your personal Enchant word list) and "Ignore", from the right-click menu or Ctrl+Space.
- Assessment answers are checked too, in the language of the assessment's chapter, with the same right-click menu and Ctrl+Space. A word added or ignored in the notes or in an answer passes in both.

## Word completion
- Ctrl+Space completes the word at the cursor: words from the open chapter first, then from the book's other chapters, then from the spelling dictionary (English or Bulgarian by alphabet).
- Typing continues into the text and narrows the list; Enter or Tab picks, Space or Esc closes. Works in table cells too, and in the answers to assessments and tests: there, words from the prompts, your answers and the linked chapters come first, never a hidden sample answer or key.
- Completions keep your capitalisation and only appear when they add at least two letters.

## Practicing assessments
- The Tests and Assessments window opens from menu → **Tests and Assessments…** or Ctrl+Shift+T, at the open chapter's assessment if it has one, else at the list. The list shows assessments and tests together, grouped by book, each with an icon of its kind.
- Import a TopCoding assessment report from its downloaded `.txt` (menu → **Import Test or Report…**, the button at the end of a chapter in the chapter list or its right-click menu, or by dropping the file on the Tests and Assessments window). The app tells a test from a report by its content, not its name. Graded and ungraded downloads both work; a file that isn't a whole report is refused with the line and question at fault, and nothing is imported.
- Each report goes with a chapter: the app suggests the one whose title matches (case, punctuation and small typos aside) and you confirm it; imported from a chapter's button or menu, it goes with that chapter without asking. The chapter's button then opens it. It follows the chapter when it's renamed, renumbered or moved.
- The practice page: the questions in a list showing which you've drafted and revealed (and, under each prompt, how many words you wrote in your last finished attempt, or that you left it blank, with its practice score in its color once that attempt is rated: "Last time: 0.85 · 24 words"), a blank editor for each answer with live word and character counts, and progress for the attempt. **Reveal** shows your original answer with its score, the sample answer and the feedback; **Load My Original Answer** puts your answer in the editor, asking first if there's text, and Ctrl+Z takes it back. The answers are spell-checked in the chapter's language, with suggestions on right-click. Ctrl+PgUp / Ctrl+PgDn go between questions; F9 shows or hides the list, and its edge drags to make it wider (back to the default each time you open an assessment).
- Revealed scores show in the question list and on the revealed answer in TopCoding's colors: green from 0.8, amber from 0.5, red below, which includes an unanswered question (it scores 0); an ungraded one has none. The original score at the top is colored by its percentage, as on TopCoding: green from 80%, amber from 65%, red below. The score is always written as well, and the colors are readable in light and dark. The color button in the header bar turns them off until the window opens again.
- In a graded assessment, the eye button on a question in the list shows or hides its original score there, without revealing the rest or counting as revealed; the eye button in the header bar shows or hides them all. Shown scores have the same colors, and start hidden each time an assessment opens.
- Answers are saved as you type (800 ms after you stop), in the background; **Reveal** saves at once, and an answer changed after its Reveal is marked "changed after Reveal". **Finish Attempt** keeps the attempt and starts a blank one; **Earlier Attempts** shows each attempt's answer, read-only, beside the sample answer if you like, with its practice score and feedback once rated.
- **Practice Scores…** in the practice page's menu lists your finished attempts, newest first: when, how many questions you answered, and the attempt score in a final result's colors (green from 80%, amber from 65%), or "not rated". An attempt score adds up the answered questions, out of 1 each, leaving out answers changed after their Reveal. Each attempt opens its results: each practised question's practice score beside its original score, your answer and the feedback, the questions not practised, and what to learn. The list's row shows "practice 77.5%" from the last rated attempt. Its expand button widens it to nearly the window's width, and is remembered.
- **Rate with Claude…** (an attempt's menu in Practice Scores, or **Rate** on Finish Attempt's message) has Claude Code rate the attempt with the app's own copy of the rater skill, after saying what it sends, as which account, and that it counts toward your Claude plan. A practice attempt is rated twice and the mean of the two kept, so scores stay steady; the run shows "Rating with Claude 1 of 2… 1:12" with **Cancel**, the rest of the app works meanwhile, and closing the window doesn't stop it (quitting asks). Its results are checked as an import's are and stored, and a message gives the score with **Show**. Claude Code not installed, not signed in, too old, a usage limit or an expired sign-in are said in words; results that don't fit are kept for you to look at. One run at a time; not in the snap or a Flatpak. The rules file's `[rater]` section names the command, the model and the time a run may take (10 minutes). An attempt not rated yet has a **Rate** button. When a rating fails, **Try Again** asks once more, and **Open Terminal** types the command that signs Claude Code in, or updates it, for you to run.
- Without Claude Code, **Export Answers…** and **Copy Answers** in an attempt's menu give Claude the attempt as an answers file, without your original answers or scores, and the results it returns import as a test's do.
- Importing the same report again (same title and completion time) asks: **Skip**, or **Replace**, which keeps your drafts and attempts, so the graded download can follow an ungraded one.
- The trash button on an assessment in the list moves it, with its drafts and attempts, to the Trash, and **Undo** on the message brings it back; a folder that can't be read has one too.
- Everything is kept in a hidden `.assessments` folder in your notes folder, written in one step so a crash can't leave a half-written file; a draft changed on two computers (through a sync tool) is merged question by question: each question takes the answer of the computer that changed it, and one changed on both takes the newer edit, with the other kept in **Earlier Attempts**. The open page shows the merged answers, and Ctrl+Z takes one back.

## Practice tests
- The **notterizmus-test-generator** skill, in the `notterizmus-tests` Claude plugin, writes a timed practice test from your chapters, a topic, attached text, or your weak spots, and checks it with the app's own reader.
- A chapter's right-click menu in the chapter list has **Tests for This Chapter…**, which opens the test linked to it that was imported last (else the list, saying none is), and **Import Test for This Chapter…**, whose link dialog then offers that chapter. Both are in Search Commands too, for the open chapter.
- Import it like a report: menu → **Import Test or Report…**, a drop on the Tests and Assessments window, or **Paste Test or Results** in that window's menu for a test copied from a chat. A file with a mistake is refused with the line and question at fault; an attempt's answers file is explained, not imported.
- After importing, the app asks which book and which of its chapters the test goes with, offering the ones the test's `Book:` and `Chapters:` name; **Skip** leaves it unlinked. **Link to Book and Chapters…** in the test's menu changes the link later. It follows its chapters and its book when they're renamed, renumbered or moved; a test whose book is gone is listed under "Not attached" with the book's old name.
- The test page shows what the test is without its questions: the book and chapters, the questions by kind with their points, the target time and when the clock turns yellow, how choice questions are scored, in words, and the instructions.
- Importing the same file again opens the test. A changed version of it (the same Test ID) asks **Replace** or **Cancel**: Replace keeps the link and the earlier version; it waits while an attempt is in progress.
- The trash button on a test in the list moves it to the Trash, with **Undo**. Tests are kept in their own hidden `.custom-tests` folder in your notes folder, so an older version of the app never mistakes one for an assessment.
- The default scoring of choice questions is the `[tests]` section's `choice_scoring` in the formatting rules; a test can set its own. An attempt keeps the rule it started with.
- **Start Attempt** starts a real exam clock: it runs from Start to Finish whether the window is open, the app is running or the computer is asleep, with no pause. The header bar shows `12:34 left`, then `+1:40 over`, green, then yellow (from the test's `Yellow from`, else 80% of the target), then red past the target; its tooltip says the same in words. A message says when it turns yellow and when time's up, waiting until the window is in front.
- The attempt page has the question list beside the question, as for assessments (F9, Ctrl+PgUp / Ctrl+PgDn). a/b/c/d questions have radio buttons and **Clear Choice**, multiple-choice ones check buttons, open ones the spell-checked answer editor with word counts; each shows its points and suggested time, and a line says what a wrong choice costs. The keys a–j (and 1–9, 0) pick an option, or tick and untick one, while you aren't typing an answer. Nothing of the key shows.
- Answers and the time on each question are saved as you go, as an assessment's draft is, and merged question by question when a draft was changed on two computers (the earlier start wins). Opening a test with an attempt in progress goes straight back into it, with the clock at the real time; its row in the list says how much time is left.
- **Finish Attempt** asks first when questions have no answer, then scores the choice questions and opens the review: each option marked right, wrong or missed, the explanation and the score; for open questions, your answer, the sample answer and key points ("not rated yet"); the time spent in its bracket's color; and each question's time beside its suggested time, marked when it took over 1.5 times as long.
- The test page lists the attempts, newest first, with their time and choice score; each opens its review and has a trash button with **Undo**. While an attempt is in progress, the reviews wait. **Discard Attempt** in the menu moves the attempt in progress to the Trash, with **Undo**.
- **Rate with Claude…** in the review's menu rates an attempt with open questions, as for practice but once.
- **Export Answers…** (the review's menu, or the save button on an attempt's row) saves a finished attempt as an answers file, `<Title> - answers <YYYY-MM-DD HHMM>.txt`, in the folder you used last; **Copy Answers** puts the same text on the clipboard for a chat. The file holds the questions, your answers, the key, the choice scores and the times, for Claude to rate the open questions. Not while another attempt is in progress.
- **Results** from the rater skill import the same way (Import…, a drop or **Paste Test or Results**). The app finds their test and attempt, checks them against it (every question once, each open score from 0 to its points, each choice score the app's own, the totals), and refuses results that don't fit, naming the question; then it says the total, "7.1 / 12 (59.2%) for your attempt of 8 Dec, 15:02", before keeping them. Results for an attempt rated already ask **Replace**, which keeps the earlier ones. The review then shows the total, each question's score in TopCoding's colors, the feedback and what to learn; the test page shows each attempt's total, and the list the last one. **Remove Results** in the review's menu moves them to the Trash, with **Undo**.

## Files and desktop
- One autosaved `.notz` file (JSON) per book and chapter, under `Notterizmus/<Book>/` in your Documents folder (localized, e.g. `~/Документи`).
- If the chapter can't be saved when the window closes (a read-only folder, a full disk), the window stays open: your edits are written to the app's data folder and you choose **Retry**, **Save a Copy…** or **Quit Without Saving**.
- A chapter that can't be saved shows a banner with the reason and **Retry**, and a "•" before its title; the app retries by itself. Opening another chapter meanwhile writes your edits to the same data folder and says where.
- Autosave runs 800 ms after you stop typing, and at least every 5 seconds while you don't. The chapter is also saved when you log out or shut down, and when the app is stopped by a signal.
- Chapter Properties (F2): rename a chapter, change its number (a number another chapter has is swapped with it) or move it to another book. On a book in the list, F2 renames the book: its folder and the name stored in its chapters.
- Reorder chapters by dragging them in the list or with Alt+↑ / Alt+↓. Chapter numbers are the book's own, so reordering hands out the existing numbers in the new order (1, 2, 5 stay 1, 2, 5). Delete moves a chapter to the Trash, its earlier versions with it, with Undo.
- The chapter list on the left (F9) shows every book in the notes folder with its chapters in order; click a chapter to open it, click a book to fold it. Ctrl+PgUp / Ctrl+PgDn open the previous or next chapter of the book. Drag the edge between the list and the text to resize it (the width is remembered; double-click the edge for the default). In a window too narrow for the list and the text side by side, the list slides over the text.
- The window opens at the size it had when it was closed, maximized if it was.
- Earlier Versions (menu): a copy of each chapter is kept when you open it and every 10 minutes while you edit, outside your notes folder. Older copies are thinned, not dropped: all from the last day, then one per hour for a week, one per day for three months and one per week after that. The dialog groups them by day and previews each one; Restore puts it in the editor, and Ctrl+Z takes it back. Copies follow a chapter when it's renamed or moved, and go to the Trash with it when it's deleted (Undo brings them back too). **Delete Versions…** in the dialog moves all of a chapter's copies to the Trash, after asking.
- If another program changes the open chapter's file (a sync tool, a second machine), the app asks before saving over it: Reload takes that version, and Ctrl+Z brings yours back; Keep Mine saves yours. The other version stays in Earlier Versions either way; if Earlier Versions can't be written, nothing is overwritten and yours is saved beside the chapter as `NN Title (conflict YYYY-MM-DD).notz`.
- The last chapter you had open reopens on start.
- Chapters saved by a newer version open safely: block types this version doesn't know are shown as a read-only note, kept unchanged in the file, and left out of Copy for TopCoding.
- Text size: Ctrl+= / Ctrl+- / Ctrl+0, Ctrl + scroll wheel, or the “− 100% +” row at the top of the menu (60–250%, remembered). Only the chapter's text changes size; the rest of the window doesn't.
- Line numbers on the left (Ctrl+Shift+L shows or hides them). They count the lines the chapter would take printed on A4: spacer and blank lines have numbers, and an item long enough to wrap on paper takes one per printed line, so the next item's number skips. The window's width and the text size don't change them. The cursor's line stands out; click a number to go there, drag down the numbers to select items, or press Ctrl+L and type a number.
- Page breaks (menu → **Show Page Breaks**): a dashed line where each A4 page would begin, “page 2 · inside the item” when it begins inside one, and the page count in the window's subtitle (“Book · page 3 of ≈ 6.4”, or “≈ 6.4 pages” with the breaks hidden). It's an estimate of Copy for TopCoding's text printed from the browser (Roboto 11 pt, 2 cm margins); `[pages]` in the formatting rules changes the page, the margins and the font size. Both are shown until you turn them off, and remembered.
- Native GTK 4 / libadwaita app: dark and light themes, keyboard shortcuts dialog (Ctrl+?), the main menu on F10, About dialog in the menu.
- `install.sh` adds the app and its icon to the GNOME app grid. No root needed.

## Planned
- Confirming real pastes of drawings in both directions: a chapter with a drawing from the app into TopCoding in Chrome, and a copy from TopCoding back into the app (see README → Known limits).
- Everything else planned is in [ROADMAP.md](ROADMAP.md).
