"""The rater's calibration (R37, S9): turn graded TopCoding reports into answers files,
without their scores, so the rater rates them blind; the grades go to a file of their
own, to compare with afterwards.

    python3 topcoding_to_answers.py OUT REPORT.txt…
        writes OUT/<title> - answers.txt for each report, and OUT/grades.json:
        {"<title>": {"<question>": TopCoding's score, out of 1}}

    python3 topcoding_to_answers.py --compare OUT RESULTS.txt…
        each question's rated score against TopCoding's, and the mean difference

Each question becomes an open question worth 1 point, so the rater's steps of 5% are
TopCoding's 0.05. Run it from the repository: it uses the app's own readers."""
import json
import re
import sys
from datetime import timedelta, timezone
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[5]
sys.path.insert(0, str(ROOT))

from notterizmus import assessment_txt, custom_test_txt as ct  # noqa: E402


def minutes(text):
    m = re.match(r"\s*(\d+)\s*min", text or "")
    return timedelta(minutes=int(m.group(1))) if m else None


def answers(report):
    """report as an answers file of open questions, 1 point each, without its scores."""
    finished = report.completed_at.astimezone()
    spent = minutes(report.time_spent)
    target = minutes(report.time_allocated)
    started = finished - spent
    questions = [ct.Question(number=q.number, type="open", prompt=q.prompt.strip(), points=Decimal(1),
                             sample_answer=(q.sample or "").strip() or None,
                             answer=q.answer if q.answer and q.answer.strip() else None)
                 for q in report.questions]
    slug = re.sub(r"[^a-z0-9]+", "-", report.title.lower()).strip("-")
    return ct.Answers(
        title=report.title, test_id=f"topcoding-{slug}", attempt_id=ct.attempt_id(started.astimezone(timezone.utc)),
        started=ct.Stamp(started), finished=ct.Stamp(finished), time_spent=spent.total_seconds(),
        time_bracket=ct.bracket(spent.total_seconds(), target.total_seconds(), None),
        questions=questions, language="en", target_time=target.total_seconds(),
        instructions="Converted from a graded TopCoding assessment, without its scores. Each question is "
                     "worth 1 point.")


def convert(out, reports):
    out.mkdir(parents=True, exist_ok=True)
    grades = {}
    for path in reports:
        report = assessment_txt.parse(Path(path).read_bytes())
        doc = answers(report)
        (out / f"{report.title} - answers.txt").write_text(ct.write(doc), encoding="utf-8")
        grades[report.title] = {str(q.number): float(Decimal(q.score.got) / Decimal(q.score.out_of))
                                for q in report.questions if q.score is not None}
    (out / "grades.json").write_text(json.dumps(grades, indent=1, ensure_ascii=False), encoding="utf-8")


def compare(out, results):
    grades = json.loads((out / "grades.json").read_text(encoding="utf-8"))
    diffs, answered = [], []
    for path in results:
        doc = ct.parse(Path(path).read_bytes())
        title = doc.title
        theirs = grades[title]
        for q in doc.questions:
            mine = float(q.score.got / q.score.max)
            d = abs(mine - theirs[str(q.number)])
            diffs.append(d)
            if theirs[str(q.number)] or mine:
                answered.append(d)
            print(f"{title[:28]:28} Q{q.number:<3} rated {mine:4.2f}  TopCoding {theirs[str(q.number)]:4.2f}"
                  f"  {'+' if mine > theirs[str(q.number)] else ' '}{mine - theirs[str(q.number)]:+.2f}")
    print(f"Mean difference: {sum(diffs) / len(diffs):.3f} over {len(diffs)} questions; "
          f"{sum(answered) / max(len(answered), 1):.3f} over the {len(answered)} not both 0")


if __name__ == "__main__":
    if sys.argv[1] == "--compare":
        compare(Path(sys.argv[2]), sys.argv[3:])
    else:
        convert(Path(sys.argv[1]), sys.argv[2:])
