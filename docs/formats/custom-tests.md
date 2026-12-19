# Custom test files

The three text files of custom tests ([R37](../requirements/R37-custom-tests.md)): a
**test**, an attempt's **answers**, and their **results**. Written 2026-12-08. Status:
**agreed** 2026-12-09 as version 1 of each format
([R37's agreed answers](../requirements/R37-custom-tests.md#agreed-answers)). Until the
first release that reads them (1.13.0), building them may still correct details; after
that, a change follows [Versions](#versions).

The app reads and writes these files with `notterizmus/custom_test_txt.py`. Each of the
two Claude skills carries a copy of this document (`references/format.md`) and of that
module (`scripts/ntest.py`), and checks every file with it before handing it over.

## The three files

| Kind | `Format:` line | Written by | Read by | What it holds |
|---|---|---|---|---|
| Test | `notterizmus-test/1` | the generator skill (or you, by hand) | the app (Import) | The questions, their answer key, and the target time with its brackets |
| Answers | `notterizmus-answers/1` | the app (Export Answers) | the rater skill | One finished attempt: the questions again with your answers, the key, the app's scores for the choice questions with the rule they came from, and the times |
| Results | `notterizmus-results/1` | the rater skill | the app (Import), if you want | A score for every question, feedback, and a summary of what to learn |

```
 generator skill ──test.txt──▶ Notterizmus ──answers.txt──▶ rater skill
                                    ▲                             │
                                    └─────────results.txt─────────┘
```

A test is imported once and taken as often as you like. Each finished attempt can be
exported, rated, and have its results imported.

## Design

- **Plain text that reads well.** Each file makes sense on its own in a text editor.
  Claude can read and write it without any tool.
- **One skeleton for all three kinds.** It is the shape of TopCoding's assessment
  report, which the app already reads (R35): a title underlined with `=`, a header of
  `Name: value` lines, then `Question 1`, `Question 2`… each underlined with `-`.
- **Nothing ambiguous.** A line counts as structure only in a few fixed shapes at the
  start of the line. Text that happens to take one of those shapes is escaped with a
  backslash ([Escaping](#escaping)). The app escapes everything it writes, and the
  skills' checker catches what they get wrong.
- **Whole or nothing.** A file with any error is refused. The message names the line
  and the question, and nothing is imported (as with R35's reports).
- **Unknown fields are kept.** A field the reader doesn't know is kept and written back,
  so a newer file passes through an older app unharmed.
- **Identified by content.** The `Format:` line gives the kind and the version. File
  names are only for people.

Why not JSON or Markdown? JSON is hard to read, and hard to write by hand for long text,
because every line break and quote must be escaped. Markdown has no fixed shape that a
program can rely on.

## Shared rules

### Characters and lines

- Text is UTF-8, with no NUL characters. A byte order mark is allowed and ignored.
- Lines end with LF or CRLF. Writers end the last line with one too, but readers accept
  a last line without it, as text copied from a chat often is.
- A file holds at most 5 MB and 200 questions.
- Field names, labels, question types and keywords are English, whatever the language of
  the test. Readers accept them in any case (`type: SINGLE` is fine); writers use the
  case shown here. The text itself can be in any language:

  ```
  Question 1
  ------------------------------------------------------------
  Type: single
  Prompt:
  Каква гаранция липсва, когато потребителят не вижда собствената си промяна след презареждане?
  Options:
  a) Монотонни четения
  b) Четене на собствените записи (read-after-write)
  Correct: b
  ```

- Spaces and tabs at the end of a line are dropped.

### The skeleton

```
Replication and Partitioning                                  ← the title
============================================================  ← 10 or more "="
Format: notterizmus-test/1                                    ← the header: Format first
Test ID: replication-and-partitioning-7f3c9a2e
Target time: 15 min
                                                              ← a blank line ends the header
Instructions:                                                 ← preamble blocks, optional
Answer from memory.

Question 1                                                    ← questions, numbered from 1
------------------------------------------------------------  ← 10 or more "-"
Type: single                                                  ← a field: Name: value
Prompt:                                                       ← a block: a label alone on its line,
Which guarantee was missing?                                     then its text
Options:
a) Monotonic reads
b) Read-after-write consistency
Correct: b
```

### Title

The title is the first line that isn't blank, underlined by a line of at least 10 `=`
(writers use 60). It is at most 200 characters. In a test it is the test's name. Answers
and results files repeat it with " (answers)" or " (results)" after it. Readers ignore
those two titles, because those files are matched to their test by ID.

### Header

- The header runs from the line after the `=` rule to the first blank line.
- Each header line is a field, `Name: value`. The name is everything before the first
  colon. The first field must be `Format`.
- No field may appear twice. The fields listed for the kind below are checked; any other
  field is kept as it is, and the app writes it back, after the fields it knows. Values
  are trimmed.

### Preamble

Between the header and `Question 1` there may be preamble blocks:
- `Instructions:` in test and answers files;
- `Summary:` in results files.

Each may appear once. Nothing else may come there.

### Questions

- A question starts with the line `Question N`, underlined by a line of at least 10 `-`
  (writers use 60). N counts 1, 2, 3… with none missing or repeated. A question ends
  where the next one starts, or at the end of the file.
- A question is made of **parts**:
  - **fields**: `Name: value` on one line;
  - **blocks**: a label alone on its line (for example `Prompt:`), followed by lines of
    text.

  Each part appears at most once in a question. Blank lines between parts are ignored.
- Until the first block, every `Name: value` line is a field. Names the kind doesn't
  know are kept, as in the header; a label it doesn't know is an error.
- After the first block, a new part starts only at one of the kind's block labels, or at
  one of the few fields that come after blocks: `Correct`, and in answers files also
  `Your choice`, `Your choices`, `Score` and `Your answer: none`. Any other line is text
  of the block above it. So a prompt line such as `Points: 3` is text, not a field.
- Text belongs to a block. A line that is neither a field nor a label is an error before
  a question's first block, and after a field until the next label.

### Text blocks

- A block's text runs from the line after its label to the next part, the next question,
  or the end of the file.
- Blank lines before and after the text are dropped. Blank lines inside it, and the
  indentation of its lines, are kept, so paragraphs, lists and code survive as written.
- A block has at least one line of text that isn't blank.
- A label has text on its own line only where a kind says so (`Your answer: none`).

### Escaping

A line of text is read as structure when it takes one of these shapes:
1. one of the kind's block labels alone on the line (`Feedback:`), or one of the fields
   that come after blocks, with a value (`Correct: b`, `Score: 1 / 2`);
2. inside `Options:`, an option line (`c) …`);
3. `Question N` followed by a line of 10 or more `-`.

To keep such a line as text, put a backslash before it: `\Correct: b`. Readers remove
one backslash from the start of a text line only when the rest of the line, after any
further backslashes, takes one of those shapes there. Every other line is read exactly
as written, so `\d+ matches digits` needs nothing. A line of text that is itself an
escaped shape keeps its backslash by having two: `\\Correct: b` is read as
`\Correct: b`. Writers escape exactly the lines that need it.

### Values

| Value | Written as | Also read |
|---|---|---|
| Duration | Whole hours (`h`), minutes (`min`) and seconds (`s`), in that order, at least one of them: `30 min`, `1 h 15 min`, `21 min 40 s`, `45 s` | `1h15min`; `hours`/`hr`, `minutes`/`mins`/`m`, `seconds`/`sec` |
| Date and time | `2026-12-08 15:02:11 +02:00`. Seconds and offset may be left out where the field says so | `T` between the date and the time; `Z` for UTC; `+0200` |
| Test ID | 3–80 characters: lower-case Latin letters, digits and `-`, starting with a letter or a digit. `ntest.py new-id` makes one from the title's slug and 8 hex digits: `replication-and-partitioning-7f3c9a2e` | Upper case, folded to lower |
| Attempt ID | The attempt's start in UTC, to the second: `2026-12-08T13:02:11Z` | |
| Number | `2`, `1.5`, `-0.5`, with at most two decimals. Only scores and the scoring rule go below 0 | A decimal comma (`1,5`); the minus sign `−` |
| Score | `got / max`, both numbers: `1.4 / 2`. `got` is below 0 when wrong choices cost more than right ones earned: `-0.5 / 1`. Only `Total score` may add its percentage, to one decimal: `7.1 / 12 (59.2%)` | |
| Choice scoring | `right 2, wrong -1, floor -1`: the three settings of the [scoring rule](#scoring), each once, separated by commas. `right` is above 0; `wrong` is 0 or below; `floor` is 0 or below, or `none` | Any order |
| Letters | One letter: `b`. Several, each once, separated by commas: `a, c`. None chosen: `none` | Upper case; no spaces |
| Language | A tag such as `en`, `bg`, `en-GB` | `bg_BG` |
| Chapters | Items separated by `;`, each a number, a title, or both: `5 Replication; 6 Partitioning` | |
| Time bracket | `green`, `yellow` or `red`; `none` when the test has no target time | |

## Test files

`Format: notterizmus-test/1`. Written by notterizmus-test-generator (or by hand), and
imported by the app.

### Header

| Field | | Value | Meaning |
|---|---|---|---|
| `Format` | required, first | `notterizmus-test/1` | |
| `Test ID` | required | Test ID | The test's identity. A file with the same ID imported again is the same test, possibly changed. Answers and results files name the test by it. |
| `Language` | optional | Language | The language of the questions and of the answers expected; open answers are spell-checked in it. Without it, the app uses the linked chapter's language, or else tells it from the text. |
| `Book` | optional | text | The book the test is about. When the app asks which book to link, it selects the book whose name is most like this. |
| `Chapters` | optional | Chapters | The chapters the test covers. The app selects them the same way, by number and title, within that book. |
| `Target time` | optional | Duration | How long the test should take. The clock is green, then yellow, then red past this time. Without it, the clock counts up with no colors. |
| `Yellow from` | optional; needs `Target time` | Duration | When the clock turns yellow. It must be below the target. Default: 80% of the target, to the nearest second. |
| `Choice scoring` | optional | Choice scoring | How the choice questions are scored ([Scoring](#scoring)). Without it, the app's default applies: `right 2, wrong -1, floor -1`, unless it was changed in the rules file. |
| `Created` | optional | Date and time | When the test was made. |
| `Generator` | optional | text | What made it: `notterizmus-test-generator 1.0`. |
| `Sources` | optional | text | What it was made from, for people: `notes: 05 Replication, 06 Partitioning`. |

Preamble: `Instructions:` (optional). It is shown before you start, and copied into
answers files.

### Questions

| Part | | `single` | `multiple` | `open` | Value |
|---|---|---|---|---|---|
| `Type` | field | required | required | required | `single`, `multiple` or `open` |
| `Points` | field | optional | optional | optional | A number above 0, at most 100. Default 1. The generator gives points in proportion to the suggested time: 1, 2, 4 or 8 |
| `Suggested time` | field | optional | optional | optional | Duration: about how long the question should take. Shown beside the question, and compared with the time it took. The generator always gives one |
| `Topic` | field | optional | optional | optional | A few words naming what the question tests; used to find weak spots across tests |
| `Chapter` | field | optional | optional | optional | The chapter it comes from: one of the header's `Chapters`, by number or by title |
| `Prompt` | block | required | required | required | The question |
| `Options` | block | required | required | not allowed | 2 to 10 options, lettered `a)` to `j)` in order |
| `Correct` | field | one letter | one or more letters | not allowed | The right option, or options |
| `Explanation` | block | optional | optional | not allowed | Why the right options are right (and the others aren't). Shown after Finish |
| `Sample answer` | block | not allowed | not allowed | required | A full answer. Shown after Finish; it is the rater's reference |
| `Key points` | block | not allowed | not allowed | optional | What a full answer covers, one `- ` line each. The rater scores against these; without them, it works them out from the sample answer |

`single` is an a/b/c/d question: exactly one right option, out of 2 to 10. `multiple`
is a multiple-choice question: one or more right options.

**Options.** Each option starts at the beginning of a line with its letter and a closing
parenthesis, `a) `, in order from `a` (readers also accept `A) `). The first line of
`Options:` is an option. A line that doesn't start that way continues the option above it
(for code, or a long option). No option may be empty, and no two may be the same.

**Other rules.**
- A `single` question names exactly one right letter, and a `multiple` question at least
  one, each of them an option. A `multiple` question leaves at least one option wrong.
- `Target time`, `Yellow from` and `Suggested time` are above 0, and `Yellow from` is
  below `Target time`.
- When the header has `Chapters`, a question's `Chapter` names one of them.

The order writers use: `Type`, `Points`, `Suggested time`, `Topic`, `Chapter`, any unknown
fields, `Prompt`, then `Options`, `Correct`, `Explanation` (choice questions) or
`Sample answer`, `Key points` (open questions).

### Example

The [answers](#example-1) and [results](#example-2) examples below are of the same test.
All three are also golden files for the tests, in `tests/fixtures/custom_tests/`.

```
Replication and Partitioning
============================================================
Format: notterizmus-test/1
Test ID: replication-and-partitioning-7f3c9a2e
Language: en
Book: Designing Data-Intensive Applications
Chapters: 5 Replication; 6 Partitioning
Target time: 15 min
Yellow from: 12 min
Created: 2026-12-08 14:30 +02:00
Generator: notterizmus-test-generator 1.0
Sources: notes: 05 Replication, 06 Partitioning

Instructions:
Answer from memory. Questions 1 and 2 have one right option; question 3
can have several; question 4 wants a couple of paragraphs.

Question 1
------------------------------------------------------------
Type: single
Suggested time: 1 min 15 s
Topic: Replication lag
Chapter: 5
Prompt:
A user updates their profile and reloads the page at once, but sees the
old profile: the read went to a follower that lags behind. Which
guarantee was missing?
Options:
a) Monotonic reads
b) Read-after-write consistency
c) Consistent prefix reads
d) Eventual consistency
Correct: b
Explanation:
Read-after-write (read-your-writes) consistency promises that users see
their own updates after a reload. Monotonic reads stop time going
backwards between reads, consistent prefix reads keep causally related
writes in order, and eventual consistency is what the system already had.

Question 2
------------------------------------------------------------
Type: single
Suggested time: 1 min 15 s
Topic: Failover
Chapter: 5
Prompt:
In single-leader replication, what is the main risk of declaring the
leader dead after too short a timeout?
Options:
a) Writes acknowledged by the old leader are always lost
b) Needless failovers while the leader is only slow
c) Followers stop accepting reads
d) Clients must know every follower's address
Correct: b
Explanation:
A load spike or a network glitch can delay the leader past a short
timeout, and the failover then adds work just when the system is
struggling. A failover can lose writes, but not always.

Question 3
------------------------------------------------------------
Type: multiple
Points: 2
Suggested time: 2 min
Topic: Partitioning by hash of key
Chapter: 6
Prompt:
Which statements about partitioning by hash of key are true? Select all
that apply.
Options:
a) Range queries over the key stay efficient
b) It spreads load more evenly than partitioning by key range
c) A single very hot key can still overload one partition
d) It only works with consistent hashing
Correct: b, c
Explanation:
Hashing scatters neighbouring keys, so a range query must ask every
partition (a is false), but it evens out the load (b). Every request for
one key still goes to one partition (c). Consistent hashing is one way to
choose partition boundaries, not a requirement (d is false).

Question 4
------------------------------------------------------------
Type: open
Points: 8
Suggested time: 10 min
Topic: Quorums
Chapter: 5
Prompt:
In a leaderless store with n replicas, explain why reads and writes
with w + r > n usually return the latest value, and name two cases
where they can still return a stale one.
Sample answer:
A write is sent to all n replicas and succeeds once w acknowledge it; a
read asks r replicas. With w + r > n the two sets must overlap, so at
least one replica that answers the read has the latest write, and the
version numbers tell the reader which value is newest.
Stale values are still possible: with a sloppy quorum the w writes may
land outside the usual n nodes; two concurrent writes may be ordered
arbitrarily; a write that succeeded on fewer than w replicas isn't
rolled back on the others; and a node holding the new value may fail and
be restored from one holding an old value.
Key points:
- The read and write sets overlap when w + r > n
- Version numbers let the reader pick the newest value
- A stale case: sloppy quorums (hinted handoff)
- A stale case: concurrent writes, or a write that partly failed
- A stale case: a replica restored from stale data
```

## Answers files

`Format: notterizmus-answers/1`. The app writes one with Export Answers for a finished
attempt, and notterizmus-test-rater reads it. It repeats the test's questions with
everything the rater needs, so it can be rated on its own.

### Header

| Field | | Value | Meaning |
|---|---|---|---|
| `Format` | required, first | `notterizmus-answers/1` | |
| `Test ID` | required | Test ID | The test's |
| `Attempt ID` | required | Attempt ID | Which attempt this is: when it started |
| `Attempt number` | optional | a whole number | The attempt's number among the test's attempts, for people |
| `Assessment` | optional | text | Only in practice of a TopCoding assessment: its title and when it was completed, `Design a Rate Limiter, completed 2026-11-23 19:05:51 +02:00`. It marks the file as practice ([Practice](#practice-of-an-assessment)) |
| `Language`, `Book`, `Chapters`, `Target time`, `Yellow from` | when the test has them | as in the test | Copied from the test |
| `Choice scoring` | required when the test has choice questions | Choice scoring | The rule the scores came from: the test's own, or else the app's default when the attempt started |
| `Started` | required | Date and time, with seconds and offset | When Start Attempt was pressed |
| `Finished` | required | Date and time, with seconds and offset | When Finish Attempt was pressed |
| `Time spent` | required | Duration | `Finished` − `Started`, to the second |
| `Time bracket` | required | Time bracket | Where the clock was at Finish |
| `Time on questions` | optional | Duration | How long the questions were on screen, added up. The rest of the time spent, the test was closed or showed something else. |
| `Choice score` | required when the test has choice questions | Score | The app's score for the choice questions, out of their points |
| `Exported` | optional | Date and time | When the file was written |
| `App` | optional | text | `Notterizmus 1.13.0` |

Unknown fields from the test's header are copied too.

Preamble: `Instructions:`, copied from the test.

### Questions

Each question has every part of the test's question, plus these:

| Part | | `single` | `multiple` | `open` | Value |
|---|---|---|---|---|---|
| `Time on question` | field | optional | optional | optional | Duration: how long the question was on screen |
| `Revealed` | field | not allowed | not allowed | optional | `yes` or `no`. In practice, `yes`: the answer was changed after its sample answer was shown. Writers leave out `no` |
| `Your choice` | field | required | not allowed | not allowed | A letter, or `none` |
| `Your choices` | field | not allowed | required | not allowed | Letters, or `none` |
| `Your answer` | block | not allowed | not allowed | required | Your answer as you typed it. A blank answer is the single line `Your answer: none` |
| `Score` | field | required | required | not allowed | The app's score, by the header's `Choice scoring` ([Scoring](#scoring)) |

The order writers use:
- choice questions: `Type`, `Points`, `Suggested time`, `Time on question`, `Topic`,
  `Chapter`, unknown fields, `Prompt`, `Options`, `Your choice` or `Your choices`,
  `Correct`, `Score`, `Explanation`;
- open questions: `Type`, `Points`, `Suggested time`, `Time on question`, `Revealed`,
  `Topic`, `Chapter`, unknown fields, `Prompt`, `Your answer`, `Sample answer`, `Key points`.

An answer whose text is exactly `none` is written as a block, so it can't be mistaken for
a blank answer:

```
Your answer:
none
```

**Rules.**
- `Finished` is not before `Started`. `Time spent` is the difference between them, and
  `Time bracket` agrees with it and the test's target.
- Every `Score` is what `Choice scoring` gives, and `Choice score` is their sum, out of
  the choice questions' points.

### Practice of an assessment

The app also writes an answers file for a practice attempt at an imported TopCoding
assessment. Its header has `Assessment`, and:
- `Test ID` is `topcoding-`, the title in Latin letters and digits, and 8 hex digits
  from the assessment, such as `topcoding-design-a-rate-limiter-3f9c0a71`;
- every question is open and worth 1 point, as on TopCoding, and its `Sample answer` is
  the report's;
- `Started` is when the attempt was first saved; there is no clock, so `Time bracket` is
  `none`;
- a question with `Your answer: none` wasn't practised: it scores 0, and the app leaves it
  out of the attempt's score;
- a question with `Revealed: yes` was changed after its sample answer was shown: it is
  rated as written, and the app leaves it out of the attempt's score.

The results file for it is an ordinary results file.

### Example

Texts already shown in the [test example](#example) are cut to "…" here. The golden file
`tests/fixtures/custom_tests/replication.answers.txt` has them in full.

```
Replication and Partitioning (answers)
============================================================
Format: notterizmus-answers/1
Test ID: replication-and-partitioning-7f3c9a2e
Attempt ID: 2026-12-08T13:02:11Z
Attempt number: 2
Language: en
Book: Designing Data-Intensive Applications
Chapters: 5 Replication; 6 Partitioning
Target time: 15 min
Yellow from: 12 min
Choice scoring: right 2, wrong -1, floor -1
Started: 2026-12-08 15:02:11 +02:00
Finished: 2026-12-08 15:23:51 +02:00
Time spent: 21 min 40 s
Time bracket: red
Time on questions: 20 min 25 s
Choice score: 1.5 / 4
Exported: 2026-12-08 15:25:02 +02:00
App: Notterizmus 1.13.0

Instructions:
Answer from memory. …

Question 1
------------------------------------------------------------
Type: single
Suggested time: 1 min 15 s
Time on question: 1 min 12 s
Topic: Replication lag
Chapter: 5
Prompt:
A user updates their profile and reloads the page at once, …
Options:
a) Monotonic reads
b) Read-after-write consistency
c) Consistent prefix reads
d) Eventual consistency
Your choice: b
Correct: b
Score: 1 / 1
Explanation:
Read-after-write (read-your-writes) consistency promises …

Question 2
------------------------------------------------------------
Type: single
Suggested time: 1 min 15 s
Time on question: 58 s
Topic: Failover
Chapter: 5
Prompt:
…
Options:
…
Your choice: a
Correct: b
Score: -0.5 / 1
Explanation:
…

Question 3
------------------------------------------------------------
Type: multiple
Points: 2
Suggested time: 2 min
Time on question: 2 min 30 s
Topic: Partitioning by hash of key
Chapter: 6
Prompt:
Which statements about partitioning by hash of key are true? …
Options:
a) Range queries over the key stay efficient
b) It spreads load more evenly than partitioning by key range
c) A single very hot key can still overload one partition
d) It only works with consistent hashing
Your choices: b
Correct: b, c
Score: 1 / 2
Explanation:
…

Question 4
------------------------------------------------------------
Type: open
Points: 8
Suggested time: 10 min
Time on question: 15 min 45 s
Topic: Quorums
Chapter: 5
Prompt:
In a leaderless store with n replicas, …
Your answer:
A write goes to all n replicas and counts once w of them confirm it,
and a read asks r of them. If w + r > n, the nodes read and the nodes
written must share at least one, so one of the replies has the latest
value.
It can still be stale with a sloppy quorum: during a network problem
the writes go to other nodes, outside the usual n, so the read may not
overlap them.
Sample answer:
…
Key points:
- The read and write sets overlap when w + r > n
- …
```

## Results files

`Format: notterizmus-results/1`. notterizmus-test-rater writes one for an answers file.
The app imports it if you want.

### Header

| Field | | Value | Meaning |
|---|---|---|---|
| `Format` | required, first | `notterizmus-results/1` | |
| `Test ID` | required | Test ID | The answers file's |
| `Attempt ID` | required | Attempt ID | The answers file's |
| `Total score` | required | Score, with its percentage | Every question's score added up, out of all the points |
| `Rated` | optional | Date and time | When it was rated |
| `Rater` | optional | text | `notterizmus-test-rater 1.0` |

Preamble: `Summary:` (optional): what to learn, for people. The app shows it with the
attempt.

### Questions

Every question of the test, in order, with none left out:

| Part | | Value |
|---|---|---|
| `Score` | field, required | `got / max`, where `max` is the question's points |
| `Feedback` | block, optional | What was missing or wrong; for a wrong choice, why the right option is right |

**Rules.**
- Every `got` is at most `max`, with at most two decimals, and every `max` is above 0. A
  choice question's `got` is the app's score, which can be below 0; an open question's is
  0 or more.
- `Total score` adds the scores up. Its percentage, if given, is to one decimal.
- Against its answers file (the app on import; `ntest.py check --against`): the same IDs
  and the same number of questions; each `max` equals the question's points; each choice
  question's `got` equals the answers file's `Score`; and each open question's `got` is
  0 or more. A results file alone can't tell which questions are open.

### Example

```
Replication and Partitioning (results)
============================================================
Format: notterizmus-results/1
Test ID: replication-and-partitioning-7f3c9a2e
Attempt ID: 2026-12-08T13:02:11Z
Total score: 7.1 / 12 (59.2%)
Rated: 2026-12-08 15:40 +02:00
Rater: notterizmus-test-rater 1.0

Summary:
Replication lag is solid. What cost points is the detail that decides
correctness. A failover can lose acknowledged writes, but not always;
the risk of a short timeout is failing over a leader that is only slow.
In quorums, version numbers are what let a reader pick the newest value,
and stale reads have several causes besides sloppy quorums: concurrent
writes, writes that partly failed, replicas restored from old data. In
partitioning, hashing evens out the load of key ranges but not of one
hot key; review how a hot key is split by adding a random suffix.
Time: 6 min 40 s over the 15-minute target; question 4 alone took
15 min 45 s against its suggested 10. Outline an open answer in two
lines before writing it out.

Question 1
------------------------------------------------------------
Score: 1 / 1

Question 2
------------------------------------------------------------
Score: -0.5 / 1
Feedback:
a is wrong: a failover can lose writes the old leader acknowledged, but
not always. The risk of a short timeout is b: a load spike or a network
glitch delays a healthy leader past it, and the needless failover adds
work just when the system is struggling.

Question 3
------------------------------------------------------------
Score: 1 / 2
Feedback:
b is right, but c was missed: hashing spreads keys evenly, yet every
request for one very hot key (a celebrity's user ID) still goes to a
single partition.

Question 4
------------------------------------------------------------
Score: 5.6 / 8
Feedback:
The overlap argument is right and clearly put, and the sloppy quorum is
a valid stale case. Missing: how the reader picks the newest value
(version numbers), and the second stale case the question asked for,
such as concurrent writes or a write that succeeded on fewer than w
replicas.
```

## Scoring

The app scores the choice questions when an attempt is finished. It uses the rule in the
test's `Choice scoring` field, or else its own default, as it stood when the attempt
started. The answers file states that rule in its own `Choice scoring`, and `ntest.py`
and the rater score by it, so an attempt keeps its scores when the default changes.

A rule has three settings:
- `right`: what each right option you chose counts, above 0;
- `wrong`: what each wrong option you chose counts, 0 or below;
- `floor`: the lowest share of its points a question can score, 0 or below, or `none`
  for no limit.

An option you left alone counts nothing. A question's share is what its chosen options
count, out of what all its right options would count, and its score is that share of its
points. With R the right options you chose, W the wrong ones you chose, and C the right
options the question has:

```
share = (R × right + W × wrong) / (C × right), raised to floor if it is below it
score = points × share
```

`single` (a/b/c/d) questions are scored the same way, with C = 1.

**The default** is `right 2, wrong -1, floor -1` (agreed 2026-12-09): each right option
you choose earns 2, each wrong one costs 1, and no question scores below minus its
points. So:
- an a/b/c/d question scores its points when right, minus half its points when wrong,
  and 0 when left blank. A blind guess among four options loses an eighth of the points
  on average, and a guess between the last two wins a quarter;
- in a multiple-choice question, each wrong tick costs half what a right tick earns.
  Ticking every option scores half the points when half the options are right, and
  below 0 when fewer than a third are.

| Question | Right options | You chose | Counted | Score |
|---|---|---|---|---|
| `multiple`, 2 points | a, c | a, c | 2 + 2 = 4 of 4 | 2 |
| | a, c | a | 2 of 4 | 1 |
| | a, c | a, c, d | 2 + 2 - 1 = 3 of 4 | 1.5 |
| | a, c | a, b, c, d | 2 + 2 - 1 - 1 = 2 of 4 | 1 |
| | a, c | a, b | 2 - 1 = 1 of 4 | 0.5 |
| | a, c | none | 0 of 4 | 0 |
| | a, c | b | -1 of 4 | -0.5 |
| | a, c | b, d | -1 - 1 = -2 of 4 | -1 |
| `multiple`, 2 points, six options | a | b, c, d, e, f | -5 of 2: share -2.5, raised to the floor, -1 | -2 |
| `multiple`, 2 points | a, b, c | a, b | 2 + 2 = 4 of 6 | 1.33 |
| `single`, 1 point | b | b | 2 of 2 | 1 |
| | b | a | -1 of 2 | -0.5 |
| | b | none | 0 of 2 | 0 |

Other rules a test can set:

| `Choice scoring` | What it does |
|---|---|
| `right 2, wrong -1, floor none` | The default without its floor: a question goes as low as its wrong ticks take it |
| `right 2, wrong -1, floor 0` | No question scores below 0 |
| `right 1, wrong -1, floor 0` | Right minus wrong, never below 0, so a wrong a/b/c/d pick scores 0 (the first draft's rule) |

**Open questions** are scored by the rater, from 0 to their points, in steps of 5% of the
points. The rule doesn't apply to them.

**Rounding.** Scores are rounded to two decimals, halves away from zero (0.125 becomes
0.13, and -0.125 becomes -0.13), and totals add the rounded scores. Percentages are
rounded to one decimal the same way. The arithmetic is decimal, not binary floating
point, so no half is rounded the wrong way.

The app shows scores in TopCoding's colors, as it does for assessments: a question at 80%
of its points or more is green, at 50% or more amber, and below that red. A total of 80%
or more is green, 65% or more amber, and below that red. The clock has its own colors:
the brackets.

## Checking files: `ntest.py`

```
python3 ntest.py check FILE                         any of the three kinds
python3 ntest.py check RESULTS --against ANSWERS    a results file, against its answers file
python3 ntest.py score ANSWERS                      each choice question's score, and the sum
python3 ntest.py score POINTS FRACTION              an open question's score: the fraction to 5%, times the points
python3 ntest.py template ANSWERS                   a results file to fill in, on standard output
python3 ntest.py finalize RESULTS                   writes its Total score from the questions' scores
python3 ntest.py new-id "TITLE"                     a new Test ID
python3 ntest.py stats TEST                         questions by type, points, suggested
                                                    times against the target, and how the
                                                    right letters are spread
```

- `check` prints, for example,
  `OK: test, 12 questions (8 single, 2 multiple, 2 open), 20 points, target 25 min`, and
  exits with status 0; with `--against`, it adds `, and they fit the answers`. For a file
  with an error, it prints the error on standard error, in the same words as the app's
  Import, and exits with status 1; an error in the answers file starts “The answers file
  has an error:”. Bad arguments, a file that can't be read, and a file of the wrong kind
  for the command exit with status 2.
- `template` writes every question with `Score:` filled in for the choice questions (from
  the answers file), and `Score: ? / 2` for the open ones. Every question short of full
  marks, and every open one, gets an empty `Feedback:`, and the file an empty `Summary:`.
  `Total score` is `? / 12` until `finalize`, unless every question is a choice question.
  `check` refuses a file with a `?`, an empty `Feedback:` or an empty `Summary:` left in
  it: fill each in, or remove the label.
- `finalize` refuses a file with a question still to score. It writes the file again in
  the form writers use.
- `score` and `template` score by the answers file's `Choice scoring`, so they give the
  app's scores, whatever the app's default is now.
- In the app's source, the same module runs as `python3 -m notterizmus.custom_test_txt`.

## Errors

An error names the line (counted from 1) and the question, says what is wrong, and where
it helps, how to put it right:

- `Line 3: the line after the title's underline should give the format, such as “Format: notterizmus-test/1”; this isn't a Notterizmus test file`
- `Line 41, question 3: “Correct: e”, but the options only go from a to d`
- `Line 88, question 5: an open question needs a “Sample answer:”`
- `Line 57, question 3: a multiple-choice question must leave at least one option wrong`
- `Line 10: “Choice scoring: right 2, wrong 1, floor -1”, but a wrong option must count 0 or less, such as “wrong -1”`
- `Line 29, question 2: the results give 1 / 1, but your choice a was wrong (the answer is b), which scores -0.5 / 1`
- `This file was made by a newer version (notterizmus-test/2); update Notterizmus to import it`

A missing part is reported at its question's `Question N` line, and a missing header
field at the `Format:` line. An error about the whole file, such as a newer version,
names no line.

A file is read whole, and the first error is reported, looking in this order: the title
and the header, then each question in turn (a part that isn't allowed, a part that is
missing, then the rest), and last the times, scores, sums and totals, in the order of
their rules here. A results file is checked on its own first, then against its answers
file; the lines named are still the results file's.

Every rule has a file that breaks it in Notterizmus's source, in
`tests/fixtures/custom_tests/invalid/`. The `expected.json` there gives the exact error
each one causes. Where a rule's words depend on the kind of question or file (“an a/b/c/d
question needs…”, “a multiple-choice question needs…”), the file shows one form, and
`tests/test_custom_test_txt.py` checks the others.

## File names

| Kind | Name |
|---|---|
| Test | `<Title> - test.txt` |
| Answers | `<Title> - answers <YYYY-MM-DD HHMM>.txt`, stamped with the attempt's start in local time |
| Results | `<Title> - results <YYYY-MM-DD HHMM>.txt`, with the same stamp as the answers it rates |

A character that a file name can't have (`/`) is replaced by `-`. The app reads files
whatever their name.

## Versions

Each kind has its own version: the number after the `/`. A reader of version 1 reads only
files of version 1, and refuses a higher number with "made by a newer version".

Within a version, a new field (`Name: value`) may be added to the header or to the field
part of a question; older readers keep it and write it back. A new block, a new question
type, or a change of meaning needs a new version. Added within version 1: an answers
file's `Assessment` and `Revealed`, for practice of an assessment.

## Grammar

```
file          = [BOM] *blank-line title rule-equals header *(blank-line / preamble-block) 1*200question
title         = text-line                         ; not blank, at most 200 characters
rule-equals   = 10*"=" EOL
header        = format-field *field blank-line
format-field  = "Format:" SP "notterizmus-" kind "/" 1*DIGIT EOL
kind          = "test" / "answers" / "results"
field         = name ":" SP value EOL             ; name: no ":"; value: not empty
preamble-block = label ":" EOL text               ; Instructions, or Summary in results files
question      = heading rule-dashes *(blank-line / field / block)
heading       = "Question" SP 1*DIGIT EOL         ; 1, 2, 3… in order
rule-dashes   = 10*"-" EOL
block         = label ":" EOL text
text          = 1*text-line                       ; not all blank; up to the next part, question, or the end
EOL           = LF / CR LF                        ; the last line may lack one
```
