"""Imported TopCoding assessment reports and the practice attempts on them (no GTK).

They live in a hidden folder of the notes folder (paths.assessments_dir()), so they go
where the notes go, one folder per imported report:

    .assessments/
      design_a_rate_limiter_2026-11-23T19-05-51/
        report.txt      the file as it was imported, byte for byte, so it can be read again
        report.json     the report as read, the chapter it belongs to, and how it was read
        draft.json      the practice attempt in progress
        attempts/
          2026-11-25T10-05-12Z.json    finished attempts, named in UTC (as backups.py names copies)

Every file is written in one step (files.atomic_write), and an import is written into a
hidden ".importing-…" folder that is then renamed into place, so it is there whole or
not at all. After a crash or a power cut:
- an import that stopped halfway leaves only its hidden folder, removed an hour later;
- a Replace that stopped between report.txt and report.json shows in report.json's
  sha256 of report.txt, and report.txt is read again, as it is when report.json was
  written by an older parser (assessment_txt.PARSER_VERSION);
- Finish Attempt marks draft.json finished before it moves it into attempts/, so a draft
  found marked finished is moved there when it is next read.

Sync tools carry the folder to other computers. A draft that another computer changed
since this one read it is kept as an attempt "from another computer" before this
computer's draft is written over it: neither is lost, but they aren't merged.

Fields this version doesn't know are kept when a file is written again, as in chapters.
"""
from __future__ import annotations

import difflib
import hashlib
import json
import logging
import os
import re
import shutil
import time
import unicodedata
import uuid
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

from . import assessment_txt, custom_test_txt as ct, library
from .assessment_txt import MAX_BYTES, PARSER_VERSION, Report
from .files import atomic_write, sync_folder
from .model import fit_name

log = logging.getLogger(__name__)

FORMAT = "notterizmus-assessment/1"
ATTEMPT_FORMAT = "notterizmus-attempt/1"
REPORT_TXT, REPORT_JSON, DRAFT, ATTEMPTS, RESULTS = "report.txt", "report.json", "draft.json", "attempts", "results"
ELSEWHERE = "another computer"  # the origin of a draft kept when this computer saved over it (before R35e)
MERGED = "merge"                 # the origin of the answers that lost when two drafts were merged
STALE_IMPORT = 3600  # seconds: a hidden import folder this old was left by a crash
MATCH = 0.8          # how alike (difflib's ratio) a chapter's title must be to be suggested
_STAMP = "%Y-%m-%dT%H-%M-%S"  # then "Z": attempts are named in UTC (CR26)
_REPORT_FIELDS = ("format", "parser_version", "imported", "source", "sha256", "chapter", "report")
_ATTEMPT_FIELDS = ("format", "started", "finished", "origin", "answers")
_LINK_FIELDS = ("file", "book", "number", "title")
_ANSWER_FIELDS = ("text", "revealed", "edited", "revealed_at")


@dataclass
class Link:
    """The chapter an assessment belongs to, as it was when they were linked: its file
    (relative to the notes folder), its book's folder, its number and its title.
    resolve() finds the chapter again after another program renamed, renumbered or
    moved it; the app's own changes are followed by follow_moves()."""
    file: str
    book: str = ""
    number: int | None = None
    title: str = ""
    extra: dict = field(default_factory=dict)

    def to_json(self):
        return {**self.extra, "file": self.file, "book": self.book, "number": self.number, "title": self.title}

    @classmethod
    def from_json(cls, d):
        number = d.get("number")
        if number is not None and type(number) is not int:
            raise TypeError(f"{number!r} isn't a chapter number")
        return cls(file=_str(d["file"]), book=_str(d.get("book")), number=number, title=_str(d.get("title")),
                   extra={k: v for k, v in d.items() if k not in _LINK_FIELDS})


@dataclass
class Assessment:
    """An imported report, as its folder's report.json has it."""
    folder: Path
    report: Report
    chapter: Link | None = None
    imported: datetime | None = None
    source: str = ""           # the imported file's name
    sha256: str = ""           # of the report.txt that report.json was written from
    parser_version: int = PARSER_VERSION
    format: str = FORMAT
    extra: dict = field(default_factory=dict)
    attempts: int = 0          # finished practice attempts (counted when read, not stored)
    has_draft: bool = False    # a practice attempt is in progress (the same)
    last_practice: object = None  # the PracticeScore of your last rated attempt (R38's V5; the same)

    @property
    def id(self):
        return self.folder.name

    def to_json(self):
        d = {
            "format": self.format,
            "parser_version": self.parser_version,
            "imported": _iso(self.imported),
            "source": self.source,
            "sha256": self.sha256,
            "chapter": None if self.chapter is None else self.chapter.to_json(),
            "report": self.report.to_json(),
        }
        for k, v in self.extra.items():
            d.setdefault(k, v)
        return d

    @classmethod
    def from_json(cls, folder, d):
        """Raises ValueError for data that isn't an assessment's."""
        try:
            chapter, version = d.get("chapter"), d.get("parser_version", 0)
            if type(version) is not int:
                raise TypeError(f"{version!r} isn't a parser version")
            return cls(folder=Path(folder), report=Report.from_json(d["report"]),
                       chapter=None if chapter is None else Link.from_json(chapter),
                       imported=_when(d.get("imported")), source=_str(d.get("source")),
                       sha256=_str(d.get("sha256")), parser_version=version,
                       format=_str(d.get("format")) or FORMAT,
                       extra={k: v for k, v in d.items() if k not in _REPORT_FIELDS})
        except (AttributeError, KeyError, TypeError) as e:
            raise ValueError(f"{REPORT_JSON} isn't an assessment's") from e


