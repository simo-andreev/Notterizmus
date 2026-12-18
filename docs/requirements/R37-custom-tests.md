# R37 — Custom tests

Requirements and development plan, written 2026-12-08. Status: **agreed** 2026-12-09:
the decisions, the defaults, the [file formats](../formats/custom-tests.md) and R37's
place in PLAN.md ([Agreed answers](#agreed-answers)). Phase 0 is done, with the golden
files in `tests/fixtures/custom_tests/`, and phase 1 (2026-12-09): the formats in
`notterizmus/custom_test_txt.py`, and its checker. Phase 2's generator skill is built
(2026-12-09) and waits for you: installing it in both places, and your review of a test
made from one of your chapters. Phase 3 (2026-12-09): tests import, link to a book and
its chapters, are listed in the window now named Tests and Assessments, and keep their
links through renames. Phase 4 (2026-12-09): taking a test against the clock, the review,
redo, discarding and resuming. Phase 5's export and copy are done (2026-12-09); the
1.13.0 release waits for your checks on the desktop. Roadmap entry:
[ROADMAP.md → R37](../../ROADMAP.md#practicing-assessments).

## Summary

A custom test is a practice test that Claude writes for you and that you take in
Notterizmus against a clock. It mixes three kinds of question:
- open questions;
- a/b/c/d questions, with one right option;
- multiple-choice questions, with one or more right options.

1. **Generate.** A Claude skill, *notterizmus-test-generator*, writes the test as a
   `.txt` file. It can work from your chapter notes, a topic or book chapter, attached
   sources, or your weak spots in earlier results. The file holds the questions, their
   answer key, and a target time with green, yellow and red brackets.
2. **Import.** Notterizmus reads the file and asks whether to link the test to a book,
   and to one or more of its chapters. Both are optional.
3. **Take it.** Start Attempt starts a real-time clock: green while there is time,
   yellow when little is left, red in overtime. Finish Attempt scores the choice
   questions at once and shows the key. Start Attempt again to redo the test; every
   attempt is kept.
4. **Export** the finished attempt as an answers file.
5. **Rate.** A second skill, *notterizmus-test-rater*, rates the open questions against
   the key. It writes a results file: a score and feedback for every question, and what
   to learn.
6. **Import the results**, if you want. They're stored with the attempt and shown beside
   it.

```
notterizmus-test-generator ──test.txt──▶ Notterizmus: import, link, take against the clock, finish
                                              │                                  ▲
                                         answers.txt                     results.txt (if you want)
                                              ▼                                  │
                                    notterizmus-test-rater ──────────────────────┘
```

## Why

- R35 practises TopCoding's own assessments only: about one per chapter, open questions
  only, and always the same ones. Custom tests cover any chapter, or several, as often as
  you like. They add quick choice questions beside open ones, and each new test brings
  new questions.
- The clock trains for TopCoding's timed assessments.
- The rater grades the way TopCoding's grader does: a language model with a calibrated
  rubric, as your topcoding-assessment-rater skill already does. So a custom test's score
  predicts a real one, and the app keeps every attempt's score.

## Terms

- **Test**: a set of questions with their key, imported from a test file.
- **Choice question**: `single` (a/b/c/d: one right option) or `multiple` (one or more
  right options).
- **Open question**: answered in your own words, and scored by the rater.
- **Key**: the right options and their explanations, and the sample answers and key
  points of open questions.
- **Attempt**: one go at a test, from Start Attempt to Finish Attempt. It is *in
  progress* until it is finished, and *rated* once its results are imported.
- **Clock**: the attempt's timer. Its **brackets** are green (before `Yellow from`),
  yellow (until `Target time`) and red (overtime).
- **Answers file**, **results file**: the files an attempt goes out and comes back in
  ([formats](../formats/custom-tests.md)).
- **Link**: the book and chapters a test belongs to. Either may be left empty.
- **Generator**, **rater**: the two Claude skills.

## Decisions

| # | Decision | Why |
|---|---|---|
| D1 | **One window for tests and assessments, renamed Tests and Assessments** (2026-12-09). Tests are listed and taken there, beside TopCoding's reports, grouped by book. Its menu entry and Ctrl+Shift+T follow the new name. | Practising either is the same activity. The window already has the list, importing, drafts, spell checking, the worker thread and safe closing (R35). The new name says that tests are there too. |
| D2 | **The test file carries its key** (answer 1): the right options and their explanations, and the sample answers and key points of open questions. The app hides the key during an attempt and shows it once the attempt is finished. | One self-contained file per test, and the rater scores against the same reference every time. Anyone who opens the file in a text editor can see the key; that is accepted. |
| D3 | **The app scores the choice questions** (answer 1) when an attempt is finished, by the [scoring rule](../formats/custom-tests.md#scoring) agreed on 2026-12-09: each right option you pick or tick earns 2, each wrong one costs 1, an option left alone counts nothing, and a question's share is that sum over 2 per right option. a/b/c/d questions are scored the same way, so a wrong pick costs half the question's points, and a question can go below 0, down to minus its points. The rater scores the open questions and returns full results, whose choice scores must equal the app's. | Instant, exact feedback, and a test of choice questions only needs no rater. Wrong picks cost points, so a blind guess among four options loses on average. The rule is written once, in the format module, and the rater's script runs the same code. |
| D4 | **A real exam clock** (answer 2). It starts at Start Attempt and runs in real time until Finish Attempt, whether or not the window is open, the app is running or the computer is asleep. There is no pause. The target time and the yellow bracket come from the test file. Overtime keeps counting, and nothing stops you. | It trains for TopCoding's timed assessments. The time spent is simply finish minus start, which survives crashes, restarts and a second computer. |
| D5 | **Questions are hidden until Start.** Before you start, the test page shows what the test is (questions by kind, points, target time, chapters, instructions) but not the questions. While an attempt is in progress, the reviews and exports of earlier attempts, which show the key, wait until it is finished or discarded (agreed 2026-12-09). | With a real clock, a look before starting, or at an earlier review, would be time off the clock. |
| D6 | **One plugin in this repository holds both skills** (answer 3). It installs in the Claude app, as your topcoding-assessment-rater did, and in Claude Code. Each skill carries a copy of the format spec, and a copy of the app's own format module as its checker; a unit test keeps the copies identical. | The formats, the app's reader and the skills change together, in one commit. With the checker, a file the skills hand you always imports. |
| D7 | **The generator works from any mix of four sources** (answer 4): your chapter notes, a topic or book chapter by name, attached source text, and your weak spots (earlier results and graded TopCoding reports). | |
| D8 | **Three text formats with one skeleton**, in the style of TopCoding's report: a title underlined with `=`, `Question N` underlined with `-`, and `Name: value` lines. Labels are English whatever the test's language. The app tells a file's kind by its `Format:` line, never by its name. | Readable and editable by hand, written reliably by Claude with the checker, and read with the same techniques as `assessment_txt.py`. |
| D9 | **Tests have a hidden folder of their own**, `<notes folder>/.custom-tests/`, next to `.assessments/` (agreed 2026-12-09). | An older version of the app, for example on another computer through a sync tool, never lists a test as an assessment it can't read. |
| D10 | **The app never opens a network connection.** Files go between the app and the skills by your hand: save and import, or copy and paste. Since R38 (agreed 2026-12-18), the app may also start Claude Code to rate an attempt, with your OK each time. | As with TopCoding (R35) and the rest of the app. With R38 the app still has no network code: Claude Code makes the requests, under your sign-in. |
| D11 | **Importing results is your choice, and whole or nothing.** A results file is checked against the attempt it names, and any mismatch refuses it, naming the question. | Stored scores always fit their attempt. |
| D12 | **The scoring rule is a setting** (2026-12-09): what a right and a wrong option count, and how low a question can go. A test file can set it (`Choice scoring`); otherwise the app's default applies, from the rules file's new `[tests]` section, as it stands when an attempt starts. Each answers file states the rule its scores came from, so a changed default never changes an attempt's scores. | The rule can be adjusted later without a new version of the app or of the formats, and old scores stay comparable. |
| D13 | **The generator sizes each test from your time and the material** (2026-12-09). It asks for an approximate time every time, unless the request gives one, then chooses how many questions, and which kinds, by what the material calls for: 75 s per a/b/c/d question, 2 min per multiple-choice question, and 5 or 10 min per short or long open question. Each question carries its time as `Suggested time`, and its points follow it: 1, 2, 4 or 8. | The time you have decides the length; the subject decides the mix. Points that follow the time make every minute weigh the same. |

## Requirements

### Formats (F)

- **F1** The three kinds are specified in [docs/formats/custom-tests.md](../formats/custom-tests.md).
  Reading and writing them is one module, `notterizmus/custom_test_txt.py`: free of GTK,
  standard library only, and importing nothing from the package, because it is copied
  into the skills. It also runs as the checker: `python3 -m notterizmus.custom_test_txt
  check FILE`, or `python3 ntest.py check FILE` in the skills.
- **F2** Reading is whole or nothing. Errors raise `TestFileError(reason, line, question)`,
  like `assessment_txt.ReportError`, with the line, question and words that
  `tests/fixtures/custom_tests/invalid/expected.json` gives for each rule. The format
  doc's [Errors](../formats/custom-tests.md#errors) says which error comes first.
- **F3** Writing is canonical: parts in the documented order, rules of 60 characters, and
  escaping. It round-trips: parsing what was written gives back the same data, and a file
  the app wrote is written again byte for byte.
- **F4** Unknown `Name: value` fields, in the header and in a question's leading fields,
  are kept and written back, and copied into answers files, as `Node.extra` does for
  chapters.
- **F5** The scoring rule (D3) and its settings (D12) live in this module. The app uses
  it at Finish Attempt, `ntest.py` in `score` and `template`, and the results check
  (`--against`, and Import). Scores can be negative, and are rounded with halves away
  from zero.
- **F6** The golden files in `tests/fixtures/custom_tests/` are the contract between the
  app and the skills. They are the format doc's three examples written out in full, a
  small valid test, answers and results, and one invalid file per rule with the error it
  must raise ([their README](../../tests/fixtures/custom_tests/README.md)).
- **F7** The app's default rule is `choice_scoring` in a new `[tests]` section of the
  rules file (`rules.toml`, opened by Edit Formatting Rules), in the same words as the
  field: `"right 2, wrong -1, floor -1"`. `Rules.load` checks it like the other sections
  (`rules._problem`), and `rules.example.toml` shows it. An attempt takes its rule when it
  starts: the test's `Choice scoring`, or else the default at that moment. It keeps that
  rule, so a changed default changes neither a finished attempt nor one in progress.

### The skills (S)

- **S1** The plugin lives in `claude/notterizmus-tests/`: `.claude-plugin/plugin.json`
  and two skills, `skills/notterizmus-test-generator/` and
  `skills/notterizmus-test-rater/`. A marketplace file, `claude/.claude-plugin/marketplace.json`,
  lets Claude Code install it with `/plugin marketplace add ./claude`.
- **S2** Each skill has its `SKILL.md`, `references/format.md` (a copy of the format doc)
  and `scripts/ntest.py` (a copy of `custom_test_txt.py`). `scripts/build-plugin.sh`
  makes the copies and zips each skill into `dist/` for upload to the Claude app. The
  copies are committed, so the plugin works straight from the repository.
  `tests/test_plugin.py` fails if a copy differs, or if a `SKILL.md` lacks its name or
  description.
- **S3 Generator, sources** (D7):
  - **Notes.** In Claude Code, the skill finds the notes folder, `$(xdg-user-dir
    DOCUMENTS)/Notterizmus`, which is localized (`~/Документи` here), and reads the
    chapters there. In the Claude app, it reads attached `.notz` files, or text pasted
    from Copy for TopCoding. `scripts/notz_text.py` (standard library only) turns a
    `.notz` into an indented outline: numbered headings, bullets with their markers,
    tables row by row, the text in drawings. Kinds from a newer version are skipped. It
    never writes a chapter.
  - **A topic or book chapter by name.** Claude's own knowledge. The skill says so in
    `Sources`, and asks for the book or edition when the name is ambiguous.
  - **Attached text**: book excerpts, articles, PDFs.
  - **Weak spots.** It reads results files together with their answers files and finds
    the topics and questions scored under 80%. Graded TopCoding reports work the same
    way. In Claude Code it can read `.custom-tests/*/` and `.assessments/*/` directly.
    The new questions test those topics from new angles, rather than rewording the same
    questions.
- **S4 Generator, size and time** (D13). It always asks for an approximate time, unless
  the request already gives one. Then it picks how many questions, and of which kinds,
  from the material and that time:
  - each kind has its time: 75 s per a/b/c/d question, 2 min per multiple-choice
    question, 5 min per short open question and 10 min per long one;
  - each question's time is written into the file as its `Suggested time`, and its
    points follow from it: 1 for a/b/c/d, 2 for multiple choice, 4 for a short open
    question and 8 for a long one, so every minute weighs the same;
  - the questions' times add up to most of the time given (85–100%), leaving a little
    slack;
  - the material decides the mix: facts and definitions suit a/b/c/d questions, groups
    of related properties suit multiple choice, and mechanisms, reasoning and trade-offs
    suit open questions.

  `Target time` is the time given, rounded to 5 minutes, and `Yellow from` is 80% of it.
  It doesn't ask what it can work out: the difficulty is the source's, and the language
  is the notes' (`lang` in the `.notz`, or their text). It sets `Book` and `Chapters`
  from the notes, gives each question a `Topic` (and a `Chapter` when the test spans
  several), fills in `Sources`, `Created` and `Generator`, and takes a new `Test ID` from
  `ntest.py new-id`. It leaves `Choice scoring` out, so the app's default applies, unless
  you ask for another rule.
- **S5 Generator, question quality.**
  - An a/b/c/d question has exactly one defensible right option.
  - Wrong options are real misconceptions from the material.
  - No "all of the above" or "none of the above".
  - Options are of similar length and form.
  - The right letters are spread evenly (checked with `ntest.py stats`).
  - A multiple-choice question says "Select all that apply", without saying how many
    are right, and leaves at least one option wrong.
  - Every choice question has an explanation.
  - Every open question has a sample answer and 3–6 key points.
  - Questions cover the source's sections in proportion.
  - A test built from notes or attached text asks nothing those don't contain.
- **S6 Generator, handing over.** It runs `ntest.py check` and fixes the file until the
  check passes. Then it saves the file as `<Title> - test.txt`: in Claude Code, in
  `~/Downloads` unless told otherwise; in the Claude app, as a file to download. In the
  chat it sums the test up (questions by kind, points, target time, chapters), and never
  shows the questions or the key.
- **S7 Rater, steps.** It reads an answers file and:
  1. runs `check` on it;
  2. starts the results with `template`, which fills in the app's choice scores;
  3. scores each open question from 0 to its points, in steps of 5% of its points,
     against the sample answer and key points. It uses the bands and modifiers that
     topcoding-assessment-rater calibrated on real TopCoding grades: coverage of the key
     points drives the score, extra insight doesn't make up for a missing key point, and
     a factual error costs more than a gap;
  4. writes feedback for every question short of full marks: what was missing or wrong,
     in 1–3 sentences, and for a wrong choice, why the right option is right;
  5. writes a `Summary` of what to learn, grouped by theme in order of points lost. It
     covers time management when the bracket was red, a question took far longer than
     its `Suggested time`, or answers were thin;
  6. runs `finalize` for the total, then `check --against` the answers file.

  It never changes a choice question's score.
- **S8 Rater, output.** It saves the file as `<Title> - results <stamp>.txt`. In the
  chat it shows the same compact table as topcoding-assessment-rater: the total, then one
  line per question.
- **S9 Evals**, with the skill-creator skill:
  - **Generator.** Five prompts covering the four sources and both languages; every file
    passes `check`; you review one test made from a real chapter.
  - **Rater.** Three answers files from the fixtures. Results must pass `check --against`
    every time. The same answers rated twice may differ by at most 5% of a question's
    points. Calibration: your graded TopCoding reports, converted to answers files, are
    scored within 0.1 of TopCoding's per question on average.
    Since 2026-12-19 the reports are the 17 in `tests/fixtures/assessments`, and the
    grading matched is TopCoding's since December 2026 (R38's D14).

### Import, storage and links (I)

- **I1** There is one Import… for every kind of file: the Tests and Assessments window's
  button, a file dropped on that window, and the main menu (U1). It reads the file on
  `WORKER` and acts on its kind:
  - a test is imported (I2);
  - a results file goes to G1;
  - an answers file is explained: "This is an attempt's answers, for the rater skill";
  - a TopCoding report is imported as now (R35);
  - anything else is refused, with the reason.
- **I2** Importing a test is whole or nothing, staged in a hidden `.importing-…` folder
  and renamed into place, as for assessments. When a test with the same `Test ID` is
  already there:
  - an identical file opens that test;
  - a changed one asks **Replace** or **Cancel**. Replace keeps the attempts, each tied
    to the version of the test it was taken on, and keeps the old `test.txt` in
    `versions/`. Replace is refused while an attempt is in progress.
- **I3** After an import, a dialog asks: *Link this test to a book?*
  - **Book**: none, or one of the books. The one whose name is most like the `Book:`
    field is selected, matched as `assessments.suggest` matches titles.
  - **Chapters**: once a book is chosen, its chapters as a list to tick. The chapters
    matching `Chapters:` are ticked.

  Both are optional, and **Skip** leaves the test unlinked. A test imported for a chapter
  (U2) opens the dialog with that chapter's book chosen and the chapter ticked.
- **I4** Storage: one folder per test, written as `assessments.py` writes (atomic files,
  staged imports, two-step finish, unknown fields kept):

  ```
  <notes folder>/.custom-tests/
    replication_and_partitioning_7f3c9a2e/
      test.txt          the imported file, byte for byte
      test.json         the test as read, its link, how and when it was imported, sha256 of test.txt
      draft.json        the attempt in progress: started, its scoring rule, answers, time per question
      attempts/2026-12-08T13-02-11Z.json    finished attempts, named by their Attempt ID
      results/2026-12-08T13-02-11Z.txt      imported results, byte for byte, named by their attempt
      results/2026-12-08T13-02-11Z.json     the same, as read
      versions/<sha256>.txt                 earlier versions of test.txt (I2)
  ```

- **I5** A link is a book and a list of chapters, each chapter an `assessments.Link`.
  The app's own renames, renumbers, moves and book renames are followed: `_after_move`
  also calls `custom_tests.follow_moves`. Other programs' changes are found again with
  `resolve`, as for assessments. A test whose book is gone is listed under "Not
  attached", with the book's old name.
- **I6** The list shows assessments and tests together, grouped by book; a test linked to
  no book goes under "Not attached". A test's row has:
  - an icon of its own and its title;
  - a subtitle: "Test · chapters 5, 6 · 4 questions · 15 min", then
    "· 3 attempts · last 59 %", or "· in progress, 3:12 left";
  - a trash button with Undo, as R35c.

  Activating a row opens the test page.
- **I7** **Link to Book and Chapters…**, in the test page's menu, changes the link later.
- **I8** **Paste Test or Results** (in the window's menu) reads a file's text from the
  clipboard, as Import reads a file, for text copied from a chat.

### Taking a test (A)

- **A1** The **test page** shows the title, the book and chapters, the questions by kind
  with their points, the target time and its brackets, how choice questions are scored
  (in words, from the rule's settings: "Wrong picks cost half what right ones earn, down
  to minus a question's points"), and the instructions. Below that
  comes **Start Attempt**, or **Resume Attempt** with the clock running. Then the
  attempts, newest first, each with when it started, the time spent in its bracket's
  color, the choice score, and the rated total or "not rated". Each attempt opens its
  review, and has Export Answers…, Import Results… and a trash button.

  ```
  ‹  Replication and Partitioning                                              ☰
     Designing Data-Intensive Applications · chapters 5, 6
     4 questions: 2 a/b/c/d, 1 multiple choice, 1 open · 12 points · 15 min, yellow from 12
     Wrong picks cost half what right ones earn, down to minus a question's points.
     Answer from memory. Questions 1 and 2 have one right option; …

     [ Start Attempt ]

     Attempts
     2   8 Dec 15:02   21:40 red      choices 1.5 / 4   7.1 / 12 (59.2 %)   ›
     1   6 Dec 18:30   13:20 yellow   choices 2 / 4     not rated           ›
  ```

- **A2** **Start Attempt** asks nothing. It writes the draft with the start time first
  (C1), then shows question 1.
- **A3** The attempt page uses the practice page's layout: the question list beside the
  question, F9, Ctrl+PgUp/Ctrl+PgDn, and the breakpoint for narrow windows. By kind:
  - **a/b/c/d**: radio buttons with each option's full text, and Clear Choice;
  - **multiple choice**: check buttons, under "Select all that apply";
  - **open**: the answer editor (`AnswerView`), with word and character counts. Spelling
    is checked in the test's `Language`, else its chapter's language, else its text's.

  Each question shows its kind, its points and its suggested time ("about 2 min"). The
  list marks the answered questions. While the focus isn't in an answer box, the keys
  a–j (and 1–9, 0) pick an option, or tick and untick it in a multiple-choice question.
  The options are ordinary radio and check buttons as well, so Tab, the arrow keys and
  Space work as in any GTK form. When wrong choices cost points, a line under each choice
  question says so.

  ```
  ‹  Replication and Partitioning          ⏱ 2:48 left · yellow   [Finish Attempt]  ☰
  ┌────────────────────────┬────────────────────────────────────────────────────────┐
  │ 1 ✓ A user updates…    │ Question 3 of 4 · multiple choice · 2 points            │
  │ 2 ✓ In single-leader…  │ About 2 min                                             │
  │ 3 ● Which statements…  │ Which statements about partitioning by hash of key are  │
  │ 4   In a leaderless…   │ true? Select all that apply.                            │
  │                        │ ☐ a) Range queries over the key stay efficient          │
  │                        │ ☑ b) It spreads load more evenly than partitioning by … │
  │                        │ ☐ c) A single very hot key can still overload one …     │
  │                        │ ☐ d) It only works with consistent hashing              │
  │                        │ A wrong tick costs half what a right one earns.         │
  │                        │ [‹ Previous]                                 [Next ›]   │
  └────────────────────────┴────────────────────────────────────────────────────────┘
  ```

- **A4** Drafts are saved as R35 saves them: 800 ms after a change, on `WORKER`, and
  flushed when the page or window closes. A draft changed on two computers is merged
  question by question (R35e), and the earlier start time wins.
- **A5** Nothing of the key shows during an attempt.
- **A6** **Finish Attempt** asks first when questions have no answer ("3 questions have
  no answer"). Then it stores the attempt with its finish time and choice scores, in two
  steps as `assessments.finish` does, and opens the attempt's review.
- **A7** The **review** shows, for each question, your answer and the key:
  - for choice questions, each option marked right, wrong or missed, with the
    explanation and the score;
  - for open questions, the sample answer and key points, with "not rated yet" or the
    rater's score and feedback (G5).

  A summary line at the top gives the time spent against the target, in its bracket's
  color, the choice score, and the total once rated. Each question shows the time it took
  beside its suggested time (C6). The review has **Export Answers…**, **Copy Answers**
  and **Import Results…**.
- **A8** **Redo**: Start Attempt again on the test page. Every attempt is kept until you
  trash it.
- **A9** **Discard Attempt**, in the test page's menu, moves the attempt in progress to
  the Trash, with Undo. It is for an attempt you forgot, now deep in overtime.

### The clock (C)

- **C1** Real time from Start to Finish (D4). `started` and `finished` are stored in
  UTC. The time spent is `finished − started`, and never negative: a clock set back
  counts as 0.
- **C2** The header bar shows `12:34 left` until the target, then `+1:40 over`, with
  hours past an hour (`1:02:03`). A test without a target counts up (`12:34`). The clock
  ticks on the second of `started`.
- **C3** The brackets come from the file: green before `Yellow from`, yellow until
  `Target time`, red after. Without `Yellow from`, yellow starts at 80% of the target.
  Color is never the only sign: the words "left" and "over" are there, and the tooltip and
  accessible description name the bracket ("12 minutes left, green"). Each color reaches
  4.5:1 contrast with its text in light and dark styles (as RV15).
- **C4** When the clock turns yellow, and again when it turns red, a message shows in the
  Tests and Assessments window: "3 minutes left", then "Time's up; the clock keeps
  counting". If the window isn't in front at that moment, the message waits until it is.
  There is no desktop notification and no sound.
- **C5** Opening a test with an attempt in progress goes straight back into it, with the
  clock showing the real time, also after a restart or on another computer.
- **C6** **Time per question**: how long each question was on screen in the attempt page,
  saved with the draft. It is exported as `Time on question`, and the sum as
  `Time on questions`. The review shows it beside the question's `Suggested time`, and
  marks a question that took over 1.5 times as long.
- **C7** The clock is a GTK-free model, `notterizmus/exam_clock.py`, that is given the
  time rather than reading it. UI tests give it a made-up time; they never wait for a real
  one (CR50).
- **C8** The list row of a test in progress shows its clock (I6).

### Exporting answers (E)

- **E1** **Export Answers…** is on the review and on each finished attempt on the test
  page. It opens a save dialog in the folder used last (kept in `state.json`), with the
  name `<Title> - answers <YYYY-MM-DD HHMM>.txt`, and writes the answers file (F3).
- **E2** **Copy Answers** puts the same text on the clipboard, for pasting into a chat.
- **E3** The written file passes the checker. A unit test checks that the writer
  reproduces the golden answers file byte for byte.
- **E4** Only finished attempts can be exported, and not while another attempt is in
  progress (D5).

### Results (G)

- **G1** Import… (or a drop, or Paste) of a results file finds the test by `Test ID` and
  the attempt by `Attempt ID`. If either is gone, it says which, and nothing is imported.
- **G2** The file is checked against the attempt (D11):
  - every question appears once;
  - each open question's `Score` is between 0 and its points;
  - each choice question's score equals the app's, negative ones included;
  - the totals add up.
- **G3** Before storing anything, it shows what it found, for example "7.1 / 12 (59.2 %)
  for your attempt of 8 Dec, 15:02", with **Import** and **Cancel**.
- **G4** The results are stored as `results/<attempt>.txt`, byte for byte, and `.json`.
  A second results file for the same attempt asks **Replace** or **Cancel**; Replace keeps
  the earlier one in `results/earlier/`.
- **G5** The results show:
  - in the review: the scores, the feedback and the summary;
  - on the test page: each attempt's total, in TopCoding's colors
    (`assessments.result_category` and `final_category`);
  - in the list row: the last rated total.
- **G6** **Remove Results** moves them to the Trash, with Undo, and the attempt is "not
  rated" again.

### Main window and docs (U)

- **U1** The window's new name (D1), everywhere: its title; the main menu's
  **Assessments…**, which becomes **Tests and Assessments…** (still Ctrl+Shift+T);
  **Import Assessment Report…**, which becomes **Import Test or Report…**; Search
  Commands, the Shortcuts dialog's section, and the docs. It comes in phase 3, when tests
  first appear in the window.
- **U2** A chapter's right-click menu in the chapter list gets:
  - **Tests for This Chapter…**: the newest test linked to it, else the list;
  - **Import Test for This Chapter…**.

  The chapter row's button stays the assessment's.
- **U3** Search Commands and `commands.COMMANDS` get the new commands. There is no new
  app-wide key; the option keys of A3 work only inside the attempt page and are
  documented with it.
- **U4** The docs change in the phase that changes the behaviour, as the project's rule
  says: the Getting Started chapter (`guide.py`, a short section on tests), README.md
  (use, files table, modules table), FEATURES.md, the Shortcuts dialog, CHANGELOG.md's
  Unreleased, the metainfo, and PROJECT_CONTEXT.md (the GTK-free modules, and the storage
  facts).

### Non-functional (N)

- **N1** No new dependencies.
- **N2** These modules are free of GTK and unit-tested: `custom_test_txt.py`,
  `custom_tests.py` (storage, as `assessments.py`) and `exam_clock.py`. The UI reuses
  R35's parts. `AnswerView` and `DraftBuffer` first move out of `assessment_page.py` to a
  module both use, with no change in behaviour.
- **N3** Files are read and written only on `WORKER`. Data safety is as in R35: a crash
  loses at most the last second of typing, and the clock loses nothing.
- **N4** Pages let go of their widgets when they close (R29). `tests/ui/test_freeing.py`
  covers the test page, the attempt page and the review.
- **N5** A 200-question test opens in under 0.3 s. A clock tick costs under 1 ms and
  changes nothing but its label.
- **N6** Accessibility: options are real radio and check buttons, named by their text;
  the clock is described as in C3.

## Phases

| Phase | What | Needs | Size | Release |
|---|---|---|---|---|
| 0 | Agree: this document, the formats, the golden files | — | S | — |
| 1 | The formats in code, and the checker | 0 | M | — |
| 2 | The generator skill | 1 | M | plugin 0.1 |
| 3 | Import, storage, links, the list, the new name | 1 | M | 1.13.0 |
| 4 | Taking a test: the clock, Finish, the review, redo | 3 | L | 1.13.0 |
| 5 | Exporting answers | 4 | S | 1.13.0 |
| 6 | The rater skill | 1 | M | plugin 0.2 |
| 7 | Importing results | 4, 6 | M | 1.14.0 |
| 8 | The chapter list, commands and polish | 3–7 | S | 1.14.0 |

Phases 1 and 2 are the first step you asked for: tests you can generate and check before
the app can import them. After phase 1, the skills (2, 6) and the app (3–5) don't depend
on each other and can be built side by side. Every phase follows PLAN.md's
[rules](../../PLAN.md#rules): test first, both suites pass, the docs changed with the
behaviour, one commit per item, and the release gate.

### Phase 0: Agree (S, with you)

- [x] Read this document and confirm or change its defaults. Done 2026-12-09; the answers
  are under [Agreed answers](#agreed-answers).
- [x] Go through the items still open, and the formats, which are now version 1. Done
  2026-12-09, in the same place.
- [x] Write the golden files: the format doc's three examples in full, as
  `tests/fixtures/custom_tests/replication.{test,answers,results}.txt`, and one invalid
  file per rule. Done 2026-12-09: the three examples, a small valid test, answers and
  results (`mini.*`), and 101 invalid files with the error each must raise
  (`invalid/expected.json`). Writing them made some rules explicit in the format doc:
  text belongs to a block; a block, and an option, has text; a letter is named once;
  target, yellow and suggested times are above 0; a score is at most its points, and
  only a total has a percentage; no NUL characters; and the order in which errors are
  found.
- [x] Place R37 in PLAN.md's order. Done 2026-12-09: next, before PLAN.md's phases 4–10.

Done when the golden files are written.

### Phase 1: The formats in code (M)

- [x] `notterizmus/custom_test_txt.py` (F1–F5):
  - data classes for tests, answers and results;
  - `parse()` for all three kinds, raising `TestFileError`;
  - canonical writers with escaping;
  - the scoring rule with its settings, and `new_id()`;
  - the command line: `check`, `score`, `template`, `finalize`, `new-id`, `stats`.
- [x] `tests/test_custom_test_txt.py`:
  - every golden file reads, and every invalid one fails at the right line and question,
    with the reason in `invalid/expected.json`, as do the two the tests build (over 5 MB,
    201 questions);
  - the format doc's examples are the golden files: the test and the results byte for
    byte, and the answers line for line wherever the doc doesn't cut them to "…";
  - round trips;
  - escaping, of lines that look like structure only (a prompt line `Correct: b`, and
    `\d+` and `\\Correct: b` as text);
  - CRLF, the byte order mark, a last line without its line break;
  - durations, dates and IDs;
  - the scoring tables: negative scores, `floor`, rounding halves away from zero;
  - the command line's output and exit codes.

  Also: the wording each rule takes for other kinds of question and file, and every
  golden file with any one line taken out, doubled or emptied, which must read or raise
  `TestFileError`, and nothing else.
- [x] `tests/test_without_gtk.py` covers the new tests: it runs the whole unit discovery.
- [x] The format doc updated with whatever the code turned up: unknown header fields are
  written after the known ones; only `Total score` has a percentage; the default yellow
  is to the nearest second; `Options:` starts with an option, and `A)` is read as `a)`; a
  question's `max` is above 0; what `template`, `finalize` and `check --against` print
  and refuse. Seven invalid files were added for the rules this made: text before the
  first option, an unknown scoring setting, a percentage on `Choice score`, an empty
  `Your answer:`, an empty `Feedback:`, a question out of 0, and a `Total score` left at
  `?`.

Done when both suites pass and `python3 -m notterizmus.custom_test_txt check` accepts the
golden files.

### Phase 2: The generator skill (M)

- [x] The plugin's skeleton (S1, S2): the marketplace and plugin files, the skill's
  folder, `scripts/build-plugin.sh`, and `tests/test_plugin.py`. Done 2026-12-09, plugin
  version 0.1.0. `claude plugin validate` passes for both files, and skill-creator's
  check for the skill.
- [x] `notz_text.py`, with tests on a fixture chapter that has headings, bullets, a table,
  a drawing with text, and a kind from a newer version. Done 2026-12-09:
  `tests/test_notz_text.py`, with the chapter and its outline in `tests/fixtures/notz/`.
  It also lists the notes folder (`--list`), found from `user-dirs.dirs` as the app finds
  it.
- [x] `SKILL.md`: when it triggers; the four sources and how each is found (S3); how it
  sizes a test from your time and the material (S4); the question rules (S5); checking
  and saving (S6); what it says in the chat. Done 2026-12-09. In Claude Code it saves in
  the folder `xdg-user-dir DOWNLOAD` gives, which is localized (`~/Свалени` here), rather
  than a literal `~/Downloads`.
- [x] Evals (S9), and the fixes they call for. Done 2026-12-09, except your review: five
  prompts in the skill's `evals/evals.json` (your notes, a book chapter by name, an
  attached Bulgarian text, the weak spots of a graded report, and a request without a
  time), run by following `SKILL.md`. Every file passed `check` and `stats` (93–97% of
  the target, the right letters spread). They called for four fixes to `SKILL.md`: "Select
  all that apply" in the test's language; nothing asked about a term the notes only name,
  and saying so when the notes are too thin for the time; the notes' `en_US` written
  `en-US`; and checking that the right option isn't the longest. The test from your
  chapter 3 waits for your review in `~/Свалени/Design a Rate Limiter - test.txt`.
- [ ] Install it in Claude Code (`/plugin marketplace add ./claude`) and in the Claude
  app (upload the zip). Check there how the upload works, and that code execution is on,
  so the skill's scripts can run. Yours: the commands are in README.md, and the install in
  Claude Code was tried in a scratch settings folder on 2026-12-09.
- [x] README.md: a short section on installing and using the plugin. Done 2026-12-09.

Done when tests from each source pass `check`, and you have accepted a test made from one
of your chapters.

### Phase 3: Import, storage, links, the list and the new name (M)

- [x] `notterizmus/custom_tests.py` (free of GTK): staged imports, duplicates and Replace
  with `versions/`, links (`follow_moves`, `resolve`), `list_all` with unreadable folders,
  trash and restore, and `paths.custom_tests_dir()`. Unit tests in the manner of
  `tests/test_assessments.py`.
- [x] Import… tells the kinds apart (I1), for drops and Paste too (I8). The link dialog
  (I3), the list rows (I6), and the test page with its facts and no attempts yet (A1).
  Link to Book and Chapters… (I7). Trash with Undo.
- [x] `_after_move` follows the tests' links (I5).
- [x] The window's new name and the main menu's entries (U1).
- [x] The rules file's `[tests]` section (F7): `rules.DEFAULTS`, `_problem` and
  `rules.example.toml`, with tests in `tests/test_rules.py`.
- [x] UI tests (`tests/ui/test_custom_tests.py`):
  - importing each kind of file, and an invalid one;
  - the dialog's selection from `Book:` and `Chapters:`, and Skip;
  - a renamed chapter and a renamed book keep the link;
  - trash and Undo;
  - the test page is freed when it closes.

Done when a generated test imports, links, is listed, and keeps its link through renames.

### Phase 4: Taking a test (L)

- [x] Move `AnswerView` and `DraftBuffer` to a shared module, with no change in
  behaviour; R35's UI tests pass unchanged.
- [x] `notterizmus/exam_clock.py` (free of GTK): elapsed and remaining time, the bracket,
  when it next changes, and C2's display. Unit tests with made-up times: the default
  yellow, no target, a clock set back, a long overtime.
- [x] Drafts and attempts in `custom_tests.py`: the start time and the scoring rule (F7),
  answers of each kind, time per question, the merge per question (R35e) keeping the
  earlier start, the two-step finish with choice scores, and discarding. Unit tests,
  including a default changed during an attempt.
- [x] The attempt page (A2–A5), the clock in the header bar (C2–C5, C8), Finish (A6),
  the review (A7), redo (A8), discarding (A9), and the locks of D5.
- [x] UI tests, with a made-up clock (`tests/ui/test_taking_tests.py`):
  - start, then answer each kind of question;
  - the brackets change at the right times, with one message each, which waits while the
    window isn't in front;
  - finishing with unanswered questions;
  - the review shows the key and the right scores, a negative one included;
  - the review marks a question that took over 1.5 times its suggested time;
  - redo; discarding and Undo;
  - reopening into an attempt in progress;
  - drafts merged from two computers;
  - the pages are freed when they close.
- [x] The docs (U4) for what this phase adds.

Done when you've taken a generated test against the clock on the desktop.

### Phase 5: Exporting answers (S)

- [x] Export Answers… and Copy Answers (E1–E4), with the last folder kept in `state.json`.
- [x] A unit test: the writer reproduces the golden answers file from its attempt. A UI
  test: export and copy, and the result passes `check`.
- [x] Release 1.13.0 with phases 3–5, through the release gate. Released on 2026-12-09
  together with phases 6–8, as nothing had been released in between.

Done when an exported file passes `ntest.py check`, and Claude reads it, with or without
the rater skill.

### Phase 6: The rater skill (M; can start as soon as phase 1 is done)

- [x] `SKILL.md` (S7, S8): the calibration taken from topcoding-assessment-rater; the
  `template`, `finalize` and `check --against` steps; the chat output. Done 2026-12-09,
  plugin version 0.2.0. The bands are fractions of a question's points; a question
  without key points has them listed from its sample answer first.
- [x] Evals (S9), including the calibration on your graded TopCoding reports. Done
  2026-12-09: `evals/evals.json` has five, and `evals/topcoding_to_answers.py` makes the
  calibration's answers files. The golden and mini answers files rated to 7.1 / 12 and
  6 / 7, and both passed `check --against`. Calibration on the three graded reports (49
  questions, 23 answered), rated blind: 0.065 from TopCoding's scores on average over the
  answered ones, slightly harsh (−0.04); the three largest gaps became rules in
  `SKILL.md` (a list's sample items are examples; an exact mechanism needs no side
  properties; one key point explained is 0.7). Rating twice in fresh conversations (eval
  4) is yours to run with skill-creator.
- [x] Recalibrated on 2026-12-19, on the 17 graded reports you added to
  `tests/fixtures/assessments`, to TopCoding's grading since December 2026 (R38's D14;
  [results](R38-rating-practice.md#calibration-2026-12-19)). Plugin 0.2.1. It reverses
  two of the rules above, which that grading contradicts: a list's sample items count as
  key points, and so do side points the sample makes.
- [ ] Rebuild the plugin and install it again in both places.

Done when the results for the golden answers file, and for one of your real attempts,
pass `check --against`, and you agree with the scores.

### Phase 7: Importing results (M)

- [x] In `custom_tests.py`: attaching results to an attempt, the checks of G2, Replace
  keeping the earlier results, and removing. Unit tests with the golden files and one
  invalid results file per check. Done 2026-12-09 (`ResultsTest`).
- [x] Import…, drops and Paste route results files (G1); the confirmation (G3); showing
  the results (G5); Remove Results (G6). Done 2026-12-09. The list row says
  "last 59.2%" once an attempt is rated; Remove Results is in the review's menu.
- [x] UI tests for each of these (`tests/ui/test_test_results.py`).

Done when a results file from the rater imports, and its scores show in the review, on the
test page and in the list.

### Phase 8: The chapter list, commands and polish (S)

- [x] U2 and U3. Done 2026-12-09: the chapter menu's two items have a section of their
  own, above the assessment's; Search Commands runs them for the focused chapter row or
  the open chapter. The test, attempt and review pages lost their navigation tags: one
  replaced by another of its kind was refused while the first was sliding out.
- [x] The docs (U4) complete, including PROJECT_CONTEXT.md.
- [x] Measure N5 with a 200-question test. 2026-12-09, `tests/ui/measure_tests.py` on the
  test display: Start Attempt until the page is shown 177 ms (200 ms settled), the test
  page 67 ms, the next question 0.6 ms, a clock tick 0.1 ms (median; 0.2 ms at most).
- [x] Release 1.14.0 with phase 7, through the release gate. Went out as 1.13.0 on
  2026-12-09 (above). Plugin 1.0: still 0.2.0, until a real attempt's rating is checked.

## Later

| ID | Item | Size |
|---|---|---|
| R37b | **Shuffled redo**: the questions and options in a new order on each attempt, with the letters mapped back for the export and the results | S–M |
| R37c | **Progress**: each test's scores across its attempts as a chart, and the weakest topics of a book across its tests | M |
| R37d | **Rate from the app**: run the rater through Claude Code's command line (`claude -p`), with your OK each time. It shares R31's questions about providers and keys. Folded into R38 on 2026-12-18, which rates assessment practice too: [R38-rating-practice.md](R38-rating-practice.md) | M |
| R37e | **Generate from the app**: "New Test from This Chapter…", running the generator the same way as R37d | M |
| R37f | **One plugin for both raters**: move topcoding-assessment-rater into this plugin, with one shared calibration file | S |
| R37g | **A clock for assessments**: R35's practice timed with this clock, against the report's `Time allocated` | S |

## Out of scope

- The app scoring open questions itself, or contacting any service (D10).
- Editing a test inside the app. Edit its `.txt` and import it again (Replace).
- Pictures or drawings in questions: text only in version 1.
- Pausing the clock (D4).
- Sharing tests with other people, or a question bank.

## Agreed answers

### 2026-12-08: four questions

1. **Does the test file carry its key, and who scores choice questions?** The key is in
   the file, and the app scores the choice questions as soon as an attempt is finished;
   the rater scores the open ones and returns full results → D2, D3.
2. **How does the clock behave?** A real exam clock: it runs from Start to Finish in real
   time, even while the window is closed or the app isn't running, with no pause → D4.
3. **Where do the skills run?** Both in the Claude app and in Claude Code, from one
   plugin whose source is in this repository → D6, S1, S2.
4. **What does the generator work from?** All four: chapter notes, a topic or book
   chapter, attached source text, and weak spots from earlier results → D7, S3.

### 2026-12-09: the defaults

The first draft's fourteen defaults, gone through one by one:

| # | Question | Answer | See |
|---|---|---|---|
| 1 | Where are tests listed and taken? | In the Assessments window, renamed **Tests and Assessments** (the draft kept the old name) | D1, U1 |
| 2 | Where are they stored? | In a hidden folder of their own, `.custom-tests/` | D9, I4 |
| 3 | How are choice questions scored? | Changed from the draft's "right minus wrong, never below 0": +2 for each right option chosen, −1 for each wrong one, 0 for one left alone, over 2 per right option. a/b/c/d questions are scored the same way, a question can go below 0, and the rule is a setting | D3, D12, F5, F7 |
| 4 | What happens when a changed test is imported again? | Replace, keeping the attempts, each tied to the version it was taken on; refused while an attempt is in progress | I2 |
| 5 | When does the clock turn yellow, when the file doesn't say? | At 80% of the target time | C3 |
| 6 | How is a bracket change announced? | A message in the window only; the draft added a desktop notification | C4 |
| 7 | What stays hidden? | The questions until Start, and earlier attempts' reviews and exports while an attempt is in progress | D5 |
| 8 | Can an attempt in progress be discarded? | Yes, to the Trash with Undo | A9 |
| 9 | How does the generator set the target time? | By question kind, a little more generously than the draft: 75 s per a/b/c/d question, 2 min per multiple-choice question, 5 and 10 min per short and long open question | D13, S4 |
| 10 | How many questions, and of which kinds? | No fixed number (the draft had 10): the generator asks for an approximate time each time, and chooses by the material and that time | D13, S4 |
| 11 | Where does the generator save in Claude Code? | `~/Downloads` | S6 |
| 12 | Is the time per question kept? | Yes, recorded and exported | C6 |
| 13 | Are questions or options shuffled on a redo? | Not yet; later, as R37b | [Later](#later) |
| 14 | Do keys pick options? | a–j and 1–9, 0, as well as the usual Tab, arrow keys and Space | A3 |

Answer 3 left wrong ticks uncapped: in a multiple-choice question with one right option
among six, ticking the five wrong ones would have scored −2.5 times the question's
points. The open items below cap every question at minus its points (their answer 1).

### 2026-12-09: the open items

Everything still open after the defaults, gone through one by one:

| # | Question | Answer | See |
|---|---|---|---|
| 1 | How low can a choice question score? | No lower than minus its points: the default rule is `right 2, wrong -1, floor -1` | D3, [Scoring](../formats/custom-tests.md#scoring) |
| 2 | Where does the app keep its default rule? | In the rules file's new `[tests]` section | D12, F7 |
| 3 | Which attempts follow a changed default? | Those started after the change; every attempt keeps the rule it started with | D12, F7 |
| 4 | How many points does each question get? | In proportion to its time: 1 for a/b/c/d, 2 for multiple choice, 4 for a short open question, 8 for a long one | D13, S4 |
| 5 | Does a multiple-choice question say how many options are right? | No: "Select all that apply" | S5 |
| 6 | Does each question carry a suggested time? | Yes, `Suggested time`, in version 1: shown beside the question and compared with the time it took | S4, A3, A7, C6 |
| 7 | Is a file whose last line has no line break refused? | No, it is read; writers still end with one | [Characters and lines](../formats/custom-tests.md#characters-and-lines) |
| 8 | Which lines lose a backslash when read? | Only those that would otherwise read as structure; every other line is read as written | [Escaping](../formats/custom-tests.md#escaping) |
| 9 | The rules all three files share | Approved | [Shared rules](../formats/custom-tests.md#shared-rules) |
| 10 | Does every test need a `Test ID`? | Yes | [Test files](../formats/custom-tests.md#test-files) |
| 11 | Do open questions need key points? | No; without them, the rater works them out from the sample answer | [Test files](../formats/custom-tests.md#test-files) |
| 12 | The test file's other rules | Approved, including that a multiple-choice question leaves at least one option wrong (before, only the generator's rule) | [Test files](../formats/custom-tests.md#test-files) |
| 13 | Does the answers file include the key? | Yes, so the rater needs only that file | [Answers files](../formats/custom-tests.md#answers-files) |
| 14 | What does the results file hold? | Scores, feedback and the summary, without repeating the questions | [Results files](../formats/custom-tests.md#results-files) |
| 15 | Keep Paste Test or Results, Copy Answers and the chapter menu's entries? | Yes, all three | I8, E2, U2 |
| 16 | Move anything from Later into the first version? | No | [Later](#later) |
| 17 | Where does R37 go in PLAN.md's order? | Next, before PLAN.md's phases 4–10, the skills first | [PLAN.md](../../PLAN.md#phase-11-custom-tests-l) |

The examples changed with these answers: question 4 is a 10-minute question worth 8
points, the target is 15 minutes with yellow from 12, and the example attempt scores
7.1 / 12 (59.2%).
