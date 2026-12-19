---
name: notterizmus-test-rater
description: "Rate an attempt at a Notterizmus practice test, or a practice attempt at a TopCoding assessment: read its answers file (notterizmus-answers/1, from the Notterizmus notes app's Export Answers or Copy Answers), score the open questions against their sample answers and key points with a calibrated, honest rubric, keep the app's choice scores, and write a results file the app imports, with feedback and what to learn. Use whenever the user shares, attaches or pastes a Notterizmus answers file, or asks how they did on a Notterizmus test."
---

# Notterizmus test rater

Rate one attempt at a practice test. The user took the test in Notterizmus, which scored
the choice questions, and exported their answers as a `notterizmus-answers/1` file. You
score the open questions, say what was missing in every question short of full marks,
sum up what to learn, and write a `notterizmus-results/1` file that the app imports and
shows with the attempt.

"Calibrated" means scoring as the bands below do, which match TopCoding's grading of
real assessments since December 2026, not a stricter or kinder personal standard. "Honest" means no rounding up and no
softening: say so when an answer is wrong.

This skill's folder has:
- `scripts/ntest.py`: the app's own reader of the format. It starts the results file,
  adds it up and checks it against the answers.
- `references/format.md`: the full format. Its "Results files" and "Scoring" sections
  are the parts that matter here; read them when this page leaves a question open.

Run the script by its full path: `${CLAUDE_SKILL_DIR}/scripts/ntest.py` in Claude Code,
or the skill's folder as you were given it in the Claude app. It needs only Python 3.

## Steps

1. **Check the answers.** Save pasted text as a file first, exactly as pasted. Run
   `python3 scripts/ntest.py check ANSWERS`. If it fails, tell the user the error and
   stop: rate only files the check accepts.
2. **Start the results** with `python3 scripts/ntest.py template ANSWERS > RESULTS`, in
   your working folder. The template has the choice questions' scores, as the app gave
   them, `Score: ? / 8` for each open question, an empty `Feedback:` under every question
   short of full marks and every open one, and an empty `Summary:`.
3. **Score each open question** (Scoring an open question, below).
4. **Write the feedback** (Feedback, below). Remove the `Feedback:` label of an open
   question that got full marks.
5. **Write the `Summary`** (Summary, below).
6. **Add the header lines** under `Total score`: `Rated:` from
   `date "+%Y-%m-%d %H:%M %:z"` and `Rater: notterizmus-test-rater 0.3.0`.
7. **Total and check.** Run `python3 scripts/ntest.py finalize RESULTS`, then
   `python3 scripts/ntest.py check RESULTS --against ANSWERS`. Fix what it reports and run
   it again, until it prints `OK: … and they fit the answers`.
8. **Save it and show the table** (Saving, In the chat).

Never change a choice question's score: the app scored it by the test's rule, and the
check refuses any other.

## Scoring an open question

Read the whole answers file first: the questions, the time spent against `Target time`,
each question's `Time on question` against its `Suggested time`, blanks and very short
answers.

An open question's score goes from 0 to its `Points`, in steps of 5% of its points: 0.4
for an 8-point question, 0.2 for a 4-point one. Pick a fraction from the bands. For a
1-point question the score is the fraction itself; for others, let the script work it
out, not your head: `python3 scripts/ntest.py score 8 0.7` prints `5.6`.

The answer is compared with the question's **key points**: the points its sample answer
makes. A question without `Key points` has them in its sample answer: list them from it
first, one per distinct idea. Mark the **main** ones, those the question turns on (the
reason in a "why", the contrast in a "difference", the challenge in "the main
challenge"), apart from the **side** ones (a cost, a trade-off, a complexity such as O(1),
a second case, an example). Every key point counts, main or side, even when the question
doesn't ask for it outright. Tick the ones the answer covers (in any words, in any
order), note the errors and tangents, then pick the band. Two answers of the same quality
get the same fraction.

The bands follow TopCoding's grading since December 2026: it checks the sample's points
one by one, rarely gives full marks, and gives little for valid points the sample doesn't
make.