@dataclass
class Answer:
    text: str = ""
    revealed: bool = False  # the original answer, the sample answer, the score and feedback were shown
    extra: dict = field(default_factory=dict)
    # when its text or revealed last changed (write_draft sets it), to merge drafts by
    edited: datetime | None = field(default=None, compare=False)
    # when it was first saved as revealed (write_draft sets it, R38's P7); None when an
    # older version revealed it, or it isn't revealed
    revealed_at: datetime | None = field(default=None, compare=False)

    def is_blank(self):
        return not self.text.strip() and not self.revealed and not self.extra and self.edited is None

    @property
    def changed_after_reveal(self):
        """Whether its text changed after its Reveal (R38's P7): it was edited later than it
        was revealed. Revealing an answer after writing it, to compare, doesn't count."""
        return (self.revealed and self.revealed_at is not None and self.edited is not None
                and _second(self.edited) > _second(self.revealed_at))

    def same_as(self, other):
        """The same text (all blank counts as none) and revealed alike."""
        def content(answer):
            return answer.text if answer.text.strip() else "", answer.revealed
        return content(self) == content(other)

    def copy(self):
        return Answer(self.text, self.revealed, dict(self.extra), self.edited, self.revealed_at)

    def to_json(self):
        return {**self.extra, "text": self.text, "revealed": self.revealed,
                **({"edited": _iso(self.edited)} if self.edited else {}),
                **({"revealed_at": _iso(self.revealed_at)} if self.revealed_at else {})}


@dataclass
class Attempt:
    """A practice attempt: the one in progress (draft.json) or a finished one."""
    started: datetime | None = None   # when it was first saved
    finished: datetime | None = None
    answers: dict = field(default_factory=dict)  # {question number: Answer}
    origin: str = ""                  # ELSEWHERE: a draft kept from another computer
    format: str = ATTEMPT_FORMAT
    extra: dict = field(default_factory=dict)
    # Not stored. disk: draft.json as this attempt last read or wrote it (the conflict check);
    # base: its answers then, which the other computer's changes are told from. set_aside: an
    # unreadable draft.json was kept under this name. merged_in: {number: Answer} the last
    # write took from the other computer's draft, for the page to show.
    disk: tuple | None = field(default=None, compare=False, repr=False)
    base: dict | None = field(default=None, compare=False, repr=False)
    set_aside: Path | None = field(default=None, compare=False, repr=False)
    merged_in: dict = field(default_factory=dict, compare=False, repr=False)
    path: Path | None = field(default=None, compare=False, repr=False)  # a finished one's file (read_attempt)

    def answer(self, number):
        return self.answers.get(number) or Answer()

    def drafted(self):
        """The numbers of the questions answered in this attempt."""
        return {n for n, a in self.answers.items() if a.text.strip()}

    def revealed(self):
        return {n for n, a in self.answers.items() if a.revealed}

    def is_empty(self):
        return not self.drafted() and not self.revealed()

    def same_as(self, other):
        def content(attempt):
            return {n: (a.text, a.revealed) for n, a in attempt.answers.items() if a.text.strip() or a.revealed}
        return content(self) == content(other)

    def snapshot(self):
        """{number: a copy of its Answer}: the base for the next write."""
        return {n: a.copy() for n, a in self.answers.items()}

    def to_json(self):
        d = {
            "format": self.format,
            "started": _iso(self.started),
            "finished": _iso(self.finished),
            **({"origin": self.origin} if self.origin else {}),
            "answers": {str(n): a.to_json() for n, a in sorted(self.answers.items()) if not a.is_blank()},
        }
        for k, v in self.extra.items():
            d.setdefault(k, v)
        return d

    @classmethod
    def from_json(cls, d):
        """Raises ValueError for data that isn't an attempt."""
        try:
            answers = {}
            for key, value in (d.get("answers") or {}).items():
                revealed = value.get("revealed", False)
                if type(revealed) is not bool:
                    raise TypeError(f"{revealed!r} isn't true or false")
                answers[int(key)] = Answer(_str(value.get("text")), revealed,
                                           {k: v for k, v in value.items() if k not in _ANSWER_FIELDS},
                                           _when(value.get("edited")), _when(value.get("revealed_at")))
            return cls(started=_when(d.get("started")), finished=_when(d.get("finished")), answers=answers,
                       origin=_str(d.get("origin")), format=_str(d.get("format")) or ATTEMPT_FORMAT,
                       extra={k: v for k, v in d.items() if k not in _ATTEMPT_FIELDS})
        except (AttributeError, KeyError, TypeError, ValueError) as e:
            raise ValueError("this isn't a practice attempt") from e


class Gone(ValueError):
    """What a results file is for isn't there: its test, assessment or attempt (R37's G1,
    R38's K2)."""


@dataclass
class AttemptFile:
    """A finished attempt, known by its name only until read_attempt() reads it."""
    when: datetime  # when it was finished, in local time
    path: Path


def count_words(text):
    return len(text.split())


# How TopCoding's report page colors scores (its script, read on 2026-11-26 from report
# 24). A question's: 0.8 and up green, 0.5 and up amber, below that red; an unanswered
# question scores 0, so it is red too, and an ungraded one has no color. The final
# result's: by its percentage to one decimal, as the page shows it, 80 and up green, 65
# and up amber, below that red (the page's blue while it is ungraded: no color here).
GOOD, PARTIAL, POOR = "good", "partial", "poor"
GOOD_FROM, PARTIAL_FROM = Fraction(4, 5), Fraction(1, 2)
FINAL_GOOD_FROM, FINAL_PARTIAL_FROM = 80, 65  # percent


