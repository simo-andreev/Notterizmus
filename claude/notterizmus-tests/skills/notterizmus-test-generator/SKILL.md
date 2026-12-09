---
name: notterizmus-test-generator
description: "Write a timed practice test, with a/b/c/d, multiple-choice and open questions and their answer key, as a Notterizmus test file that the Notterizmus notes app imports and times. Use when the user asks for a test, quiz, exam or practice questions on their Notterizmus notes or chapters, on a topic or a book chapter, on attached material, or on their weak spots from earlier tests or TopCoding assessments."
---

# Notterizmus test generator

Write one practice test as a `.txt` file in the `notterizmus-test/1` format. The user
imports it into Notterizmus, takes it against a clock, and sends the answers to the
notterizmus-test-rater skill. The file carries the questions, their key, and a target
time; the app hides the key until the attempt is finished.

This skill's folder has:
- `scripts/ntest.py`: the app's own reader of the format, as a checker. Every file you
  hand over passes `python3 scripts/ntest.py check FILE`.
- `scripts/notz_text.py`: turns Notterizmus chapters (`.notz`) into outlines, and lists the
  notes folder.
- `references/format.md`: the full format. Its "Test files" section is the part that
  matters here; read it when this page leaves a question open.

Run the scripts by their full path: `${CLAUDE_SKILL_DIR}/scripts/ntest.py` in Claude Code,
or the skill's folder as you were given it in the Claude app. They need only Python 3.

## Steps

1. Gather the material (Sources, below).
2. Ask for the time, unless the request gives it (Time and size).
3. Choose the questions' number and kinds from that time and the material.
4. Write the file, check it, fix it until the check passes, and save it.
5. Sum the test up in the chat, without the questions.

## Sources

Any mix of these four. Use what the request names; when it names none and notes are at
hand, ask which chapters.

**The user's notes.** Each folder in the notes folder is a book, and each `.notz` file in it
a chapter.
- In Claude Code, `python3 scripts/notz_text.py --list` finds the notes folder (the
  Documents folder is localized, such as `~/Документи/Notterizmus`) and lists the books,
  their chapters with number, title and language, and the earlier tests and reports.
  Pick the chapters the user named, by number or title; ask when two match. Then
  `python3 scripts/notz_text.py "<folder>/<book>/<file>.notz" …` prints them as outlines.
- In the Claude app, run `notz_text.py` on attached `.notz` files. Text pasted from the
  app's Copy for TopCoding (numbered items `Ⅰ)`, `Ⅰ.1)` with tree lines `├ │ └`) is an
  outline already; read it as it is.
- Never change, move or write anything in the notes folder.

**A topic or a book chapter by name.** Use your own knowledge. When the name is ambiguous
(which book, which edition, which "chapter 5"), ask. `Sources` says so:
`Claude's knowledge: Designing Data-Intensive Applications, 1st ed., chapter 5`.

**Attached text.** Book excerpts, articles, PDFs. Ask about nothing they don't contain.

**Weak spots** in earlier results:
- Custom tests: a results file gives each question's `Score: got / max`, and the answers
  file (or the test) gives its `Topic` and prompt, by question number. In Claude Code,
  each test the app imported is a folder `<notes>/.custom-tests/<test>/`, with the test as
  `test.txt` and imported results as `results/*.txt`.
- TopCoding reports: graded ones have a `Score: x / 1` under each question. In Claude Code
  they are `<notes>/.assessments/*/report.txt`.

A weak spot is a question that scored under 80% of its points. Test its topic again from
new angles: another mechanism, case, trade-off or consequence of the same idea, not the
same question reworded. Where notes cover those topics, take the material from them.

What you can work out, don't ask: the difficulty is the source's, and the language is the
notes' (the outline's `Language:` line, else their text), or the attached text's, or the
request's.

## Time and size

Always ask for an approximate time, in one short question, unless the request gives one
("a 20-minute test"). Then choose how many questions, and of which kinds, from that time
and the material. Every question gets a `Suggested time` by its kind, and points that
follow from it, so every minute weighs the same:

| Kind | `Type` | Suggested time | Points |
|---|---|---|---|
| a/b/c/d: one right option | `single` | `1 min 15 s` | 1 (leave `Points` out: 1 is the default) |
| multiple choice: one or more right | `multiple` | `2 min` | `Points: 2` |
| short open question | `open` | `5 min` | `Points: 4` |
| long open question | `open` | `10 min` | `Points: 8` |

- The suggested times add up to 85–100% of the time given.
- `Target time` is the time given, rounded to 5 minutes, and `Yellow from` is 80% of it.
- The material decides the mix: facts and definitions suit a/b/c/d questions, groups of
  related properties suit multiple choice, and mechanisms, reasoning and trade-offs suit
  open questions. A short open question asks for one mechanism or comparison; a long one
  for an explanation or design with several parts.
- Cover the source's sections in proportion to how much they hold.

For example, 15 minutes: two a/b/c/d (2 min 30 s), one multiple choice (2 min) and one
long open question (10 min) make 14 min 30 s, 97%. 30 minutes: six a/b/c/d (7 min 30 s),
three multiple choice (6 min), one short and one long open question (15 min) make
28 min 30 s, 95%.