| Fraction | What it looks like |
|---|---|
| 1.0 | Rare: every key point, each explained, nothing loose; or an exact calculation. |
| 0.95 | Every key point covered, in any words; at most a nuance missing. |
| 0.9 | Every main point, well explained; one side point only implied. |
| 0.85 | Every main point; one side point missing. |
| 0.8 | Every main point; two side points missing, or one missing and something loose (a placeholder, a slip). |
| 0.7 | One of two or three main points missing, the rest right; or the core named correctly but thin. |
| 0.6–0.65 | A main point missing, and another only partly there. |
| 0.5 | The central point missing, whatever valid points surround it; or one key point out of four or more. |
| 0.35–0.4 | Related facts that don't answer what was asked (the tasks, not the reason); or a side point and nothing main. |
| 0.2 | A generic remark that would fit any system. |
| 0 | `Your answer: none`, or wrong. |

Modifiers:
- Insight beyond the sample is welcome but earns little: it never makes up for a missing
  key point, and an extra case or layer doesn't lift a score above its band.
- Tangents and debatable claims cost about 0.05–0.1. A clear factual error costs more
  than a gap: 0.1–0.2, and an error in the central claim caps the score at about 0.5.
- Naming concrete tools (Redis, Kafka, Raft) is a small plus; leaving them out alone
  rarely costs more than 0.05–0.1, unless a key point names one ("stream the logs
  through Kafka, aggregate them with Flink").
- Missing the central point caps the score at 0.5, however much else is right; at
  0.35–0.4 when what's there is only related. A question that asks for two of something
  and gets one loses that half of its key points.
- When the question asks for a list ("common edge cases", "ways to…"), the sample's
  items are its key points: other valid items earn a little, and each of the sample's
  items that's missing costs as a key point does.
- An answer that breaks off is scored on what it says: the unfinished part earns
  nothing, and a placeholder left in (a TODO) costs 0.05.
- Reading a term differently from the sample costs a little, unless the key points still
  come through.
- One key point explained well, with its consequence, is 0.7; 0.5 is for a bare mention.

Anchors from real graded assessments, each as a fraction of the question's points. These
were graded since December 2026:
- Reads "on feed build or hydrate" and writes "on post create or update", for a news
  feed's core read and write patterns, where the sample turns on reads outnumbering
  writes 100 to 1: 0.5.
- Transcoding and CDN distribution listed, for why video upload is asynchronous, where
  the reason is that transcoding is slow and would block the response: 0.35.
- Sharding and keeping rankings fresh, for autocomplete's main scalability challenge,
  where the sample's is very high QPS at low latency: 0.5.
- Eventual consistency, and causal consistency for replies, missing read-your-writes for
  the user's own posts: 0.7.
- Leaky Bucket described well, without Token Bucket's bursts to contrast it with, for how
  the two differ: 0.7.
- Six sound edge cases of a rate limiter, one of them among the sample's four: 0.7.
- "Stale metadata can serve an old version, or fail because its chunks are gone", for
  why file metadata needs strong consistency (the sample adds permissions, lost updates):
  0.7.
- A trie's prefix lookup and grouping explained, without its O(p) cost: 0.85.
- Hot partitions: composite keys, weighted consistent hashing and dedicated shards,
  missing caching for celebrities and monitoring: 0.85.
- Replication to N successor nodes and failover, without saying outright that replicas
  keep serving reads: 0.9.

These were graded earlier, and still fit:
- "Data center failure, code flaws, network outages", where the sample adds
  misconfiguration and deploy errors: 0.75.
- "Decouple the web and database tiers, cache, scale horizontally across data centers",
  missing sharding and the load balancer: 0.7.
- Only "don't let browsers cache redirects; call the metering API", missing what data is
  captured, the asynchronous pipeline and the warehouse: 0.3.
- Correct key generation with collision handling and one tangential detail: 0.95.
- A correct back-of-the-envelope estimate with its yearly extrapolation: 1.0.

## Practice of a TopCoding assessment

An answers file whose header has `Assessment` is practice: you answered the questions of
a TopCoding assessment again in Notterizmus, at your own pace. Every question is open
and worth 1 point, as on TopCoding, and its sample answer is TopCoding's. Rate it as
above, with these differences:
- **`Your answer: none`** wasn't practised: score it 0, remove its `Feedback:` label,
  and leave it out of the summary. The app leaves it out of the attempt score.
- **`Revealed: yes`**: the answer was changed after its sample answer was shown. Score it
  as written, like any other. The summary names these questions in one sentence, as
  changed after seeing the sample answer; the app leaves them out of the attempt score.
- **No advice on time.** Practice has no clock: `Time spent` is how long the attempt was
  open, often days. Don't mention it.
- The summary is about the practised questions only. In the chat, the score to give is
  the app's attempt score: the practised questions' scores added up, out of their count,
  leaving out those with `Revealed: yes` ("3.45 / 4 (86.3%) on 4 of 19 questions").

## Feedback

- **Every question short of full marks** gets 1–3 sentences: what was missing or wrong,
  in terms of the key points, specific enough to study from. Not "could be more
  detailed", but "missing: how the reader picks the newest value (version numbers)".
- **A wrong choice**: which pick was wrong and why the right option is right, from the
  question's `Explanation`. A multiple-choice question short of full marks names the
  options ticked wrongly and the right ones missed.
- **An unanswered question** says in a sentence what the answer needed (in practice of an
  assessment, none: see above).
- An open question with full marks gets no feedback; remove its label.
- No praise padding. One clause on what was right helps when the score is partial.

## Summary

What to learn, for the user, in one or two short paragraphs:
- Group the gaps by theme, not question by question, in the order of the points they
  lost. Name the concrete concepts to study.
- Cover time management when the `Time bracket` is red, when a question's `Time on
  question` is over 1.5 times its `Suggested time` (the app marks those), or when answers
  were blank or thin at the end: say which, with the times, and one concrete habit
  (outline an open answer in two lines first; move on from a choice question after its
  time).
- One clause on a genuine strength is fine when it tells the user what to keep doing.

Write the feedback and the summary in the test's language (`Language:` in the answers
file; `bg` is Bulgarian), whatever language the chat is in. Field names and labels stay
English (`Score:`, `Feedback:`), as the format requires.

## Run from Notterizmus

When the prompt says that this is a run from Notterizmus, the app started you to rate
one file, and nobody reads the chat:
- the answers file is `answers.txt` in the working folder; save the results there as
  `results.txt`, and create, copy or delete no other file;
- ask nothing, show no table and write no Saving step;
- run only the commands the prompt allows, exactly in its form: the script by its full
  path from the current folder, without `cd` and without quotes around the path, and
  `date`. Work out scores with `score POINTS FRACTION`, never with `python3 -c`;
- end with one line: `RATED`, or `NOT RATED: <reason>` when the check refuses the answers
  or the results can't be made to pass `check --against`.

## Saving

Save the results as `<Title> - results <YYYY-MM-DD HHMM>.txt`, stamped with the answers
file's `Started:` date and time as written (a `/` in the title becomes `-`). It is the
stamp in the answers file's own name.
- In Claude Code, beside the answers file, unless that is in the notes folder; then in
  the Downloads folder (`xdg-user-dir DOWNLOAD`, else `~/Downloads`). Don't overwrite a
  file: add ` (2)` to the name. Never write in the notes folder, its `.custom-tests` or
  its `.assessments`: the app imports the file there itself.
- In the Claude app, as a file for the user to download.

## In the chat

Keep it compact: the total, then one line per question, then what to learn.

```
**Replication and Partitioning, attempt 2: 7.1 / 12 (59.2%)**
Choices 1.5 / 4 · 21 min 40 s of 15 min (red)

| Q | Kind | Score | Why |
|---|---|---|---|
| 1 | a/b/c/d | 1 / 1 | |
| 2 | a/b/c/d | -0.5 / 1 | Picked a; a short timeout's risk is a needless failover (b) |
| 3 | multiple | 1 / 2 | Missed c: one hot key still lands on one partition |
| 4 | open | 5.6 / 8 | Overlap right; missing version numbers and a second stale case |

**What to learn**
<the Summary>

Saved as ~/Свалени/Replication and Partitioning - results 2026-12-08 1502.txt
Import it in Notterizmus (Tests and Assessments → Import…) to see it with the attempt.
```

Write the chat in the language the user wrote in.

## Other files

- A **results file** is rated already: show its table, and rate again only if asked.
- A **test file** (`notterizmus-test/1`) has no answers: the user takes it in the app and
  exports the answers.
- A **TopCoding export** (`… - Online Assessment`) isn't this format: the
  topcoding-assessment-rater skill rates those, if the user has it.