def result_category(score):
    """GOOD, PARTIAL or POOR for a question's original score (assessment_txt.Points), as
    TopCoding colors it; None for an ungraded question (no score). TopCoding's questions
    are out of 1; a score out of more counts as its share of that. Exact, as the file
    writes it: 0.8 is GOOD and 0.79 PARTIAL, whatever binary floating point would make of
    them."""
    if score is None:
        return None
    try:
        share = _share(score)
    except (ValueError, ZeroDivisionError):  # not a score a report can have
        return None
    return GOOD if share >= GOOD_FROM else PARTIAL if share >= PARTIAL_FROM else POOR


def final_category(report):
    """GOOD, PARTIAL or POOR for a report's final result, as TopCoding colors it; None while
    it is ungraded. By the percentage to one decimal that the page shows and compares: the
    file's own ("37.4"), else worked out from the points, rounded half up."""
    if report.final_result is None:
        return None
    try:
        percent = (Fraction(report.final_percent.replace(",", ".")) if report.final_percent
                   else Fraction(int(_share(report.final_result) * 1000 + Fraction(1, 2)), 10))
    except (ValueError, ZeroDivisionError):  # not a result a report can have
        return None
    return GOOD if percent >= FINAL_GOOD_FROM else PARTIAL if percent >= FINAL_PARTIAL_FROM else POOR


def _share(points):
    """got / out_of, exact as the file writes them (a decimal comma too)."""
    return Fraction(points.got.replace(",", ".")) / Fraction(points.out_of.replace(",", "."))


# -- assessments --------------------------------------------------------------------------

def list_all(root, now=None):
    """(assessments, unreadable): the assessments in root, the most recently completed
    first, and [(folder, reason)] for the folders that can't be read as one. Also removes
    what imports stopped by a crash left behind."""
    root = Path(root)
    try:
        entries = sorted(root.iterdir())
    except FileNotFoundError:
        return [], []
    found, broken = [], []
    for d in entries:
        if d.name.startswith(".importing-"):
            _remove_stale_import(d, now)
        if d.name.startswith(".") or not d.is_dir():
            continue
        try:
            found.append(load(d))
        except (OSError, ValueError) as e:
            broken.append((d, str(e)))
    found.sort(key=lambda a: a.report.title.casefold())
    found.sort(key=lambda a: a.report.completed_at or datetime.min, reverse=True)
    return found, broken


def load(folder):
    """The assessment in folder. report.json is written again from report.txt when it
    doesn't match it (a Replace stopped halfway) or an older parser wrote it, and rebuilt
    from it, without its chapter, when it can't be read. Raises OSError or ValueError if
    neither file can be read."""
    folder = Path(folder)
    a = error = None
    try:
        a = Assessment.from_json(folder, _read_json(folder / REPORT_JSON))
    except (OSError, ValueError) as e:
        error = e
    try:
        raw = (folder / REPORT_TXT).read_bytes()
    except OSError:
        if a is None:
            raise error from None
        raw = None
    if raw is not None:
        digest = hashlib.sha256(raw).hexdigest()
        if a is None or a.sha256 != digest or a.parser_version < PARSER_VERSION:
            try:
                report = assessment_txt.parse(raw)
            except ValueError as e:
                if a is None:
                    raise ValueError(f"neither {REPORT_JSON} ({error}) nor {REPORT_TXT} ({e}) can be read") from e
            else:  # (a report.txt the parser now refuses keeps the report as it was read)
                if a is None:
                    a = Assessment(folder, report, imported=_modified(folder / REPORT_TXT))
                a = replace(a, report=report, sha256=digest, parser_version=PARSER_VERSION)
                try:
                    _write_json(folder / REPORT_JSON, a.to_json())
                except OSError as e:  # read again next time
                    log.warning("can't update %s: %s", folder / REPORT_JSON, e)
    a.attempts = len(_attempt_names(folder))
    a.has_draft = (folder / DRAFT).is_file()
    a.last_practice = _last_practice(a)
    return a


def _last_practice(a):
    """The PracticeScore of the newest attempt with results (R38's V5), or None. Results
    that can't be read are passed over."""
    try:
        rated = {p.stem for p in (Path(a.folder) / RESULTS).glob("*.txt")}
    except OSError:
        return None
    for name in sorted(_attempt_names(a.folder), reverse=True):
        if name[:-len(".json")] not in rated:
            continue
        try:
            attempt = read_attempt(Path(a.folder) / ATTEMPTS / name)
            stored = read_results(a, attempt)
        except (OSError, ValueError) as e:
            log.warning("can't read the results of %s: %s", name, e)
            continue
        if stored is not None:
            return practice_score(attempt, stored.doc)
    return None


def read_import(path):
    """(the file's bytes, the report in them) for importing the file at path. Raises
    OSError if it can't be read, assessment_txt.ReportError if it isn't a report."""
    with open(path, "rb") as f:
        data = f.read(MAX_BYTES + 1)  # parse() refuses a larger file; no need to read all of it
    return data, assessment_txt.parse(data)


def find_duplicate(found, report):
    """The assessment among found that report is another download of, or None."""
    key = report.key
    return next((a for a in found if a.report.key == key), None)


def import_report(root, data, report=None, source="", chapter=None, now=None):
    """Store the report in data (a TopCoding report file's bytes; report, if given, is
    what parse() read from them) as a new assessment in root, and return it."""
    report = assessment_txt.parse(data) if report is None else report
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    now = _now(now)
    stage = root / f".importing-{uuid.uuid4().hex[:12]}"  # hidden: never listed
    stage.mkdir()
    try:
        a = Assessment(stage, report, chapter=chapter, imported=now, source=source,
                       sha256=hashlib.sha256(data).hexdigest())
        with atomic_write(stage / REPORT_TXT, binary=True) as f:
            f.write(data)
        _write_json(stage / REPORT_JSON, a.to_json())
        target = _free_name(root, folder_name(report, now))
        stage.rename(target)
    except BaseException:
        shutil.rmtree(stage, ignore_errors=True)
        raise
    sync_folder(root)
    return replace(a, folder=target)


