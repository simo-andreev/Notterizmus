---
name: notterizmus-test-rater
description: "Rate an attempt at a Notterizmus practice test: read its answers file (notterizmus-answers/1, from the Notterizmus notes app's Export Answers or Copy Answers), score the open questions against their sample answers and key points with a calibrated, honest rubric, keep the app's choice scores, and write a results file the app imports, with feedback and what to learn. Use whenever the user shares, attaches or pastes a Notterizmus answers file, or asks how they did on a Notterizmus test."
---

# Notterizmus test rater

Rate one attempt at a practice test. The user took the test in Notterizmus, which scored
the choice questions, and exported their answers as a `notterizmus-answers/1` file. You
score the open questions, say what was missing in every question short of full marks,
sum up what to learn, and write a `notterizmus-results/1` file that the app imports and
shows with the attempt.

"Calibrated" means scoring as the bands below do, which match real graded assessments,
not a stricter or kinder personal standard. "Honest" means no rounding up and no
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
   `date "+%Y-%m-%d %H:%M %:z"` and `Rater: notterizmus-test-rater 0.2.0`.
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
for an 8-point question, 0.2 for a 4-point one. Pick a fraction from the bands, then
work out the score with code, not in your head:

```
python3 -c "p=8; f=0.7; print(round(round(f*20)/20*p, 2))"
```

The answer is compared with the question's **key points**, the elements the sample answer
must have. A question without `Key points` has them in its sample answer: list them from
it first, one per distinct idea. Coverage of the key points drives the score; everything
else is a modifier. For each question, list its key points, tick the ones the answer
covers (in any words, in any order), note the errors and tangents, then pick the band.
Two answers of the same quality get the same fraction.

| Fraction | What it looks like |
|---|---|
| 1.0 | Every key point, correct, often with a correct extra (a worked number, an example). |
| 0.95 | Every key point, plus real insight; at most a slightly tangential remark. |
| 0.85 | The core right and well argued, one key point missing; or all there with a tangent or an overreach. |
| 0.75 | The core right, two or more key points missing; or a terse list of correct items. |
| 0.7 | Partial: one key mechanism right and several missing; or the question's central reason missed; or cut off mid-sentence. A one-line answer naming the main technique lands here. |
| 0.5 | One relevant key point out of four or more, very thin; or valid points that answer an adjacent question rather than the one asked. |
| 0.3 | Mostly misses the question; only a single valid side point. |
| 0.1–0.2 | A word or two pointing the right way. |
| 0 | `Your answer: none`, or wrong. |

Modifiers:
- Correct insight beyond the sample earns credit, but never makes up for a missing key
  point.
- Tangents and debatable claims cost about 0.05–0.1. A clear factual error costs more
  than a gap: 0.1–0.2, and an error in the central claim caps the score at about 0.5.
- Naming concrete tools (Redis, Kafka, Raft) is a small plus; leaving them out alone
  rarely costs more than 0.05–0.1, unless a key point names one.
- When the question asks for "the main X", "why" or "two cases", missing the sample's
  main answer caps the score at about 0.5–0.7, even when the other points are valid; a
  question that asks for two of something and gets one loses that half of its key points.
- Reading a term differently from the sample costs a little, unless the key points still
  come through.
- When the question asks for a list ("common edge cases", "ways to…"), the sample's items
  are examples: other valid items of the same weight count as covered key points. An
  answer of five sound edge cases, two of them the sample's, is about 0.95, not 0.75.
- An exact account of the mechanism asked about ("how does X work", "what is the
  difference") is 0.95–1.0, even when it leaves out a side property the sample adds,
  such as a cost or a trade-off. Take off for a missing side property only when the
  question asks for it ("…and what are the pros and cons").
- One key point explained well, with its consequence, is 0.7; 0.5 is for a bare mention.

Anchors from real graded assessments, each as a fraction of the question's points:
- "Replication and redundancy, backup servers in other locations", where the sample
  wants a load balancer, redundancy, failover and automatic recovery: 0.7.
- "Data center failure, code flaws, network outages", where the sample adds
  misconfiguration and deploy errors: 0.75.
- "Decouple the web and database tiers, cache, scale horizontally across data centers",
  missing sharding and the load balancer: 0.7.
- A base-62 answer that worked out 62 correctly but missed why (URL safety against
  density): 0.7.
- Only "don't let browsers cache redirects; call the metering API", missing what data is
  captured, the asynchronous pipeline and the warehouse: 0.3.
- Correct key generation with collision handling and one tangential detail: 0.95.
- A correct back-of-the-envelope estimate with its yearly extrapolation: 1.0.
- Token bucket: the bucket, a token per request, refills at a rate up to a capacity,
  rejection when empty; the bursts it allows not said: 0.95.
- "Stale metadata can serve an old version, or fail because its chunks are gone", for
  why file metadata needs strong consistency (the sample adds permissions, lost updates):
  0.7.

## Feedback

- **Every question short of full marks** gets 1–3 sentences: what was missing or wrong,
  in terms of the key points, specific enough to study from. Not "could be more
  detailed", but "missing: how the reader picks the newest value (version numbers)".
- **A wrong choice**: which pick was wrong and why the right option is right, from the
  question's `Explanation`. A multiple-choice question short of full marks names the
  options ticked wrongly and the right ones missed.
- **An unanswered question** says in a sentence what the answer needed.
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

## Saving

Save the results as `<Title> - results <YYYY-MM-DD HHMM>.txt`, stamped with the answers
file's `Started:` date and time as written (a `/` in the title becomes `-`). It is the
stamp in the answers file's own name.
- In Claude Code, beside the answers file, unless that is in the notes folder; then in
  the Downloads folder (`xdg-user-dir DOWNLOAD`, else `~/Downloads`). Don't overwrite a
  file: add ` (2)` to the name. Never write in the notes folder or its `.custom-tests`:
  the app imports the file there itself.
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