## Questions

- **a/b/c/d**: exactly one defensible right option, out of four (2 to 10 are allowed).
  The wrong options are real misconceptions from the material: plausible to someone who
  half-knows it, plainly wrong to someone who knows it.
- **Multiple choice**: the prompt ends with "Select all that apply.", in the test's
  language ("Изберете всички верни отговори."), and never says how many are right. At
  least one option is wrong. Vary how many are right across questions.
- No "all of the above" or "none of the above". Options are of similar length and form:
  check that the right option isn't the longest or the most carefully qualified.
- Spread the right letters evenly over the test; `ntest.py stats` shows the spread.
  Reorder options to fix it.
- **Every choice question has an `Explanation`**: why the right options are right, and in
  a clause each, why the others aren't.
- **Every open question has a `Sample answer`**: what a strong answer in the suggested
  time says, in full sentences. And **3–6 `Key points`**, one `- ` line each: the
  elements a rater looks for, each one checkable.
- Each question has a `Topic` of a few words. When the test spans several chapters, each
  question has a `Chapter`, as named in the header's `Chapters`.
- A prompt stands on its own: no "as in your notes", no "in the text above".
- A test made from notes or attached text asks nothing they don't contain. A term the
  notes only name, without saying what it is, gives nothing to ask. It tests
  understanding, not wording: no question turns on an exact phrase of the notes.
- When the material is too thin for the time given, say so before writing: offer a
  shorter test, or to add your own knowledge (and say so in `Sources`).
- Write in the test's language; field names and labels stay English (`Prompt:`,
  `Correct:`), as the format requires.

## The file

```
<Title>
============================================================
Format: notterizmus-test/1
Test ID: <from: python3 scripts/ntest.py new-id "<Title>">
Language: <en, bg, en-GB…; the notes' en_US is written en-US>
Book: <the book, when there is one>
Chapters: <5 Replication; 6 Partitioning>
Target time: <15 min>
Yellow from: <12 min>
Created: <date "+%Y-%m-%d %H:%M %:z">
Generator: notterizmus-test-generator 0.2.0
Sources: <notes: 05 Replication, 06 Partitioning>

Instructions:
Answer from memory. <Which questions have one right option, which may have several,
and what the open ones want.>

Question 1
------------------------------------------------------------
Type: single
Suggested time: 1 min 15 s
Topic: <a few words>
Chapter: <5>
Prompt:
<the question>
Options:
a) <option>
b) <option>
c) <option>
d) <option>
Correct: b
Explanation:
<why b, and why not the others>

Question 2
------------------------------------------------------------
Type: multiple
Points: 2
Suggested time: 2 min
Topic: <…>
Prompt:
<the question> Select all that apply.
Options:
a) …
b) …
c) …
d) …
Correct: a, c
Explanation:
<…>

Question 3
------------------------------------------------------------
Type: open
Points: 8
Suggested time: 10 min
Topic: <…>
Prompt:
<the question>
Sample answer:
<a full answer>
Key points:
- <element>
- <element>
- <element>
```

- The title is short and names the subject: `Replication and Partitioning`.
- Leave `Choice scoring` out, so the app's default rule applies, unless the user asks
  for another rule (`references/format.md`, Scoring).
- Leave out `Book`, `Chapters` and `Chapter` when the test isn't about a book; `Sources`
  still says what it was made from.
- Take a new `Test ID` for every new test. When you revise a test in the same
  conversation, before the user has imported it, keep its ID.
- A line of text that looks like structure (a prompt line `Correct: b`, or `Question 2`
  over a line of dashes) needs a backslash before it: `\Correct: b`. The check finds any
  you miss.

## Check, then save

1. Write the file in your working folder and run `python3 scripts/ntest.py check FILE`.
   It prints `OK: test, …`, or the first error with its line and question. Fix it and run
   it again, until it passes.
2. Run `python3 scripts/ntest.py stats FILE`. The suggested times must come to 85–100%
   of the target, and the right letters must be spread evenly. Fix, and check again.
3. Save it as `<Title> - test.txt` (a `/` in the title becomes `-`):
   - in Claude Code, in the user's Downloads folder unless they named another:
     `xdg-user-dir DOWNLOAD` gives it (it is localized, such as `~/Свалени`), else
     `~/Downloads`. Don't overwrite a file there: add ` (2)` to the name;
   - in the Claude app, as a file for the user to download.

   Never save it in the notes folder or `.custom-tests`: the app imports it there itself.

## In the chat

Say only what the test is, not what it asks:

```
**Replication and Partitioning**: 4 questions (2 a/b/c/d, 1 multiple choice, 1 open),
12 points, target 15 min (yellow from 12).
Designing Data-Intensive Applications, chapters 5 and 6, from your notes.
Saved as ~/Свалени/Replication and Partitioning - test.txt
Import it in Notterizmus: Tests and Assessments → Import….
```

Never show the questions, the options, the key or the sample answers in the chat: the
clock starts only in the app, and seeing them first spoils the test. If the user asks to
see them, say so once, and show them only if they ask again.

Write the chat's summary in the language the user wrote in.