def folder_name(report, now=None):
    """An assessment's folder name: its title and when it was completed (else imported)."""
    slug = re.sub(r"[\W_]+", "_", report.title.casefold()).strip("_") or "assessment"
    when = report.completed_at or _now(now)
    return f"{fit_name(slug, 120).rstrip('_')}_{when.strftime(_STAMP)}"


def replace_report(a, data, report=None, source="", now=None):
    """Put another download of the same report (its graded one, say) in place of a's,
    keeping its chapter, its draft and its attempts; returns the assessment as it is now.
    report.txt goes first: report.json's sha256 shows a Replace that stopped in between,
    and load() completes it."""
    report = assessment_txt.parse(data) if report is None else report
    current = load(a.folder)
    if report.key != current.report.key:
        raise ValueError(f"“{report.title}” isn't another download of the report imported as “{current.report.title}”")
    with atomic_write(current.folder / REPORT_TXT, binary=True) as f:
        f.write(data)
    new = replace(current, report=report, sha256=hashlib.sha256(data).hexdigest(),
                  parser_version=PARSER_VERSION, imported=_now(now), source=source or current.source)
    _write_json(new.folder / REPORT_JSON, new.to_json())
    return new


def set_chapter(a, chapter):
    """Link a's report to chapter (a Link, or None for none); returns the assessment as it is now."""
    new = replace(load(a.folder), chapter=chapter)
    _write_json(new.folder / REPORT_JSON, new.to_json())
    return new


# -- results of attempts, a test's (R37's G) or a practice attempt's (R38's K) ----------

RESULTS_FORMAT = "notterizmus-test-results/1"  # results/<attempt>.json
EARLIER = "earlier"
_RESULTS_FIELDS = ("format", "attempt_id", "imported", "source", "sha256", "total", "scores", "rated", "rater")


@dataclass
class StoredResults:
    """An attempt's imported results: the file as read, and how it came."""
    doc: object  # custom_test_txt.Results
    path: Path
    imported: datetime | None = None
    source: str = ""
    sha256: str = ""

    @property
    def total(self):
        return self.doc.total_score


def results_file(t, attempt):
    """results/<attempt>.txt: where an attempt's results are kept (R37's G4, R38's K1). t is a
    custom test or an assessment, and attempt one of its attempts, with its path."""
    return Path(t.folder) / RESULTS / f"{attempt.path.stem}.txt"


def store_results(t, attempt, data, doc, source="", now=None):
    """Keep data, results checked by custom_tests.find_results_attempt() or
    find_results_practice(), as the attempt's (t a test or an assessment, attempt one with
    its path and attempt_id): byte for
    byte as results/<attempt>.txt, then what was read as its .json (G4). Results the
    attempt had already go to results/earlier/ first (Replace). Returns StoredResults."""
    path = results_file(t, attempt)
    path.parent.mkdir(exist_ok=True)
    now = _now(now)
    if path.exists():
        earlier = path.parent / EARLIER
        earlier.mkdir(exist_ok=True)
        aside = f"{path.stem} replaced {now.astimezone(timezone.utc):{_STAMP}}Z"
        old_json = path.with_suffix(".json")
        if old_json.exists():
            os.replace(old_json, earlier / f"{aside}.json")
        os.replace(path, earlier / f"{aside}.txt")
        sync_folder(earlier)
    with atomic_write(path, binary=True) as f:
        f.write(data)
    stored = StoredResults(doc, path, now, source, hashlib.sha256(data).hexdigest())
    _write_json(path.with_suffix(".json"), _results_json(stored, attempt.attempt_id))
    return stored


def read_results(t, attempt):
    """The attempt's results (StoredResults), or None if it has none. Raises OSError or
    custom_test_txt.TestFileError for results that can't be read."""
    path = results_file(t, attempt)
    try:
        data = path.read_bytes()
    except FileNotFoundError:
        return None
    stored = StoredResults(ct.parse(data), path, sha256=hashlib.sha256(data).hexdigest())
    try:
        d = _read_json(path.with_suffix(".json"))
        if d.get("sha256") == stored.sha256:
            stored.imported, stored.source = _when(d.get("imported")), _str(d.get("source"))
    except (OSError, ValueError, AttributeError):
        pass
    return stored


def _results_json(stored, attempt_id):
    doc = stored.doc
    return {"format": RESULTS_FORMAT, "attempt_id": attempt_id, "imported": _iso(stored.imported),
            "source": stored.source, "sha256": stored.sha256, "total": str(doc.total_score),
            "scores": {str(q.number): str(q.score) for q in doc.questions},
            "rated": None if doc.rated is None else doc.rated.at.isoformat(), "rater": doc.rater}


def _results_total(folder, stem):
    """The total of the results kept for the attempt named stem (a ct.Score), or None.
    From results/<stem>.json, or else read from the .txt, whose .json is written again
    (the .txt back from the Trash by Undo, or a write that stopped in between)."""
    path = Path(folder) / RESULTS / f"{stem}.txt"
    if not path.is_file():
        return None
    try:
        d = _read_json(path.with_suffix(".json"))
        return ct.parse_score(d["total"], total=True, name="Total score")
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        pass
    try:
        data = path.read_bytes()
        stored = StoredResults(ct.parse(data), path, _modified(path), "", hashlib.sha256(data).hexdigest())
    except (OSError, ValueError) as e:
        log.warning("can't read %s: %s", path, e)
        return None
    try:
        _write_json(path.with_suffix(".json"), _results_json(stored, stored.doc.attempt_id))
    except OSError as e:
        log.warning("can't write %s: %s", path.with_suffix(".json"), e)
    return stored.total


