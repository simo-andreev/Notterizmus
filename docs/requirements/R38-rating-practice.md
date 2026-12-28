# R38 — Rating assessment practice

Requirements and development plan, written 2026-12-18. Status: **agreed** 2026-12-18,
with every default ([Agreed answers](#agreed-answers)). Phase 1, the spike, is done: it
ran the same day ([findings](#findings-2026-12-18)), you agreed both of its
[proposals](#proposals-from-the-spike), and on 2026-12-19 the rater was recalibrated on
17 graded reports to TopCoding's grading since December 2026
([Calibration](#calibration-2026-12-19)), after which you agreed with the two drafts'
scores. [Phase 2](#phase-2-practice-files-and-their-results), practice answers files and
their results, is done too (2026-12-19), and so are
[phase 3](#phase-3-the-raters-practice-rules-and-steady-scores), whose three ratings per
file call for S5's two ratings and their mean,
[phase 4](#phase-4-seeing-practice-scores), the practice scores,
[phase 5](#phase-5-rate-with-claude), Rate with Claude…, and
[phase 6](#phase-6-docs), the docs. Phases 2–6 were in 1.14.1,
uploaded on 2026-12-21, whose build failed in the PPA (1.14.0 was never uploaded);
1.15.0, which fixes that, is prepared (2026-12-28), not yet uploaded. Left: the check by hand once per release that changes
the rater (Tests). R38 grew out of R37d (rate from
the app). On 2026-12-18 you chose
to run the rater through Claude Code without a window (`claude -p`), and said that
scoring assessment practice is the main point. R37d is folded in here. Roadmap entry:
[ROADMAP.md → R38](../../ROADMAP.md#practicing-assessments).

## Summary

Your practice attempts at TopCoding assessments (R35) get scores. Claude rates each
answer out of 1, as TopCoding's grader does, against the report's sample answer. It
says what was missing and sums up what to learn. Each practice score is shown beside
TopCoding's score for your original answer, so you can see what you've learned since.

A rating starts in one of two ways:
- **Rate with Claude…**: after you OK it, the app runs Claude Code without a window,
  with the `notterizmus-tests` plugin's rater, and imports the results itself.
- **By hand**: Export Answers… or Copy Answers, rate the file in Claude, then Import the
  results. This is how custom tests are rated today.

Custom-test attempts get Rate with Claude… too, from the same code.

```
practice attempt ──▶ answers file: open questions, 1 point each, the sample answers as the key
                          │
        Rate with Claude… (claude -p)   or   by hand in Claude
                          │
                    results file ──▶ checked ──▶ kept with the attempt ──▶ scores shown
```

An attempt's scores (made up):

```
Design a Rate Limiter · practice of 18 Dec, 10:40 · 3.45 / 4 (86%), 4 of 19 questions

 Q   Practice   Original
 3   0.9        0.7        Missing: what happens to a request when the bucket is empty
 5   0.95       0.95
 8   0.7        0.5        Missing: sliding window counters; why fixed windows burst at the edges
11   0.85       —          changed after Reveal: not counted
14   0.9        0.7        …
```

## Why

- Practice has no score today. Finish Attempt keeps your answers, and Earlier Attempts
  shows them beside the sample answer, but you judge them yourself. You asked for the
  last score next to each question on 2026-11-26 (R35b). It was done without a score,
  because the app didn't grade.
- The rater's bands were calibrated on TopCoding's grades of your own reports. R37's S9
  sets the target: within 0.1 of TopCoding's score per question, on average. So a
  practice score is on the same scale as the original, and the two can be compared.
- The rater, its checker and the app's import of results already exist (R37). A practice
  attempt only has to be written as an answers file, and its results kept and shown.
- Rating by hand takes four steps across two apps. Running Claude Code without a window
  removes them. It needs no network code and no keys in the app, and it uses your Claude
  Code sign-in. Four other ways were compared on 2026-12-18:
  - the hand route, made smoother;
  - the Claude API called by the app;
  - a local model;
  - Claude Code reading the tests folder itself.

  The API is the way to go if the app ever reaches people without Claude Code. It shares
  R31's open questions about providers and keys.

## Before starting

R37's phase 6 still waits on one check: that you agree with the scores of one of your
real custom-test attempts. The spike (phase 1) adds two of your real practice attempts,
rated by hand. Rating from the app comes only after you agree with those scores.

## Terms

- **Practice attempt**: a finished attempt at an assessment (R35), kept in
  `attempts/<finished>Z.json` in the assessment's folder.
- **Original score**: TopCoding's score for your original answer, in the report.
- **Practice score**: the rater's score for an answer in a practice attempt, out of 1.
- **Attempt score**: the practice scores of an attempt added up, over the questions it
  counts (D4, D5).
- **Changed after Reveal**: an answer whose text changed after you revealed its sample
  answer (P7). Revealing after you've written it, to compare, doesn't count.
- **Claude Code**: the `claude` command (2.1.220 on this computer on 2026-12-18).
- **Run**: one rating that the app starts.
- **Run folder**: a new private folder for each run. It holds the answers file, and the
  skill writes the results there. It is Claude Code's working folder and the only folder
  of yours that it is given.

## Decisions

### Rating practice

| # | Decision | Why |
|---|---|---|
| D1 | **Practice attempts use the custom tests' formats.** A practice attempt is written as a `notterizmus-answers/1` file of open questions, 1 point each, with the report's sample answers as the key. It is rated into a `notterizmus-results/1` file. The rater's `topcoding_to_answers.py` already does this for your original answers. | The rater, `ntest.py` and the app's results import work unchanged. With 1 point per question, the rater's steps of 5% are TopCoding's steps of 0.05. |
| D2 | **The rater rates blind.** The answers file leaves out your original answer, its score and TopCoding's feedback. | The old grade must not pull the new one. The app puts the two side by side itself. |
| D3 | **Two new fields, still version 1.** The header gets `Assessment` (the report's title and when it was completed), which marks the file as a practice attempt. A question whose answer you changed after its Reveal gets `Revealed: yes` (P7). | The rater has to know it is rating practice (D4, D5). The format allows new fields within a version, and older readers keep them. |
| D4 | **A question you didn't answer wasn't practised.** It scores 0, gets no feedback, and is left out of the attempt score: "4.3 / 5 (86%), 5 of 19 questions". | You often practise a few questions at a time. A total over all 19 would mostly say how many you skipped. |
| D5 | **An answer changed after its Reveal is rated, marked "changed after Reveal", and left out of the attempt score. An answer revealed only after you wrote it counts like any other.** | You reveal after writing, to compare (spike finding 6), and that says nothing against the answer. One written or changed after seeing the sample says little about what you remember. Changed 2026-12-18 from the spike's [proposal 1](#proposals-from-the-spike); it first left out every revealed question. |
| D6 | **Two ways to rate**: Rate with Claude… (W), and by hand (Export Answers…, Copy Answers, Import). | The hand route needs no Claude Code, and covers the packages that can't start it (D11). It ships first (phase 4). |
| D14 | **The rater matches TopCoding's grading since December 2026** (your choice, 2026-12-19). | TopCoding's grading got stricter in early December 2026: its feedback became one line ("to complete it, add…"), it checks the sample's points one by one, and it rarely gives full marks. A practice score then says what TopCoding would give the answer today. Reports graded before December were about 0.08 kinder per question, so for one of those a practice score sits about that much below the original score for an answer of the same quality ([Calibration](#calibration-2026-12-19)). |

### Running Claude Code

| # | Decision | Why |
|---|---|---|
| D7 | **The app starts Claude Code; it never calls a model or opens a connection itself.** R37's D10 now says: "The app never opens a network connection. It may start Claude Code to rate an attempt, with your OK each time (R38)." | It keeps what D10 was for: no network code, no keys and no accounts in the app ("Not planned" in ROADMAP.md). |
| D8 | **Your OK every time** (W1), naming what is sent and where. | As R37d was written. |
| D9 | **The app brings its own copy of the plugin** and passes it with `--plugin-dir`, rather than using a plugin you installed. | The skill's `ntest.py` is a copy of the app's `custom_test_txt.py`, so it reads and writes exactly the formats that this version of the app reads. An installed copy may be older or newer. |
| D10 | **No `--bare`.** In that mode Claude Code accepts only `ANTHROPIC_API_KEY`, never your sign-in (its `--help`, checked 2026-12-18). The run is narrowed another way (W3): its own empty folder, only the tools the skill needs, and a refusal for anything else. | It keeps rating on your plan rather than on a separately billed API key. |
| D11 | **Only where the app can start Claude Code**: the PPA package and a source checkout. A strict snap (R17) or a Flatpak (R21) can't run programs from your home folder. There, Rate with Claude… isn't shown, and rating by hand still works. | Strict confinement is decided (`snap/snapcraft.yaml`). Running host programs from a Flatpak needs a permission Flathub discourages. |
| D12 | **One run at a time, owned by the app, not by the window.** Closing Tests and Assessments doesn't stop a run; quitting the app asks first. | A rating takes minutes, so you may close the window meanwhile. |
| D13 | **Results from a run go through Import's checks** (R37's G1 and G2, and K2 below). | A run can't store anything that Import would refuse. |

## Requirements

### Practice answers files (P)

- **P1** `assessments.answers_doc(assessment, attempt)` builds a practice attempt's
  answers file, as `custom_tests.answers_doc` does for a test. It holds:
  - in the header:
    - `Test ID` (P2) and `Attempt ID` (P3);
    - `Attempt number`: the attempt's place among your attempts, oldest first;
    - `Assessment`, for example
      `Design a Rate Limiter, completed 2026-11-23 19:05:51` (D3), the time as the report
      gives it, without an offset, or the title alone when it can't be read;
    - `Language`: the linked chapter's, as the spell checker tells it; left out when
      there is none;
    - `Book` and `Chapters`: the linked chapter's;
    - `Started` (when the attempt was first saved), `Finished` and `Time spent`;
    - `Time bracket: none`, since practice has no clock;
    - `Exported` and `App`;
  - `Instructions`: "A practice attempt at a TopCoding assessment. Each question is
    worth 1 point, as on TopCoding. A question without an answer wasn't practised.";
  - for each question:
    - `Type: open` and `Points: 1`;
    - `Revealed: yes` if you changed it after its Reveal (D3, P7);
    - the prompt;
    - `Your answer`: the practice answer, or `none`;
    - the report's sample answer.
- **P2 Test ID.** It is built from three parts and cut to 80 characters:
  - `topcoding-`;
  - the title's slug in Latin letters and digits, left out when there is none (as with
    a Bulgarian title);
  - 8 hex digits of the SHA-256 of the assessment's folder name.

  For example `topcoding-design-a-rate-limiter-3f9c0a71`. It stays the same for an
  assessment, through Replace too, since the folder stays.
- **P3 Attempt ID**: the attempt's `started` in UTC, to the second, as for tests (its
  `finished` when it has none). If two of an assessment's attempts have the same, the
  later one by file name gets one second more, as `attempts/` names do.
- **P4 Which attempts can be rated**: your own finished attempts. Drafts kept from
  another computer and answers set aside in a merge (`ELSEWHERE`, `MERGED`) are left
  out, as `last_attempt` leaves them out.
- **P5** A question without a sample answer can't be rated, because the format requires
  one. For an attempt at such a report, Export Answers… and Rate with Claude… say which
  question it is. Every report so far has a sample answer for every question (both
  fixtures: 19 of 19).
- **P6** **Export Answers…** and **Copy Answers** for a practice attempt, from its row in
  Practice Scores (V1) and from its results (V2). They work as R37's E1 and E2 do for
  tests: the same file names, and the same remembered folder (`answers_folder`).
- **P7 Reveal times** (agreed 2026-12-18, the spike's proposal 1). An answer records when
  it was first revealed, as `revealed_at` beside `edited` in the attempt's JSON:
  - `write_draft` dates a Reveal as it dates an edit: the save that first stores an
    answer as revealed sets its `revealed_at` to that save's time;
  - Reveal saves the draft at once, so text typed before a Reveal is saved with it, and
    text typed after it comes in a later save;
  - an answer is changed after its Reveal when it was edited later than it was revealed
    (`edited` after `revealed_at`). A Reveal can't be taken back, so a later edit is a
    change to its text;
  - an answer revealed by an older version has no reveal time and isn't marked. If this
    version later changes its text, that change came after its Reveal: the answer gets
    its last edit time before the change (or the attempt's start) as its reveal time, and
    is marked. This covers drafts in progress, such as the two the spike rated;
  - older versions keep the field, as they keep any answer field they don't know
    (`Answer.extra`), and a merge of drafts (R35e) carries it with its answer.

  Finished attempts made before this have no reveal times, so nothing in them is marked.

### Keeping practice results (K)

- **K1** A practice attempt's results are kept in its assessment's folder, as a test's
  are:
  - `results/<attempt>.txt`, byte for byte, then `results/<attempt>.json` (the total,
    the scores, the sha256 and the source), where `<attempt>` is the attempt file's
    name;
  - new results for an attempt that is rated already move the earlier pair to
    `results/earlier/` first (R37's G4).

  An older version of the app ignores the `results` folder.
- **K2** Import… (a file, a drop, or Paste Test or Results) finds a results file's
  attempt among tests and assessments alike, by its Test ID (P2) and Attempt ID (P3). It
  checks the file against the answers file rebuilt from the attempt, with R37's G2
  checks, as R37's D11 does for tests. Results whose assessment or attempt is gone are
  refused, naming which.
- **K3** Results imported by hand get R37's G3 confirmation, worded for practice: "4.3 /
  5 (86.0%) on 5 of 19 questions for your practice of 18 Dec, 10:40 at “Design a Rate
  Limiter”", naming the questions changed after Reveal that it doesn't count. Results for
  a rated attempt ask Replace (R37's G4), with the earlier attempt score.
- **K4** **Remove Results**, in the results' menu (V2), moves them to the Trash, with
  Undo (R37's G6).
- **K5** Results are in the assessment's folder, so moving the assessment to the Trash
  takes them with it, and Undo brings them back.

### Seeing practice scores (V)

- **V1 Practice Scores…**, in the practice page's menu beside Earlier Attempts…, lists
  your finished attempts, newest first. Each row shows:
  - when the attempt was finished;
  - how many questions you answered;
  - the attempt score in TopCoding's colors, or "not rated", or "rating…" during a run.

  A row's menu has Rate with Claude…, Export Answers… and Copy Answers.
- **V2 An attempt's results**, opened from its row. It shows the attempt score, then each
  practised question:
  - your answer;
  - its practice score beside the original score (V7);
  - the feedback;
  - "changed after Reveal" where D5 applies.

  The questions you didn't answer are listed together at the end as "not practised".
  The summary (what to learn) comes last. Its menu has Rate Again with Claude…, Export
  Answers…, Copy Answers and Remove Results.
- **V3 Earlier Attempts** (one question's attempts) shows each attempt's practice score
  for that question, and the feedback under its answer.
- **V4 The question list**: R35b's line gets its score, as you asked on 2026-11-26:
  "Last time: 0.9 · 42 words". It is shown once your last attempt is rated, and is
  colored as in V6.
- **V5 The Tests and Assessments list**: an assessment's row adds "practice 86%", from
  its last rated attempt, as a test's row shows "last 59.2%".
- **V6 Colors.** Practice scores use TopCoding's colors (`result_category`: green from
  0.8, amber from 0.5). Attempt scores use those of a final result (`final_category`:
  green from 80%, amber from 65%). The color button turns them off, as it does for the
  original scores.
- **V7** The original scores stay hidden on the practice page until Reveal or the eye
  buttons, as now. An attempt's results (V2) show them beside the practice scores
  (agreed answer 5).
- **V8** After Finish Attempt, the toast offers **Rate**: "Attempt finished. Its answers
  are in Earlier Attempts; this one starts blank." It opens W1.
- **V9** Where the app says that an earlier answer was revealed (Earlier Attempts' "142
  words · revealed", and R35b's "Last time: 42 words · revealed"), it says "changed after
  Reveal" instead, and only for an answer that P7 marks. Since you reveal after writing,
  "revealed" alone would be on nearly every answer. The practice page still shows which
  questions of the attempt in progress you've revealed.

### The rater skill and the plugin (S)

- **S1 Practice.** The rater's `SKILL.md` gets rules for a file whose header has
  `Assessment` (D3–D5):
  - a question with `Your answer: none` scores 0, gets no feedback and is left out of
    the summary;
  - a question with `Revealed: yes` is scored as written, and the summary names those
    questions as changed after seeing the sample answer;
  - no advice on time, since practice has no clock;
  - anchors for the two cases whose scores moved between the spike's ratings: an answer
    that breaks off unfinished, and an answer one side point short of full marks. Their
    values come from your graded TopCoding reports, as the bands' did (R37's S9). Done
    2026-12-19 in plugin 0.2.1, with the bands recalibrated to D14
    ([Calibration](#calibration-2026-12-19)).
- **S2 Run from Notterizmus.** When the prompt says so, the skill:
  - saves the results as `results.txt` in the working folder;
  - asks no questions and shows no table;
  - ends with one line, `RATED` or `NOT RATED: <reason>`;
  - works out scores with the checker's new `score POINTS FRACTION` command, which
    prints the score rounded to 5% of the points (`score 8 0.7` prints `5.6`), in
    place of `python3 -c`, which a run refuses (spike finding 3).
- **S3** The format doc and its copies in the skills gain `Assessment` and `Revealed`
  (D3), and `custom_test_txt.py` reads and writes them. The plugin goes to 0.3.0
  (`test_plugin` keeps the versions equal).
- **S4** The app ships the plugin. The Debian package installs `claude/notterizmus-tests`
  as `/usr/share/notterizmus/claude/notterizmus-tests`, beside the app's own package. The
  app finds the plugin by its own package's folder, so it works in the package and in a
  source checkout alike. A unit test checks that the shipped `ntest.py` is the app's
  `custom_test_txt.py`.

- **S5 Steady scores** (agreed 2026-12-18, the spike's proposal 2). Rated three times,
  a practice file's attempt scores stay within 2 percentage points of each other, and
  each question's scores within 0.1. For tests, R37's S9 (5% of a question's points)
  still holds. In the spike, the attempt scores were within 1.5 points, but 3–4 of 14
  questions moved by more than 0.05, by up to 0.3. Phase 3 checks S5 on the golden
  practice file and your two drafts. If S1's anchors don't bring the scores within it,
  Rate with Claude… rates a practice attempt twice and keeps the mean:
  - each question gets the mean of its two scores, rounded down to a step of 0.05
    where it falls between two;
  - its feedback is the lower score's, or the first rating's when they're equal; the
    summary is the first rating's;
  - the app writes the combined results file, which goes through K2's checks;
  - W1 says it rates twice, at twice the time and usage; W4 shows which rating is
    running; W6's timeout counts for each.

### Finding Claude Code (F)

- **F1** The command is `claude` on `PATH`, then `~/.local/bin/claude` (where its
  installer puts it, which a desktop launcher's `PATH` may lack). A new `[rater]`
  section of the rules file can name another: `command = "claude"`.
- **F2** **Rate with Claude…** is offered for a practice attempt (V1, V2, V8), and for a
  finished custom-test attempt with open questions, in its review's menu beside Export
  Answers…. It isn't shown under D11.
- **F3** When the command isn't found, Rate with Claude… says so: "Claude Code isn't
  installed. Install it from claude.com/claude-code, or use Export Answers… and rate the
  file in Claude."
- **F4** Before each run, `claude auth status --json` (on `WORKER`) tells whether you're
  signed in. If you aren't: "Claude Code isn't signed in. Run `claude auth login` in a
  terminal, then try again." The app reads only whether you're signed in and the
  account's email to show in W1. It never reads tokens or Claude Code's own files. The
  status can say you're signed in when the session has expired (spike finding 4), so
  W9 also catches a sign-in that fails during the run.
- **F5** `claude --version` is written to the log with each run. The spike sets the
  oldest version that has every option W3 uses. An older one is refused, with the
  version needed.

### A run (W)

- **W1 The OK.** A dialog, *Rate This Attempt with Claude?*: "Claude Code will rate your
  5 answers as <account>. It sends the questions, the sample answers and your answers to
  Claude. A rating takes a few minutes and counts toward your Claude plan's usage."
  Buttons: **Cancel** and **Rate**. For an attempt that is rated already, it adds "It is
  rated already, 86% on 18 Dec, 11:02. The new results replace these, and those are
  kept." and the button reads **Rate Again**.
- **W2 The run folder.** It is made with mode 700 under `$XDG_RUNTIME_DIR/notterizmus/`,
  else the cache folder, and named `rate-<random>`. The answers file is written there as
  `answers.txt`, as Export Answers writes it. Nothing from the notes folder is given to
  Claude Code: no `--add-dir`, and the run folder is its working folder.
- **W3 The command**, as the spike ran it on 2026-12-18. It is started with
  `Gio.Subprocess` in its own process group, in the run folder, with stdin from
  `/dev/null` (otherwise Claude Code waits 3 s for input):
  ```
  claude -p <prompt>
    --plugin-dir <the app's plugin>                   (D9, S4)
    --tools Bash,Read,Write,Edit,Skill                (built-in tools: these only)
    --allowedTools "Bash(python3 <the plugin's ntest.py, by its exact path> *)"
                   "Bash(date *)" "Read(./**)" "Read(//<the plugin's folder>/**)"
                   "Edit(./**)" "Skill(notterizmus-tests:notterizmus-test-rater)"
    --permission-mode dontAsk                         (anything else is refused, not asked)
    --strict-mcp-config                               (no MCP servers)
    --no-session-persistence
    --output-format stream-json --verbose             (the init message, then the result)
    [--model <rules: [rater] model>]
  ```
  `Edit(./**)` covers Write and Edit, in the run folder only. The checker is allowed by
  its exact path only (spike finding 3). The app checks that the init message lists the
  plugin `notterizmus-tests` at the app's own version.

  The prompt:

  > Rate the attempt in answers.txt with the notterizmus-test-rater skill. This is a run
  > from Notterizmus: nobody reads this chat, so ask nothing. Save the results as
  > results.txt in this folder, show no table, and end with one line: RATED, or NOT
  > RATED: <reason>. This run allows only two commands, run from the current folder
  > exactly in this form, without cd and without quotes around the path: `python3
  > <ntest.py> check|template|finalize|score …` (template's output may go to results.txt
  > with >) and `date …`. Anything else is refused. Create, copy or delete no file but
  > results.txt.

  The spike's prompt also carried S1's practice rules, which move into the skill.
- **W4 Progress.** Where the score will show (the attempt's row in V1, its results in V2,
  or a test's review): a spinner, "Rating with Claude… 1:12", and **Cancel**. The rest of
  the app works as usual.
- **W5 Cancel** stops the process group (SIGTERM, then SIGKILL after 5 s). Nothing is
  stored. A toast says "Rating cancelled".
- **W6 Timeout**: `[rater] timeout_minutes = 10`. Past it, the run is cancelled as by
  W5, and the app says "Claude Code didn't finish rating in 10 minutes".
- **W7 One at a time** (D12). While a run is going, Rate with Claude… on any other
  attempt says "Another attempt is being rated". Practising and taking tests aren't
  blocked. Results for a test that arrive while one of its attempts is in progress are
  stored and stay hidden until it is finished, as an import's are today (R37's D5).
- **W8 Quitting** with a run going asks *Stop Rating?* (**Keep Rating** or **Quit**).
  Logging out stops the run without asking, since there is no time to ask.
- **W9 Errors**, said in words (as RV14 did for files):
  - not installed (F3), not signed in (F4), or too old (F5);
  - the sign-in expired: the result says "Failed to authenticate" (spike finding 4).
    "Claude Code's sign-in has expired. Run `claude auth login` in a terminal, then try
    again.";
  - a usage limit reached, with the time Claude Code gives, if it gives one;
  - "Claude Code stopped without rating", with its last message;
  - results that don't fit (R37's G2 reason, naming the question).

  Asked 2026-12-28: where a `claude` command puts it right (`auth login`, `update`),
  **Open Terminal** opens the default terminal with the command typed, not run, and the
  message stays. **Try Again** asks W1 again for the same attempt; an attempt that isn't
  rated also has a Rate button in Practice Scores, its results page and a test's review.

  A run has failed when its result has `is_error: true`, whatever its `subtype` says.
  The log gets the exit status, the duration, the turns and Claude Code's last message,
  but never the answers or the results.

### Bringing the results back (B)

- **B1** When the run ends with `results.txt` in the run folder, the app reads it as it
  reads an imported file, with K2's checks. Its source in the `.json` is "Claude Code
  <version>", plus the model when one is set.
- **B2** For an attempt that wasn't rated, the results are stored without the
  confirmation (K3), since you asked for them in W1. A toast says "Rated: 4.3 / 5
  (86%)", with **Show**, which opens them. For an attempt that is rated already, they
  replace the earlier results, which are kept (K1). You agreed to that in W1.
- **B3** Results that fail the checks aren't stored. The file is kept as
  `rate-failed-<stamp>.txt` in the state folder, the last five only. The error dialog
  has **Show File**.
- **B4** The run folder is removed after every run, however it ended.

### Non-functional (N)

- **N1** The app imports no network module (`urllib.request`, `http.client`, `socket`,
  `ssl`). A unit test checks this.
- **N2** The main loop never waits on a run. Starting it, reading its output and waiting
  for its end are asynchronous (`Gio.Subprocess`'s `communicate_utf8_async`). Writing
  answers files and reading results happen on `WORKER`.
- **N3** Only the app writes in the notes folder: the stored results.
- **N4** All of the run's logic is GTK-free, in a new `notterizmus/rating.py`: finding
  the command, building its arguments, the run folder, reading Claude Code's JSON
  summary, and turning failures into W9's messages.
- **N5** Practice answers files, their IDs and their results (P, K) are GTK-free, in
  `assessments.py`, as tests' are in `custom_tests.py`.

## Tests

- **Unit**:
  - golden practice files in `tests/fixtures/`: the answers file of an attempt at the
    rate-limiter report, with blank questions, revealed ones and one changed after its
    Reveal, written byte for byte by `answers_doc`, and a results file for it;
  - Test IDs: a Latin title, a Bulgarian one and a very long one;
  - Attempt IDs, two with the same start included;
  - keeping, replacing and removing results (K1–K5), and Import finding a practice
    attempt (K2);
  - attempt scores with blank questions, revealed ones and ones changed after their
    Reveal (D4, D5);
  - reveal times (P7): a Reveal's save dates it; text saved with the Reveal isn't
    marked, a later change is; an answer revealed without a time isn't marked until
    its text changes; the field survives a round trip, an older version's fields
    (`extra`) and a merge of drafts;
  - S5's combined results, if phase 3 calls for them: means, rounding, which feedback
    is kept;
  - the run: its arguments for each setting, the JSON summaries the spike recorded
    (success, a usage limit, a refused tool) kept as fixtures, every W9 message, B3's
    last five;
  - S4 and N1.
- **UI**:
  - Practice Scores, an attempt's results, Earlier Attempts' scores, the question
    list's line and the list row, with V9's labels;
  - Reveal saving the draft at once (P7);
  - Export Answers… and Copy Answers for practice, and importing practice results by
    hand;
  - Rate with Claude…, with a fake `claude` (`tests/fixtures/fake-claude`, a Python
    script named by the rules file's `command`). It can write the golden results, write
    results that don't fit, exit without results, hang (for Cancel and the timeout),
    report a usage limit, or report that you aren't signed in.

  The suites never run the real Claude Code.
- **By hand**: the spike's ratings (phase 1), and S5's three ratings of each practice
  file (phase 3). Then, once per release that changes the rater, rate the three eval
  answers files and one practice attempt from the app. The eval files' scores must be
  within 5% of a question's points of a run by hand (R37's S9); the practice attempt's
  within S5's limits.

## Phases

| # | Phase | Size | Release |
|---|---|---|---|
| 1 | Spike: two real practice attempts rated by hand, and W3's command | S | |
| 2 | Practice answers files, their IDs, the two new fields, reveal times, keeping results, Import (P1–P5, P7, K, S3) | M | |
| 3 | The rater's practice rules, anchors and run section, checked for steady scores (S1, S2, S5), plugin 0.3.0 | S | plugin |
| 4 | Seeing practice scores, and rating them by hand (V, P6) | M | yes: scores by hand |
| 5 | Rate with Claude…: `rating.py`, the shipped plugin, the run in the window, for practice and tests (S4, F, W, B) | M | yes |
| 6 | Docs: README, FEATURES, PROJECT_CONTEXT, the Getting Started chapter if it mentions rating | S | with 5 |

Phase 4 brings the main point, scored practice, before the app can start Claude Code.

### Phase 1: Spike (S)

1. **Your practice, rated.** Turn two of your real practice attempts into answers files
   with a short script (P1's fields, made from `topcoding_to_answers.py`). Rate them with
   the plugin in Claude Code, with S1's rules given in the prompt. Do you agree with the
   scores, and with how they sit beside the original ones?
2. **The command.** Does `-p` with `--plugin-dir` and W3's prompt run the rater skill
   every time? Is `${CLAUDE_SKILL_DIR}` set for a plugin loaded this way?
3. **Narrowing the run while keeping your sign-in.** Do `--tools`, the `--allowedTools`
   patterns for `ntest.py`, `--permission-mode dontAsk` and `--strict-mcp-config` work
   together? Do your user settings (hooks, `~/.claude/CLAUDE.md`, memory) still load,
   and does `--setting-sources` turn them off without losing the sign-in? Check that the
   run can't read outside the run folder and the plugin.
4. **What comes back.** What does `--output-format json` return on success, when a usage
   limit is hit, and when a tool is refused? What does `claude auth status --json` hold?
5. **Time and stability.** How long does a rating take, in how many turns, with Claude
   Code's default model and with `opus`? Does a second run on the same file stay within
   R37's S9 (5% of a question's points)?

This uses your plan: about 10 ratings. Done when you agree with the two attempts'
scores, and a short script rates the golden answers file with W3's command, its results
passing `ntest.py check --against`. W3 is then updated with what was found.

**Done 2026-12-19.** It ran on 2026-12-18, and you agreed both proposals below the same
day. On 2026-12-19 the two drafts were rated again with the recalibrated rater (plugin
0.2.1, [Calibration](#calibration-2026-12-19)), and you agreed with their scores.

#### Findings (2026-12-18)

Claude Code 2.1.220 was started as the app would start it: a clean environment, a new
folder per run, stdin from `/dev/null`. Nothing in the notes folder was changed. A
scratch script wrote the answers files with P1's fields, leaving `Revealed` out
(finding 6).

No practice attempt is finished yet, so the spike rated the two drafts in progress, read
only: Design a Rate Limiter (14 of 19 questions answered) and Design Google Drive (5 of
15). Then it rated the golden `replication.answers.txt`.

| Run | Model | Time | Turns | Cost¹ | Refused |
|---|---|---|---|---|---|
| Rate Limiter, first command | `claude-sonnet-5` (the default) | 127 s | 18 | $0.57 | 2 |
| Google Drive, first command | `claude-sonnet-5` | 323 s | 29 | $1.59 | 7 |
| Rate Limiter, final command | `claude-sonnet-5` | 149 s | 13 | $0.54 | 1 |
| Rate Limiter, final command, `--model opus` | `claude-opus-5` | 132 s | 19 | $0.71 | 0 |
| Golden file, final command | `claude-sonnet-5` | 67 s | 16 | $0.32 | 1 |

¹ `total_cost_usd`: what the tokens would cost on the API. On your plan they count toward
its usage instead. The probes for the sign-in and the permissions added $0.20.

Every results file passed `check --against`. The golden file got the fixture's own
scores: 7.1 / 12, with question 4 at 5.6 / 8.

1. **Your practice.** The drafts' scores, beside the original ones, are yours to judge.
   They were shown in chat and aren't kept here, since the repository is public.
2. **The command.** The plugin loads from `--plugin-dir`. The init message lists it as
   `notterizmus-tests@inline` with its version, and lists its skills. `Skill(…)` allows
   the rater, and the model gets the skill's folder: every run called the checker by its
   full path.
3. **Narrowing.**
   - Refused: reading or listing outside the run folder (Read, `cat`, `ls`), writing
     outside it, `python3 -c`, `cp`, `rm`, and a call to the checker that began with
     `cd … &&` and quoted its path.
   - Allowed: the checker, `date`, reading and writing in the run folder, reading the
     plugin, and commands that name no file (`uname`, `pwd`, `echo`).
   - The first command allowed the checker by pattern (`*ntest.py *`). Refused its `cd`,
     the Google Drive run copied the checker into the run folder and ran the copy, so a
     file the model wrote could have run as code. The final command allows the checker
     by its exact path, and the prompt names the two commands. No run strayed after that.
   - This computer has no hooks, no `~/.claude/CLAUDE.md` and no model setting, so
     `--setting-sources` wasn't needed and couldn't be judged.
   - Auto-memory is on in these runs, but it would write outside the run folder, which
     is refused.
4. **What comes back.** `stream-json` gives two messages:
   - an init message: the model, the tools, the plugins and their versions, the skills,
     and `apiKeySource: none` for a sign-in;
   - a result: `is_error`, `subtype`, `result` (the reply), `num_turns`, `duration_ms`,
     `total_cost_usd`, `permission_denials` and `usage`.

   A failed run has `is_error: true` and exit status 1, but `subtype: "success"`, so the
   app reads `is_error`. No run reached a usage limit, so that error's shape is still
   unseen.
   - **Sign-in.** `claude auth status --json` holds `loggedIn`, `authMethod`
     (`claude.ai`), `apiProvider`, `email`, `orgId`, `orgName` and `subscriptionType`.
     It said `loggedIn: true` while the session had expired. The first request then
     failed within 0.1 s, at no cost: "Failed to authenticate: OAuth session expired and
     could not be refreshed". Only after that did the status say signed out. The desktop
     app's Claude Code signs in on its own, so this sign-in can expire unnoticed if you
     use Claude Code mostly there.
   - Without stdin closed, every run first waits 3 s for input.
5. **Time and stability.**
   - With the final command, a rating took 1–2½ minutes; the detours made one take 5½.
   - `--model opus` meant `claude-opus-5` in this version. It was as fast and 30%
     dearer, and it was the only model that never tried a refused command.
   - Three ratings of the same draft (two Sonnet, one Opus) gave attempt scores within
     1.5 percentage points of each other.
   - Per question, the mean difference was 0.04–0.06. But 3–4 of the 14 questions moved
     more than R37's S9 allows (0.05), by up to 0.3: two answers left unfinished, and two
     between full marks and one side point short. The feedback named the same gaps each
     time; only the band chosen differed.
6. **Practice data.** In both drafts every question is marked revealed, the unanswered
   ones too. Yet the answers are in your own words: 0.18–0.53 alike with the sample
   answers, with no shared run longer than 27 characters. You reveal after writing, to
   compare. So `Revealed` as P1 first defined it would have marked nearly every practice
   answer, and D5 would have left nearly all of them out of the attempt score.
7. **Time spent.** A draft open for weeks writes `Time spent: 536 h …`. The prompt's "no
   advice on time" kept that out of the summaries.

#### Changes made from the findings

- W3 is now the final command.
- F4 and W9 handle an expired sign-in.
- S2 gives the checker a `score` command, so a run never needs `python3 -c`.
- Proposal 1, agreed: D5 now leaves out only answers changed after their Reveal. P7
  records reveal times, P1 and S1 use them, and V9 labels answers to match.
- Proposal 2, agreed: S1 gains anchors, and S5 sets the limits for steady scores,
  checked in phase 3, with rating twice as the fallback.

#### Proposals from the spike

You agreed both on 2026-12-18. Proposal 1 is now D5 and P7; proposal 2 is S1's anchors
and S5.

| # | Proposal | Instead of |
|---|---|---|
| 1 | **Count revealed answers like any other.** The app records when each question was revealed, in a new field of the attempt's answer, which older versions keep. `Revealed: yes` then marks only an answer whose text changed after its Reveal. Such answers are shown as "changed after Reveal" and left out of the attempt score. Attempts made before this have no reveal times, so nothing in them is marked. | D5 and agreed answer 4 |
| 2 | **Steadier scores.** S1 adds anchors for the two cases that moved: an unfinished answer, and full marks against one missing side point. Phase 3 rates each practice file three times. For practice, S9's rule applies to the attempt score (within 2 percentage points), and each question should stay within 0.1. If they don't, Rate with Claude… rates twice and keeps the mean, at twice the time and usage. | S9's 5% per question, and one rating |

### Calibration (2026-12-19)

Part of phase 3's anchors (S1), done ahead of it. On 2026-12-18 you added 17 graded
TopCoding reports to `tests/fixtures/assessments` (291 questions, 262 answered). A scratch
script turned each into a blind practice answers file: P1's fields, without TopCoding's
scores or feedback. W3's command rated them with Claude Code's default model,
`claude-sonnet-5`.

- 9 reports (135 answers) were for tuning. The other 8 (127) were held out: their answers
  and feedback weren't read while tuning.
- TopCoding's grading changed in early December 2026 (D14). Before December it gave full
  marks to 35 of 151 answers; from 1 December on, to 2 of 111. From 3 December its
  feedback is one line ("to complete it, add…") where it was a long, encouraging
  paragraph, and it checks the sample's points one by one. The rows below split the
  reports at 1 December.
- Plugin 0.2.0, with R37's calibration, was within R37's S9 over all 262 answers: 0.087
  from TopCoding per question on average. But it scored December's grading 0.08 too high.
- Plugin 0.2.1 changes the bands, modifiers and anchors in the rater's `SKILL.md` to follow
  December's grading. It reverses two rules R37's calibration made from three reports: a
  list's sample items count as key points, and so do side points the sample makes.

| Reports | Answers | 0.2.0: mean difference, lean | 0.2.1 | Attempt score: 0.2.0 / 0.2.1 / TopCoding |
|---|---|---|---|---|
| Held out, graded since December | 45 | 0.066, +0.037 | 0.042, −0.003 | 86.8% / 82.8% / 83.0% |
| Tuned on, graded since December | 66 | 0.096, +0.078 | 0.053, −0.007 | 86.7% / 78.2% / 78.9% |
| Held out, graded earlier | 82 | 0.086, −0.023 | 0.122, −0.079 | 82.2% / 76.5% / 84.5% |

The last row is the cost of D14: against the earlier grading, 0.2.1 is about 0.08 strict.

A second 0.2.1 rating of the three held-out December reports came as close to TopCoding:
0.042 on average, lean −0.014. Against the first rating, the attempt scores moved by 0.7,
1.7 and 2.3 percentage points, and 3 of the 45 questions by more than 0.1 (up to 0.25).
That is just outside S5's limits (2 points, 0.1), so phase 3's three ratings per file
decide whether S5's fallback, two ratings and their mean, is needed.

Every results file passed `check --against`. A rating took 41–207 s and $0.28–0.99 of
API-equivalent usage. The 0.2.1 runs tried at most one refused command, where 0.2.0's
tried one or two: a 1-point question's score is now its fraction, so there's nothing to
work out with `python3 -c`.

Left for phase 3: S5's three ratings of each practice file, and the practice rules (S1,
S2).

### Phase 2: Practice files and their results

**Done 2026-12-19**, but for K4's menu item: Remove Results is in an attempt's results
(V2), which come in phase 4. Phase 4 also makes the files reachable: Export Answers…
and Copy Answers (P6), and the results' view. Until then, results imported by hand are
checked and kept, and the toast gives their attempt score.

- **Format (S3).** `custom_test_txt.py` reads and writes `Assessment` and `Revealed`. The
  format doc says what they mean, in a new section, "Practice of an assessment", and its
  copies and `ntest.py` in the skills were rebuilt. The plugin is 0.3.0.
- **Reveal times (P7).** An answer's `revealed_at` is set by the save that first stores it
  revealed, and Reveal saves at once. The page saves 0.8 s after typing and the files keep
  whole seconds, so a change saved in the second of its Reveal is dated a second later,
  to still count as changed after it.
- **Practice answers files (P1–P5)** are built by `assessments.answers_doc`:
  `practice_attempts` lists your finished attempts with their numbers and Attempt IDs,
  `test_id` makes P2's ID, and `NoSample` names a question without a sample answer.
  Numbers and IDs count only your own attempts (P4), so answers set aside in a merge
  never shift them. `Time spent` is `Finished` − `Started`, as the format requires; with
  no clock, it is how long the attempt was open.
- **Attempt score (D4, D5).** `practice_score` adds up the answered questions not changed
  after their Reveal. Its percentage has one decimal, "77.5%", as a test's total and
  TopCoding's final result have; R38's examples gave whole percents.
- **Keeping results (K1, K5).** A test's results code moved from `custom_tests.py` into
  `assessments.py`, which `custom_tests.py` imports, and now keeps a practice attempt's
  too, in the assessment's `results/`. Moving the assessment to the Trash takes them with
  it.
- **Import (K2, K3)** looks for a practice attempt by the file's Test ID, then for a test.
  A `topcoding-` ID that neither has is refused as practice of an assessment that isn't
  imported.
- **Tests.** Unit: golden practice answers and results files, Test IDs (Latin, Bulgarian,
  long), Attempt IDs, a question without a sample answer, attempt scores, keeping,
  replacing and refusing results, and six of reveal times. UI: Reveal saving at once,
  and importing practice results by hand, refused, kept and replaced.

### Phase 3: The rater's practice rules and steady scores

**Done 2026-12-19.**

- **Practice rules (S1, S2).** The rater's `SKILL.md` has a section, "Practice of a
  TopCoding assessment":
  - `Your answer: none` scores 0, has no Feedback label and is left out of the summary;
  - an answer marked `Revealed: yes` is scored as written, and the summary names it;
  - the rater gives no advice on time, as practice has no clock;
  - in a chat, it gives the app's attempt score.
- **The run section** ("Run from Notterizmus") holds what W3's prompt said: rate
  `answers.txt` into `results.txt`, ask nothing, show no table, run only the allowed
  commands, and end with `RATED` or `NOT RATED: <reason>`. The prompt shrinks to the
  file names, the commands' paths and the last line.
- **`ntest.py score POINTS FRACTION`** prints an open question's score: the fraction
  rounded to a step of 5%, times the points ("`score 8 0.7`" prints `5.6`). The runs
  used to work this out with `python3 -c`, which W3 refuses.
- **Eval 6**, "practice-assessment", rates the golden practice answers file with five
  expectations. The plugin stays 0.3.0: phase 2's release had it already.

**Steady scores (S5).** W3's command, with the shorter prompt, rated three files three
times each: the golden practice file (3 questions answered) and your two drafts (14 and
5). Six of the nine runs hit your usage limit on the first try and were run again.

| | Golden file | Draft 1 | Draft 2 |
|---|---|---|---|
| Attempt score, spread | 0.10 points, 3.3 percentage points | 0 | 0.10 points, 2.0 percentage points |
| Questions over 0.1 | 0 of 3 | 2 of 14 (0.15, 0.2) | 1 of 5 (0.15) |
| Mean spread per question | 0.033 | 0.054 | 0.080 |

Three of the 22 answered questions moved by more than 0.1, and the golden file's attempt
score by more than 2 points, because with 3 questions one move of 0.1 is 3.3 points. So
S5 isn't met, and phase 5 rates a practice attempt twice and keeps the mean, as S5 says.
Worked out from these runs, the mean of two would have kept every question within 0.1
and every attempt score within 2 points.

The runs also showed:

- **A run cut off by the usage limit** ends with a `result` message that has
  `is_error: true`, `api_error_status: 429` and the reset time in `result`. Its subtype
  is still `success`, and it can leave a partly written `results.txt`. Phase 5 reports
  such a run as failed, with the reset time, and never imports its file.
- Every run that finished passed `check --against` and said `RATED`. Each took 51–144 s
  and $0.40–0.69 of usage. Two runs tried a refused command (a heredoc, a shell loop)
  and went on without it.
- Unanswered questions got 0 and no feedback in every run. One of the nine summaries
  said, in passing, that practice has no time pressure: not advice on time, so it
  stands.

### Phase 4: Seeing practice scores

**Done 2026-12-19**, but for what needs a run: V8's Rate on the finish toast, the rows'
"rating…" and the menus' Rate with Claude… come with phase 5.

- **Practice Scores… (V1)**, in the practice page's menu, is a dialog
  (`ui/practice_scores.py`) listing your attempts, newest first:
  - each row has the finish time, "Attempt 2 · 5 of 19 answered · rated 19 Dec", and the
    attempt score as a percentage in a final result's colors, or "not rated";
  - its menu has Export Answers… and Copy Answers, and Remove Results once rated.
- **An attempt's results (V2)** open from its row, over the list. The page gives the
  attempt score, how many questions it counts, and those changed after Reveal. Each
  practised question then shows "Practice 0.85" beside "Original 1", the prompt, your
  answer and the feedback, or "Changed after Reveal: not counted in the attempt score".
  The questions you didn't answer come under Not Practised, then What to Learn.
- **Earlier Attempts (V3)** shows each rated attempt's practice score for the question
  beside its row, and the feedback under its answer.
- **The question list (V4)**: "Last time: 0.85 · 24 words", in the practice score's color
  once your last attempt is rated.
- **The list row (V5)** adds "practice 77.5%", from the last rated attempt.
- **Colors (V6)** follow the color button, as the original scores do. An answer changed
  after Reveal isn't counted, so its score isn't colored.
- **V9.** Earlier Attempts and the question list say "changed after Reveal" where P7
  marks an answer, and no longer say "revealed".
- **Export Answers… and Copy Answers (P6)** write the attempt's practice answers file,
  named and saved as a test's are. Its Language is the one the spell checker took for
  the answers. A question without a sample answer is named in the toast instead (P5).
- **Remove Results (K4)** moves them to the Trash, with Undo, from the row's menu or the
  results' menu.
- **Tests.** UI: V1, V2, V5, P6 and K4 in one test, which also checks that the dialog
  is freed when it closes; V3, V4, V6 and V9 in another. The last-attempt test now
  expects V9's wording.

### Phase 5: Rate with Claude…

**Done 2026-12-19.**

- **`rating.py`** (N4) holds everything without GTK:
  - finding the command (F1) and the app's plugin (S4);
  - the version (F5) and the sign-in (F4);
  - W3's arguments, the environment and the run folder (W2);
  - reading `stream-json`, and W9's messages;
  - B3's kept files, and `combine` for S5's mean of two ratings.
- **`ui/rater.py`** holds the app's one run, `RATER` (D12, W7). It starts Claude Code with
  `Gio.Subprocess` under `setsid`, in a session of its own, so Cancel can stop the whole
  process group (W5). The main loop never waits (N2). The Tests and Assessments window
  listens for the run's events; with the window closed, the main window's toast says how
  it ended.
- **Where it is offered (F2).**
  - Rate with Claude… is in a practice attempt's menu in Practice Scores and in its
    results, where it reads Rate Again with Claude… once rated.
  - It is in a test review's menu when the test has open questions.
  - Finish Attempt's toast has **Rate** (V8).
  - None of these show in a snap or a Flatpak (D11).
- **W1** asks first. For practice, it says the attempt is rated twice and the mean kept
  (S5), so each rating takes a few minutes and counts toward your plan. An attempt that
  is rated already gets W1's sentence with its percentage and date, and **Rate Again**.
- **W4–W6.** While a run goes:
  - the attempt's row says "rating…" with a spinner;
  - its results, and a test's review, show "Rating with Claude 1 of 2… 0:41" with
    **Cancel**;
  - Cancel and the timeout stop the process group, SIGTERM then SIGKILL after 5 s, and
    nothing is stored;
  - the timeout, `[rater] timeout_minutes` (10), counts for each rating, so a practice
    rating may take twice as long.
- **W8.** Quitting during a run asks *Stop Rating?*. A logout, a signal or the app's
  shutdown stop the run without asking.
- **W9, the errors**, each said in words:
  - not installed, not signed in, too old;
  - an expired sign-in;
  - a usage limit, with the reset time from the result's text or the stream's
    `rate_limit_event`;
  - NOT RATED with its reason;
  - the app's plugin not in the init message at its version;
  - any other `is_error`.

  The log gets the exit status, time, turns, refusals and Claude's last line, never the
  answers or the results.
- **B1–B4.** The results go through Import's checks (`find_results_practice` or
  `find_results_attempt`) and are stored without asking again. Their source is "Claude
  Code 2.1.220", with the model when the rules set one. A toast says "Rated: 1 / 2
  (50.0%)" with **Show**, which opens them. Results that fail are kept as
  `rate-failed-<stamp>.txt` in the state folder, the last five only, and the error
  dialog has **Show File**. The run folder goes after every run.
- **S5.** A practice attempt is rated twice, and `combine` keeps the mean:
  - each question's mean is rounded down to a step of 5% of its points;
  - its feedback is the lower score's, or the first rating's when they are equal;
  - the summary is the first rating's.

  A test's attempt is rated once, as R37's S9 holds for it.
- **Version floor (F5).** The floor is 2.1.220, the version the spike and phase 3
  checked. Older versions weren't tried.
- **Environment.** Claude Code gets the app's environment but for `ANTHROPIC_API_KEY` and
  the display, with `~/.local/bin` on `PATH`. Without the key, a run counts toward your
  plan, never a separately billed key (D10).
- **S4.** `debian/install` puts `claude/notterizmus-tests` under
  `/usr/share/notterizmus/claude/`. `debian/rules` leaves the skills' evals out.
- **Tests.**
  - Unit (`tests/test_rating.py`): F1, D11, F4, F5, S4, W2, W3, every W9 message on the
    spike's sanitized recordings (`tests/fixtures/claude/`), B3, S5's mean, and N1. N1
    checks every module's imports and loads the GTK-free modules.
  - UI, with `tests/fixtures/fake-claude` named by `[rater] command`: a practice
    attempt rated twice and stored, Rate Again, progress and Cancel, one run at a time,
    each failure, the timeout, V8, W8 with D12, and a test's review rated once.

### Phase 6: Docs

**Done 2026-12-19.** README (Rate with Claude… under "Practice tests with Claude"),
FEATURES (Practice Scores, Rate with Claude…, rating by hand, and a test review's
Rate with Claude…), PROJECT_CONTEXT (where the rating code is and how it is tested), the
Getting Started chapter (rating practice and tests), and the rules file's example
(`[rater]`).

## Out of scope

- Calling a model's API from the app, or any network code in the app (D7).
- Rating without asking, for example automatically on Finish Attempt.
- Rating the original answers of an ungraded report: TopCoding grades those.
- A clock for practice (R37g).
- Generating tests from the app (R37e), though it could reuse `rating.py`.
- Merging the two rater skills (R37f): the test rater, calibrated on TopCoding's grades,
  covers practice.
- Showing the rater's working step by step as it runs.

## Agreed answers

The draft's open questions, agreed on 2026-12-18 with their defaults:

| # | Question | Answer | See |
|---|---|---|---|
| 1 | Ask before every Rate with Claude…, or offer "Don't ask again"? | Every time | D8, W1 |
| 2 | Which model: Claude Code's default, or a fixed one? | Claude Code's default; `[rater] model` in the rules file changes it | W3 |
| 3 | Offer Rate in the toast after Finish Attempt? | Yes | V8 |
| 4 | Leave revealed questions out of the attempt score? | Only those changed after their Reveal, since the spike's [proposal 1](#proposals-from-the-spike) (agreed 2026-12-18) | D5, P7 |
| 5 | Show the original scores beside the practice scores in an attempt's results, even while they're hidden on the practice page? | Yes | V7 |
| 6 | Store a fresh rating from the app without the confirmation? | Yes, with a toast | B2 |
| 7 | Rate drafts kept from another computer, or answers set aside in a merge? | No | P4 |
| 8 | When the app quits during a run: ask, or stop without asking? | Ask | W8 |

The spike's two proposals were agreed on 2026-12-18 too: reveal times (D5, P7), and
steady scores (S1, S5). See [Proposals from the spike](#proposals-from-the-spike). On
2026-12-19 you chose which grading the rater matches: TopCoding's since December 2026
(D14).