# -- practice attempts --------------------------------------------------------------------

def read_draft(a, now=None):
    """The practice attempt in progress: a new one if there is none. A draft marked
    finished was being finished when the app stopped: it goes into the attempts now, and
    a new one follows it. An unreadable draft is kept under another name (see
    Attempt.set_aside), so that nothing is written over it. Raises OSError."""
    path = Path(a.folder) / DRAFT
    disk = _disk_state(path)
    if disk is None:
        return Attempt()
    try:
        attempt = Attempt.from_json(_read_json(path))
    except ValueError:
        return Attempt(set_aside=_set_aside(path, now))
    if attempt.finished is not None:
        _archive(path, attempt.finished)
        return Attempt()
    attempt.disk = disk
    attempt.base = attempt.snapshot()
    return attempt


def write_draft(a, attempt, now=None):
    """Save attempt as the draft in progress, its changed answers dated now (Answer.edited).
    If draft.json changed since attempt was read or written, another computer (through a
    sync tool) changed it, and the two are merged question by question (R35e): a question
    only one side changed takes that side's answer; one both changed takes the newer edit,
    and the other answer is kept in an attempt (origin MERGED). The answers taken from the
    other draft are in attempt.merged_in. Returns that attempt's path, or None."""
    now = _now(now)
    path = Path(a.folder) / DRAFT
    _date_changes(attempt, now)
    attempt.merged_in = {}
    kept = None
    disk = _disk_state(path)
    if disk is not None and disk != attempt.disk:
        kept = _merge_theirs(path, attempt, now)
    if attempt.started is None:
        attempt.started = now
    _write_json(path, attempt.to_json())
    attempt.disk = _disk_state(path)
    attempt.base = attempt.snapshot()
    return kept


def _date_changes(attempt, now):
    """Date the answers that changed since attempt.base now; the others keep their dates.
    An answer saved revealed for the first time is dated revealed now (R38's P7), with the
    text it has, so text typed before its Reveal doesn't count as changed after it. An
    answer an older version revealed, without a date, whose text changes now, is dated
    revealed at its last edit before (or the attempt's start): the change came after it."""
    base = attempt.base or {}
    for n, answer in attempt.answers.items():
        old = base.get(n, Answer())
        if answer.same_as(old):
            answer.edited, answer.revealed_at = old.edited, old.revealed_at
            continue
        answer.edited = now
        if not answer.revealed:
            answer.revealed_at = None
        elif not old.revealed:
            answer.revealed_at = now
        else:
            answer.revealed_at = old.revealed_at or old.edited or attempt.started or now
            if _second(answer.edited) <= _second(answer.revealed_at):
                # Changed in the second it was revealed: dated a second on, as the files
                # keep seconds only, so that it is still told changed after its Reveal.
                answer.edited = _second(answer.revealed_at) + timedelta(seconds=1)


def _merge_theirs(path, attempt, now):
    try:
        theirs = Attempt.from_json(_read_json(path))
    except ValueError:
        attempt.set_aside = _set_aside(path, now)
        return None
    base = attempt.base or {}
    lost = {}
    for n in sorted(set(attempt.answers) | set(theirs.answers)):
        mine, other, old = attempt.answer(n), theirs.answer(n), base.get(n, Answer())
        if mine.same_as(other) or other.same_as(old):
            continue  # the same, or only this computer changed it
        if not mine.same_as(old) and _older(other, mine):
            winner, loser = mine, other  # both changed it: this computer's edit is newer
        else:
            winner, loser = other, mine  # only they changed it, or theirs is newer
            attempt.answers[n] = other.copy()
            attempt.merged_in[n] = other.copy()
        # kept: an edit that lost to a newer one, or text the winner cleared (else it's gone)
        if loser.text.strip() and (not loser.same_as(old) or not winner.text.strip()) \
                or loser.revealed and not loser.same_as(old):
            lost[n] = loser.copy()
    if not lost:
        return None
    target = _attempt_path(path.parent, now)
    _write_json(target, Attempt(started=theirs.started or attempt.started, finished=now, answers=lost,
                                origin=MERGED).to_json())
    return target


def _older(a, b):
    """Whether answer a was edited before b. An answer with no date (written before
    R35e) is the older; a tie goes to b."""
    return (a.edited is None) or (b.edited is not None and a.edited <= b.edited)


def finish(a, attempt, now=None):
    """Finish attempt: it is kept among the attempts, and the next one starts blank.
    Returns (its path, the path of an attempt kept from another computer or None).
    draft.json is marked finished first, then moved: read_draft() completes a finish
    that stopped in between."""
    now = _now(now)
    attempt.finished = now
    try:
        kept = write_draft(a, attempt, now)
    except BaseException:
        attempt.finished = None
        raise
    return _archive(Path(a.folder) / DRAFT, now), kept


def list_attempts(a):
    """Finished attempts, newest first, by their names only: read_attempt() reads one."""
    folder = Path(a.folder) / ATTEMPTS
    out = []
    for name in _attempt_names(a.folder):
        try:
            when = datetime.strptime(name[:-len("Z.json")], _STAMP).replace(tzinfo=timezone.utc).astimezone()
        except (ValueError, OverflowError):
            continue
        out.append(AttemptFile(when, folder / name))
    out.sort(key=lambda f: f.when, reverse=True)
    return out


def read_attempt(path):
    """A finished attempt. Raises OSError or ValueError."""
    attempt = Attempt.from_json(_read_json(path))
    attempt.path = Path(path)
    return attempt


def last_attempt(a):
    """The attempt you finished last, or None: the newest one that can be read, leaving
    out drafts kept from another computer (ELSEWHERE) and answers set aside in a merge
    (MERGED), which you didn't finish."""
    for f in list_attempts(a):
        try:
            attempt = read_attempt(f.path)
        except (OSError, ValueError):
            continue
        if attempt.origin not in (ELSEWHERE, MERGED):
            return attempt
    return None



# -- practice answers files (R38's P) ------------------------------------------------------

TEST_ID_PREFIX = "topcoding-"
PRACTICE_INSTRUCTIONS = ("A practice attempt at a TopCoding assessment. Each question is worth 1 point, as on "
                         "TopCoding. A question without an answer wasn't practised.")


class NoSample(ValueError):
    """A question without a sample answer, so the attempt can't be rated (P5)."""

    def __init__(self, number):
        super().__init__(f"question {number} has no sample answer, which rating needs")
        self.number = number


@dataclass
class Practice:
    """One of your finished practice attempts, which can be rated (P4): its file, the
    attempt as read, its number among them (oldest first) and its Attempt ID (P3)."""
    path: Path
    attempt: Attempt
    number: int
    attempt_id: str

    @property
    def started(self):
        return self.attempt.started or self.attempt.finished


def test_id(a):
    """The Test ID of the assessment's practice answers files (P2): "topcoding-", the
    title's slug in Latin letters and digits (none for a Bulgarian title), and 8 hex digits
    of the SHA-256 of its folder's name, at most 80 characters. Replace keeps the folder,
    so the ID stays."""
    latin = unicodedata.normalize("NFKD", a.report.title.lower()).encode("ascii", "ignore").decode("ascii")
    digest = hashlib.sha256(Path(a.folder).name.encode("utf-8")).hexdigest()[:8]
    room = 80 - len(TEST_ID_PREFIX) - 1 - len(digest)
    slug = re.sub(r"[^a-z0-9]+", "-", latin).strip("-")[:room].strip("-")
    return f"{TEST_ID_PREFIX}{slug}-{digest}" if slug else f"{TEST_ID_PREFIX}{digest}"


def practice_attempts(a):
    """Your finished attempts at the assessment, which can be rated (P4), newest first:
    not drafts kept from another computer or answers set aside in a merge (ELSEWHERE,
    MERGED), as last_attempt() leaves them out, nor files that can't be read. Their
    numbers and Attempt IDs count only these, oldest first, by file name: an Attempt ID
    is when the attempt started, in UTC (P3), a second more where an earlier one has it."""
    found = []
    for name in sorted(_attempt_names(a.folder)):
        path = Path(a.folder) / ATTEMPTS / name
        try:
            attempt = read_attempt(path)
        except (OSError, ValueError):
            continue
        if attempt.finished is not None and attempt.origin not in (ELSEWHERE, MERGED):
            found.append((path, attempt))
    out, used = [], set()
    for number, (path, attempt) in enumerate(found, 1):
        when = (attempt.started or attempt.finished).astimezone(timezone.utc).replace(microsecond=0)
        while ct.attempt_id(when) in used:
            when += timedelta(seconds=1)
        used.add(ct.attempt_id(when))
        out.append(Practice(path, attempt, number, ct.attempt_id(when)))
    return out[::-1]


def answers_doc(a, practice, exported, app, language=None, tz=None):
    """A practice attempt as an answers file (custom_test_txt.Answers, P1), rated blind
    (D2): each of the report's questions as an open question of 1 point with its sample
    answer, and your practice answer, without your original answer, its score or its
    feedback. "Revealed: yes" marks an answer changed after its Reveal (P7). language is
    the linked chapter's, as the spell checker tells it; dates are in tz (None: this
    computer's time zone). Raises NoSample for a question without a sample answer (P5)."""
    def stamp(when):
        return ct.Stamp(when.astimezone(tz).replace(microsecond=0))

    attempt, report = practice.attempt, a.report
    questions = []
    for q in report.questions:
        if not (q.sample or "").strip():
            raise NoSample(q.number)
        answer = attempt.answer(q.number)
        questions.append(ct.Question(number=q.number, type="open", prompt=q.prompt, sample_answer=q.sample,
                                     answer=answer.text if answer.text.strip() else None,
                                     revealed=answer.changed_after_reveal))
    finished = stamp(attempt.finished)
    started = stamp(min(practice.started, attempt.finished))
    spent = int((finished.at - started.at).total_seconds())
    link = a.chapter
    chapters = []
    if link is not None and (link.number is not None or link.title):
        chapters = [ct.Chapter(None if link.number is None else str(link.number), link.title or None)]
    return ct.Answers(
        title=report.title, test_id=test_id(a), attempt_id=practice.attempt_id, started=started,
        finished=finished, time_spent=spent, time_bracket="none", questions=questions,
        attempt_number=practice.number, assessment=_assessment_field(report), language=language,
        book=(link.book or None) if link is not None else None, chapters=chapters, exported=stamp(exported),
        app=app, instructions=PRACTICE_INSTRUCTIONS)


def _assessment_field(report):
    """The answers file's "Assessment": "Design a Rate Limiter, completed 2026-11-23
    19:05:51 +02:00", or the title alone when it isn't known when (D3)."""
    if report.completed_at is None:
        return report.title
    return f"{report.title}, completed {ct.Stamp(report.completed_at.replace(microsecond=0))}"


@dataclass
class PracticeScore:
    """An attempt score (D4, D5): the practice scores added up over the questions you
    answered and didn't change after their Reveal, each out of 1."""
    got: Decimal
    counted: int           # the questions it counts
    questions: int         # all of the assessment's
    changed: tuple = ()    # the numbers of those rated but left out: changed after their Reveal

    @property
    def score(self):
        """As a ct.Score with its percentage: "4.3 / 5 (86.0%)"; None when it counts none."""
        if not self.counted:
            return None
        return ct.Score(self.got, Decimal(self.counted), ct.percent(self.got, self.counted))

    def __str__(self):
        """ "4.3 / 5 (86.0%) on 5 of 19 questions" (K3), or "no questions practised"."""
        if not self.counted:
            return "no questions practised"
        return f"{self.score} on {self.counted} of {self.questions} question{'s' if self.questions != 1 else ''}"


def practice_score(attempt, results):
    """The attempt score (PracticeScore) of a practice attempt from its results
    (custom_test_txt.Results)."""
    got, counted, changed = Decimal(0), 0, []
    for q in results.questions:
        answer = attempt.answer(q.number)
        if not answer.text.strip():
            continue
        if answer.changed_after_reveal:
            changed.append(q.number)
            continue
        got += q.score.got
        counted += 1
    return PracticeScore(got, counted, len(results.questions), tuple(changed))


@dataclass
class Rated:
    """A practice attempt with its results, for Practice Scores (R38's V1)."""
    practice: Practice
    results: object = None  # StoredResults, or None: not rated
    score: PracticeScore | None = None
    error: str = ""         # why its results can't be read


def practice_scores(a):
    """Your practice attempts (practice_attempts), newest first, each with its results and
    attempt score."""
    out = []
    for practice in practice_attempts(a):
        try:
            stored = read_results(a, practice)
        except (OSError, ValueError) as e:
            out.append(Rated(practice, error=str(getattr(e, "strerror", None) or e)))
            continue
        out.append(Rated(practice, stored, None if stored is None else practice_score(practice.attempt, stored.doc)))
    return out


def last_rated(a):
    """(the attempt you finished last, its results or None) for the question list (V4);
    (None, None) without one. Results that can't be read count as none."""
    attempt = last_attempt(a)
    if attempt is None or attempt.path is None:
        return attempt, None
    try:
        return attempt, read_results(a, attempt)
    except (OSError, ValueError) as e:
        log.warning("can't read the results of %s: %s", attempt.path, e)
        return attempt, None


def results_of(a, path):
    """The results of the finished attempt in the file at path (StoredResults), or None.
    Raises OSError or ValueError for results that can't be read."""
    return read_results(a, AttemptFile(None, Path(path)))


@dataclass
class PracticeResultsFound:
    """A results file's assessment and practice attempt (K2), checked against it: earlier
    is the attempt score of the results the attempt has already, which Replace puts aside
    (their total, a ct.Score, when they can't be read)."""
    assessment: Assessment
    practice: Practice
    earlier: object = None  # PracticeScore


def find_results_practice(root, doc):
    """The assessment and practice attempt the results doc is for (K2), after checking it
    against the attempt's answers file as Import checks a test's (R37's G2, D11). None if
    no assessment's practice has its Test ID. Raises Gone when the attempt isn't there, or
    custom_test_txt.TestFileError naming the line and question that don't fit."""
    if not doc.test_id.startswith(TEST_ID_PREFIX):
        return None
    found, _broken = list_all(root)
    a = next((a for a in found if test_id(a) == doc.test_id), None)
    if a is None:
        return None
    practice = next((p for p in practice_attempts(a) if p.attempt_id == doc.attempt_id), None)
    if practice is None:
        try:
            started = datetime.strptime(doc.attempt_id, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
            when = f" started {day_and_time(started.astimezone(), comma=True)}"
        except ValueError:
            when = f" {doc.attempt_id}"
        raise Gone(f"these results are for a practice attempt at “{a.report.title}”{when}, which isn't there: it "
                   "was made on another computer, or its file was removed")
    ct.check_against(doc, answers_doc(a, practice, exported=practice.attempt.finished, app=""))
    try:
        stored = read_results(a, practice)
        earlier = None if stored is None else practice_score(practice.attempt, stored.doc)
    except (OSError, ValueError):
        earlier = _results_total(a.folder, practice.path.stem)
    return PracticeResultsFound(a, practice, earlier)

def _attempt_names(folder):
    try:
        names = os.listdir(Path(folder) / ATTEMPTS)
    except OSError:
        return []
    return [n for n in names if n.endswith("Z.json") and not n.startswith(".")]


def _attempt_path(folder, when):
    """A free name in folder's attempts for an attempt finished at when."""
    attempts = Path(folder) / ATTEMPTS
    attempts.mkdir(exist_ok=True)
    when = when.astimezone(timezone.utc).replace(microsecond=0)
    while (path := attempts / f"{when.strftime(_STAMP)}Z.json").exists():
        when += timedelta(seconds=1)  # two in the same second: keep both
    return path


def _archive(draft, when):
    target = _attempt_path(draft.parent, when)
    draft.rename(target)
    sync_folder(target.parent)
    sync_folder(draft.parent)
    return target


def _set_aside(path, now):
    """Keep an unreadable draft under another name, so that a new one can be written."""
    stamp = _now(now).astimezone(timezone.utc).strftime(_STAMP)
    target, n = path.with_name(f"draft-unreadable-{stamp}Z.json"), 2
    while target.exists():
        target, n = path.with_name(f"draft-unreadable-{stamp}Z-{n}.json"), n + 1
    path.rename(target)
    return target


# -- chapters -----------------------------------------------------------------------------

def link_for(path, notes_root):
    """A Link to the chapter at path."""
    path = Path(path)
    number, title = library.parse_name(path.stem)
    return Link(file=_relative(path, notes_root), book=path.parent.name, number=number, title=title)


def suggest(title, books):
    """The chapter among books (library.scan()'s) whose title is most like an
    assessment's title, ignoring case and punctuation and allowing for typos; None if
    none is alike enough."""
    want = _normal(title)
    if not want:
        return None
    best, best_ratio = None, 0.0
    for book in books:
        for ch in book.chapters:
            have = _normal(ch.title)
            if not have:
                continue
            if have == want:
                return ch
            ratio = max(_ratio(want, have), _ratio(_topic(want), _topic(have)))
            if ratio > best_ratio:
                best, best_ratio = ch, ratio
    return best if best_ratio >= MATCH else None


def resolve(link, books, notes_root):
    """The chapter among books that link points to, or None. By its file; failing that,
    in its book, by its title (renumbered) and then by its number (renamed); failing
    that, by its title in any book (moved). Each way counts only if it finds one chapter."""
    if link is None:
        return None
    chapters = [(book, ch) for book in books for ch in book.chapters]
    file = Path(link.file)
    file = file if file.is_absolute() else Path(notes_root) / file
    for _book, ch in chapters:
        if library.same_file(ch.path, file):
            return ch
    in_book = [ch for book, ch in chapters if book.path.name == link.book]
    title = _normal(link.title)
    for found in ([ch for ch in in_book if title and _normal(ch.title) == title],
                  [ch for ch in in_book if link.number is not None and ch.number == link.number],
                  [ch for _book, ch in chapters if title and _normal(ch.title) == title]):
        if len(found) == 1:
            return found[0]
    return None


def resolve_links(found, books, notes_root):
    """[(assessment, its chapter or None)] for the assessments found. A link found other
    than by its file (another program renamed or moved the chapter) is brought up to date."""
    out = []
    for a in found:
        ch = resolve(a.chapter, books, notes_root)
        if ch is not None and a.chapter.file != _relative(ch.path, notes_root):
            try:
                a = set_chapter(a, link_for(ch.path, notes_root))
            except (OSError, ValueError) as e:  # it is found again next time
                log.warning("can't update the chapter of %s: %s", a.folder, e)
        out.append((a, ch))
    return out


def follow_moves(root, moved, notes_root):
    """After chapters were renamed or moved ({old path: new path}, as library's changes
    return), link their assessments to the new paths. Returns the assessments changed;
    the first error is raised after the others were changed."""
    if not moved:
        return []
    where = {_relative(old, notes_root): new for old, new in moved.items()}
    found, _broken = list_all(root)
    changed, failed = [], None
    for a in found:
        if a.chapter is not None and a.chapter.file in where:
            try:
                changed.append(set_chapter(a, link_for(where[a.chapter.file], notes_root)))
            except (OSError, ValueError) as e:
                failed = failed or e
    if failed:
        raise failed
    return changed


def _relative(path, notes_root):
    """path relative to the notes folder, as a link stores it; a path elsewhere whole."""
    path = Path(path).resolve()
    try:
        return path.relative_to(Path(notes_root).resolve()).as_posix()
    except ValueError:
        return str(path)


def _normal(text):
    """A title for comparing: lower case, words only."""
    return " ".join(re.sub(r"[\W_]+", " ", text.casefold()).split())


def _topic(normal):
    """A normalized title without "design a": "design a url shortener" -> "url shortener"."""
    return re.sub(r"^design (?:an? |the )?", "", normal)


def _ratio(a, b):
    return difflib.SequenceMatcher(None, a, b).ratio() if a and b else 0.0


# -- files --------------------------------------------------------------------------------

def _read_json(path):
    with open(path, encoding="utf-8") as f:
        try:
            return json.load(f)
        except RecursionError as e:  # nested too deep to read
            raise ValueError(f"{Path(path).name} isn't readable") from e


def _write_json(path, data):
    text = json.dumps(data, ensure_ascii=False, indent=1) + "\n"
    with atomic_write(path) as f:
        f.write(text)


def _disk_state(path):
    """As model._disk_state: what tells one version of a file from another; None if there's none."""
    try:
        st = os.stat(path)
    except OSError:
        return None
    return st.st_ino, st.st_mtime_ns, st.st_size


def _free_name(root, name):
    target, n = root / name, 2
    while target.exists():
        target, n = root / f"{name}-{n}", n + 1
    return target


def _remove_stale_import(folder, now=None):
    try:
        age = (now.timestamp() if now else time.time()) - folder.stat().st_mtime
    except OSError:
        return
    if age > STALE_IMPORT:
        shutil.rmtree(folder, ignore_errors=True)


def _modified(path):
    try:
        return datetime.fromtimestamp(path.stat().st_mtime).astimezone()
    except OSError:
        return None


def _now(now=None):
    """now (default: the current time) as local time with its offset."""
    return (now or datetime.now()).astimezone()


_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def day_and_time(when, time=True, comma=False):
    """'8 Dec 15:02' (or '8 Dec', or '8 Dec, 15:02'), in English as the app's words are,
    whatever the locale's month names: strftime's %b follows LC_TIME, which GTK sets."""
    day = f"{when.day} {_MONTHS[when.month - 1]}"
    return day if not time else f"{day}{',' if comma else ''} {when:%H:%M}"

def _iso(when):
    return None if when is None else when.isoformat(timespec="seconds")


def _second(when):
    """when without its fraction of a second, as the files keep it."""
    return when.replace(microsecond=0)


def _when(value):
    if value is None:
        return None
    if not isinstance(value, str):
        raise TypeError(f"{value!r} isn't a date and time")
    when = datetime.fromisoformat(value)
    return when if when.tzinfo else when.astimezone()


def _str(value):
    if value is None:
        return ""
    if not isinstance(value, str):
        raise TypeError(f"{value!r} isn't text")
    return value
