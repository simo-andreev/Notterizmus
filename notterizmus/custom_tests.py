"""Custom tests (R37) imported into the notes folder, and their links to a book (no GTK).

They live in a hidden folder of the notes folder (paths.custom_tests_dir()), beside the
assessments' and apart from them, so an older version of the app never lists a test as an
assessment it can't read (R37, D9). One folder per test, named by its Test ID:

    .custom-tests/
      replication_and_partitioning_7f3c9a2e/
        test.txt        the imported file, byte for byte
        test.json       what was read from it (the facts the list and the test page show),
                        its link, how and when it was imported, and the sha256 of test.txt
        versions/<sha256>.txt   earlier versions of test.txt, kept by Replace
        draft.json, attempts/, results/   the attempts and their results (R37's phases 4 and 7)

Files are written as assessments.py writes them: each in one step, and an import in a
hidden ".importing-…" folder that is then renamed into place. A Replace keeps the old
test.txt in versions/ before it writes the new one, then test.json; test.json's sha256
shows a Replace that stopped in between, and load() completes it. Fields this version
doesn't know are kept when a file is written again.

A test is linked to a book and to some of its chapters (TestLink), either of which may be
left out. Its chapters are assessments.Link, found again after another program renamed
or moved them as assessments.resolve() finds a chapter; the app's own renames, moves and
book renames are followed by follow_moves()."""
from __future__ import annotations

import hashlib
import logging
import os
import re
import shutil
import uuid
from dataclasses import dataclass, field, replace
from datetime import datetime, timezone
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

from . import assessment_txt, assessments, custom_test_txt as ct, library
from .assessments import Link
from .exam_clock import time_spent
from .files import atomic_write, sync_folder

log = logging.getLogger(__name__)

FORMAT = "notterizmus-custom-test/1"
TEST_TXT, TEST_JSON, DRAFT, ATTEMPTS, RESULTS, VERSIONS = (
    "test.txt", "test.json", "draft.json", "attempts", "results", "versions")
STALE_IMPORT = assessments.STALE_IMPORT
MATCH = assessments.MATCH
_FIELDS = ("format", "test_id", "imported", "source", "sha256", "link", "test")
_LINK_FIELDS = ("book", "chapters")
_FACT_FIELDS = ("title", "questions", "single", "multiple", "open", "points", "target", "yellow", "language",
                "book", "chapters", "scoring", "instructions")
_OURS = re.compile(r"^\s*format\s*:\s*notterizmus-", re.IGNORECASE)  # a test, answers or results file's Format line


class InProgress(ValueError):
    """A test with an attempt in progress can't be replaced (R37, I2)."""


class NotImportable(ValueError):
    """A file that is neither of the custom tests' kinds nor a TopCoding report."""


class Gone(ValueError):
    """The test or the attempt a results file is for isn't there (R37, G1)."""


@dataclass
class TestLink:
    """The book a test belongs to (its folder's name; "" for none) and its chapters there."""
    book: str = ""
    chapters: list = field(default_factory=list)  # assessments.Link
    extra: dict = field(default_factory=dict)

    def to_json(self):
        return {**self.extra, "book": self.book, "chapters": [c.to_json() for c in self.chapters]}

    @classmethod
    def from_json(cls, d):
        chapters = d.get("chapters") or []
        if not isinstance(chapters, list):
            raise TypeError("a link's chapters aren't a list")
        return cls(_str(d.get("book")), [Link.from_json(c) for c in chapters],
                   {k: v for k, v in d.items() if k not in _LINK_FIELDS})


@dataclass
class Facts:
    """What the list and the test page show of a test, as read from its file."""
    title: str
    questions: int = 0
    single: int = 0
    multiple: int = 0
    open: int = 0
    points: str = "0"            # all the questions' points, as the files write numbers
    target: int | None = None    # seconds
    yellow: int | None = None    # seconds; None: the file doesn't say (80% of the target)
    language: str | None = None
    book: str | None = None      # the file's Book field
    chapters: list = field(default_factory=list)  # the file's Chapters, each as written: "5 Replication"
    scoring: str | None = None   # the file's Choice scoring; None: the app's default
    instructions: str | None = None
    extra: dict = field(default_factory=dict)

    @classmethod
    def of(cls, test):
        """The facts of a custom_test_txt.Test."""
        kinds = [q.type for q in test.questions]
        return cls(title=test.title, questions=len(kinds), single=kinds.count("single"),
                   multiple=kinds.count("multiple"), open=kinds.count("open"),
                   points=ct.format_number(sum((q.points for q in test.questions), Decimal(0))),
                   target=test.target_time, yellow=test.yellow_from, language=test.language, book=test.book,
                   chapters=[str(c) for c in test.chapters],
                   scoring=None if test.choice_scoring is None else str(test.choice_scoring),
                   instructions=test.instructions)

    def to_json(self):
        d = {"title": self.title, "questions": self.questions, "single": self.single, "multiple": self.multiple,
             "open": self.open, "points": self.points, "target": self.target, "yellow": self.yellow,
             "language": self.language, "book": self.book, "chapters": list(self.chapters), "scoring": self.scoring,
             "instructions": self.instructions}
        for k, v in self.extra.items():
            d.setdefault(k, v)
        return d

    @classmethod
    def from_json(cls, d):
        counts = [d.get(k, 0) for k in ("questions", "single", "multiple", "open")]
        times = [d.get(k) for k in ("target", "yellow")]
        if any(type(n) is not int for n in counts) or any(t is not None and type(t) is not int for t in times):
            raise TypeError("a test's counts or times aren't whole numbers")
        chapters = d.get("chapters") or []
        if not isinstance(chapters, list):
            raise TypeError("a test's chapters aren't a list")
        return cls(title=_str(d["title"]), questions=counts[0], single=counts[1], multiple=counts[2], open=counts[3],
                   points=_str(d.get("points")) or "0", target=times[0], yellow=times[1],
                   language=_opt(d.get("language")), book=_opt(d.get("book")), chapters=[_str(c) for c in chapters],
                   scoring=_opt(d.get("scoring")), instructions=_opt(d.get("instructions")),
                   extra={k: v for k, v in d.items() if k not in _FACT_FIELDS})


@dataclass
class CustomTest:
    """An imported test, as its folder's test.json has it."""
    folder: Path
    test_id: str
    facts: Facts
    link: TestLink | None = None
    imported: datetime | None = None
    source: str = ""           # the imported file's name
    sha256: str = ""           # of the test.txt that test.json was written from
    format: str = FORMAT
    extra: dict = field(default_factory=dict)
    attempts: int = 0          # finished attempts (counted when read, not stored)
    has_draft: bool = False    # an attempt is in progress (the same)
    draft_started: datetime | None = None  # when it started, if its draft can be read (the same)
    last_result: object = None  # the total of the newest attempt with results (ct.Score; the same)

    @property
    def id(self):
        return self.folder.name

    @property
    def title(self):
        return self.facts.title

    def to_json(self):
        d = {"format": self.format, "test_id": self.test_id, "imported": _iso(self.imported), "source": self.source,
             "sha256": self.sha256, "link": None if self.link is None else self.link.to_json(),
             "test": self.facts.to_json()}
        for k, v in self.extra.items():
            d.setdefault(k, v)
        return d

    @classmethod
    def from_json(cls, folder, d):
        """Raises ValueError for data that isn't a test's."""
        try:
            link = d.get("link")
            return cls(folder=Path(folder), test_id=_str(d["test_id"]), facts=Facts.from_json(d["test"]),
                       link=None if link is None else TestLink.from_json(link), imported=_when(d.get("imported")),
                       source=_str(d.get("source")), sha256=_str(d.get("sha256")),
                       format=_str(d.get("format")) or FORMAT,
                       extra={k: v for k, v in d.items() if k not in _FIELDS})
        except (AttributeError, KeyError, TypeError, ValueError) as e:
            raise ValueError(f"{TEST_JSON} isn't a test's") from e


@dataclass
class Found:
    """A file read for importing: its kind ("test", "answers", "results" or "report", a
    TopCoding report), its bytes, and what was read from them."""
    kind: str
    data: bytes
    doc: object  # custom_test_txt.Test, Answers or Results, or assessment_txt.Report


# -- reading files to import ---------------------------------------------------------------

def read_import(path):
    """The file at path, read for Import… (R37, I1). Raises OSError if it can't be read,
    or ValueError as sniff() does."""
    with open(path, "rb") as f:
        data = f.read(max(ct.MAX_BYTES, assessment_txt.MAX_BYTES) + 1)  # a larger file is refused anyway
    return sniff(data)


def read_import_text(text):
    """Text pasted from the clipboard, read as read_import() reads a file (R37, I8)."""
    return sniff(text.encode("utf-8"))


def sniff(data):
    """data as a Found, by its content: a file with a "Format: notterizmus-…" line near its
    top is one of the custom tests' kinds, and any other a TopCoding report. Raises
    custom_test_txt.TestFileError, assessment_txt.ReportError for a report broken inside a
    question, or NotImportable for a file that is neither."""
    head = data[:4096].decode("utf-8", "replace").splitlines()[:30]
    if any(_OURS.match(line) for line in head):
        doc = ct.parse(data)
        return Found(doc.kind, data, doc)
    try:
        return Found("report", data, assessment_txt.parse(data))
    except assessment_txt.ReportError as e:
        if e.question is not None:  # a report, broken inside a question: its own reason says where
            raise
        raise NotImportable("it isn't a Notterizmus test, answers or results file (no “Format: notterizmus-…” "
                            f"line after its title), nor a TopCoding report: {e}") from e


# -- tests ---------------------------------------------------------------------------------

def list_all(root, now=None):
    """(tests, unreadable): the tests in root by title, and [(folder, reason)] for the
    folders that can't be read as one. Also removes what imports stopped by a crash left."""
    root = Path(root)
    try:
        entries = sorted(root.iterdir())
    except FileNotFoundError:
        return [], []
    found, broken = [], []
    for d in entries:
        if d.name.startswith(".importing-"):
            assessments._remove_stale_import(d, now)
        if d.name.startswith(".") or not d.is_dir():
            continue
        try:
            found.append(load(d))
        except (OSError, ValueError) as e:
            broken.append((d, str(e)))
    found.sort(key=lambda t: (t.title.casefold(), t.id))
    return found, broken


def load(folder):
    """The test in folder. test.json is written again from test.txt when it doesn't match
    it (a Replace stopped halfway), and rebuilt from it, without its link, when it can't
    be read. Raises OSError or ValueError if neither file can be read."""
    folder = Path(folder)
    t = error = None
    try:
        t = CustomTest.from_json(folder, assessments._read_json(folder / TEST_JSON))
    except (OSError, ValueError) as e:
        error = e
    try:
        raw = (folder / TEST_TXT).read_bytes()
    except OSError:
        if t is None:
            raise error from None
        raw = None
    if raw is not None:
        digest = hashlib.sha256(raw).hexdigest()
        if t is None or t.sha256 != digest:
            try:
                doc = ct.parse(raw)
                if doc.kind != "test":
                    raise ct.TestFileError(f"{TEST_TXT} is {'an' if doc.kind == 'answers' else 'a'} {doc.kind} file")
            except ValueError as e:
                if t is None:
                    raise ValueError(f"neither {TEST_JSON} ({error}) nor {TEST_TXT} ({e}) can be read") from e
            else:  # (a test.txt that no longer reads keeps the test as it was read)
                if t is None:
                    t = CustomTest(folder, doc.test_id, Facts.of(doc), imported=assessments._modified(folder / TEST_TXT))
                t = replace(t, test_id=doc.test_id, facts=Facts.of(doc), sha256=digest)
                try:
                    _write_json(folder / TEST_JSON, t.to_json())
                except OSError as e:  # read again next time
                    log.warning("can't update %s: %s", folder / TEST_JSON, e)
    names = assessments._attempt_names(folder)
    t.attempts = len(names)
    t.last_result = next((total for total in (_results_total(folder, Path(n).stem) for n in
                                              sorted(names, reverse=True)) if total is not None), None)
    t.has_draft = (folder / DRAFT).is_file()
    t.draft_started = None
    if t.has_draft:
        try:
            t.draft_started = _when(assessments._read_json(folder / DRAFT).get("started"))
        except (OSError, ValueError, AttributeError):
            pass
    return t


def read_test(t):
    """The test itself, from its test.txt (custom_test_txt.Test). Raises OSError or ValueError."""
    doc = ct.parse((Path(t.folder) / TEST_TXT).read_bytes())
    if doc.kind != "test":
        raise ct.TestFileError(f"{TEST_TXT} isn't a test file")
    return doc


def folder_name(test_id):
    """A test's folder name: its Test ID, with "_" for "-" as the other hidden folders have."""
    return test_id.replace("-", "_")


def import_test(root, data, doc=None, source="", link=None, now=None):
    """Store the test in data (a test file's bytes; doc, if given, is what
    custom_test_txt.parse() read from them) in root, and return it."""
    doc = ct.parse(data) if doc is None else doc
    if doc.kind != "test":
        raise ValueError(f"this is {'an' if doc.kind == 'answers' else 'a'} {doc.kind} file, not a test")
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    stage = root / f".importing-{uuid.uuid4().hex[:12]}"  # hidden: never listed
    stage.mkdir()
    try:
        t = CustomTest(stage, doc.test_id, Facts.of(doc), link=link, imported=assessments._now(now), source=source,
                       sha256=hashlib.sha256(data).hexdigest())
        with atomic_write(stage / TEST_TXT, binary=True) as f:
            f.write(data)
        _write_json(stage / TEST_JSON, t.to_json())
        target = assessments._free_name(root, folder_name(doc.test_id))
        stage.rename(target)
    except BaseException:
        shutil.rmtree(stage, ignore_errors=True)
        raise
    sync_folder(root)
    return replace(t, folder=target)


def find_duplicate(found, doc):
    """The test among found with doc's Test ID, or None."""
    return next((t for t in found if t.test_id == doc.test_id), None)


def is_identical(t, data):
    """Whether data is the file t was imported from, byte for byte."""
    return hashlib.sha256(data).hexdigest() == load(t.folder).sha256


def replace_test(t, data, doc=None, source="", now=None):
    """Put a changed version of the same test (the same Test ID) in place of t's, keeping
    its link, and its attempts, each tied to the version it was taken on: the old test.txt
    is kept in versions/ first. Raises InProgress while an attempt is in progress, and
    ValueError for another test. Returns the test as it is now."""
    doc = ct.parse(data) if doc is None else doc
    current = load(t.folder)
    if doc.kind != "test" or doc.test_id != current.test_id:
        raise ValueError(f"“{doc.title}” isn't another version of the test imported as “{current.title}”")
    if current.has_draft:
        raise InProgress(f"“{current.title}” has an attempt in progress: finish or discard it first")
    old = current.folder / TEST_TXT
    if old.is_file():
        kept = current.folder / VERSIONS / f"{hashlib.sha256(old.read_bytes()).hexdigest()}.txt"
        if not kept.exists():
            kept.parent.mkdir(exist_ok=True)
            with atomic_write(kept, binary=True) as f:
                f.write(old.read_bytes())
    with atomic_write(old, binary=True) as f:
        f.write(data)
    new = replace(current, facts=Facts.of(doc), sha256=hashlib.sha256(data).hexdigest(),
                  imported=assessments._now(now), source=source or current.source)
    _write_json(new.folder / TEST_JSON, new.to_json())
    return new


def set_link(t, link):
    """Link t to a book and chapters (a TestLink, or None for none); returns the test as it is now."""
    new = replace(load(t.folder), link=link)
    _write_json(new.folder / TEST_JSON, new.to_json())
    return new


# -- attempts ------------------------------------------------------------------------------

ATTEMPT_FORMAT = "notterizmus-test-attempt/1"
_ATTEMPT_FIELDS = ("format", "started", "finished", "scoring", "test_sha256", "answers", "times", "scores",
                   "choice_score", "lost")
_ANSWER_FIELDS = ("chosen", "text", "edited")


@dataclass
class TestAnswer:
    """The answer to one question in an attempt: the letters chosen (a choice question;
    None for an open one) or the text written."""
    chosen: tuple | None = None
    text: str = ""
    extra: dict = field(default_factory=dict)
    # when it last changed (write_draft sets it), to merge drafts by (R35e)
    edited: datetime | None = field(default=None, compare=False)

    def answered(self):
        return bool(self.chosen) or bool(self.text.strip())

    def is_blank(self):
        return not self.answered() and not self.extra and self.edited is None

    def same_as(self, other):
        def content(answer):
            return tuple(sorted(answer.chosen or ())), answer.text if answer.text.strip() else ""
        return content(self) == content(other)

    def copy(self):
        return TestAnswer(self.chosen, self.text, dict(self.extra), self.edited)

    def to_json(self):
        d = dict(self.extra)
        if self.chosen is not None:
            d["chosen"] = sorted(self.chosen)
        if self.text:
            d["text"] = self.text
        if self.edited is not None:
            d["edited"] = _iso(self.edited)
        return d

    @classmethod
    def from_json(cls, d):
        chosen = d.get("chosen")
        if chosen is not None and (not isinstance(chosen, list) or not all(isinstance(c, str) for c in chosen)):
            raise TypeError("an answer's letters aren't a list of letters")
        return cls(None if chosen is None else tuple(sorted(chosen)), _str(d.get("text")),
                   {k: v for k, v in d.items() if k not in _ANSWER_FIELDS}, _when(d.get("edited")))


@dataclass
class TestAttempt:
    """An attempt at a test: the one in progress (draft.json), or a finished one."""
    started: datetime
    scoring: str                  # the choice scoring rule it is scored by, as text (F7)
    test_sha256: str = ""         # of the test.txt it was taken on (versions/ keeps older ones)
    finished: datetime | None = None
    answers: dict = field(default_factory=dict)  # {question number: TestAnswer}
    times: dict = field(default_factory=dict)    # {question number: seconds on screen} (C6)
    scores: dict = field(default_factory=dict)   # {question number: its score, as text}: once finished
    choice_score: str | None = None              # "1.5 / 4": once finished
    lost: list = field(default_factory=list)     # answers that lost a merge (R35e), as stored
    format: str = ATTEMPT_FORMAT
    extra: dict = field(default_factory=dict)
    # Not stored: draft.json as last read or written, and its answers then (the merge's
    # base); the answers the last write took from another computer; a finished attempt's
    # file and its number among the attempts, in start order.
    disk: tuple | None = field(default=None, compare=False, repr=False)
    base: dict | None = field(default=None, compare=False, repr=False)
    merged_in: dict = field(default_factory=dict, compare=False, repr=False)
    path: Path | None = field(default=None, compare=False, repr=False)
    number: int | None = field(default=None, compare=False, repr=False)
    rated: object = field(default=None, compare=False, repr=False)  # its results' total (ct.Score), if imported

    @property
    def attempt_id(self):
        return ct.attempt_id(self.started)

    def answer(self, number):
        return self.answers.get(number) or TestAnswer()

    def answered(self):
        return {n for n, a in self.answers.items() if a.answered()}

    def rule(self):
        return ct.parse_choice_scoring(self.scoring)

    def time_spent(self):
        return None if self.finished is None else time_spent(self.started, self.finished)

    def time_on_questions(self):
        return sum(self.times.values())

    def snapshot(self):
        return {n: a.copy() for n, a in self.answers.items()}

    def to_json(self):
        d = {"format": self.format, "started": _iso(self.started), "finished": _iso(self.finished),
             "scoring": self.scoring, "test_sha256": self.test_sha256,
             "answers": {str(n): a.to_json() for n, a in sorted(self.answers.items()) if not a.is_blank()},
             "times": {str(n): s for n, s in sorted(self.times.items())}}
        if self.finished is not None:
            d["scores"] = {str(n): s for n, s in sorted(self.scores.items())}
            d["choice_score"] = self.choice_score
        if self.lost:
            d["lost"] = self.lost
        for k, v in self.extra.items():
            d.setdefault(k, v)
        return d

    @classmethod
    def from_json(cls, d):
        """Raises ValueError for data that isn't an attempt at a test."""
        try:
            started = _when(d["started"])
            if started is None:
                raise ValueError("no start")
            times = {int(n): s for n, s in (d.get("times") or {}).items()}
            if any(type(s) is not int or s < 0 for s in times.values()):
                raise TypeError("a question's time isn't whole seconds")
            lost = d.get("lost") or []
            if not isinstance(lost, list):
                raise TypeError("lost isn't a list")
            ct.parse_choice_scoring(_str(d["scoring"]))
            return cls(started=started, scoring=_str(d["scoring"]), test_sha256=_str(d.get("test_sha256")),
                       finished=_when(d.get("finished")),
                       answers={int(n): TestAnswer.from_json(a) for n, a in (d.get("answers") or {}).items()},
                       times=times, scores={int(n): _str(s) for n, s in (d.get("scores") or {}).items()},
                       choice_score=_opt(d.get("choice_score")), lost=lost, format=_str(d.get("format")) or ATTEMPT_FORMAT,
                       extra={k: v for k, v in d.items() if k not in _ATTEMPT_FIELDS})
        except (AttributeError, KeyError, TypeError, ValueError) as e:
            raise ValueError("this isn't an attempt at a test") from e


def start_attempt(t, default_scoring, now=None):
    """Start Attempt (A2): the draft, written with its start time and its scoring rule
    (the test's own, else default_scoring, the app's as it is now) before anything else.
    Raises InProgress if one is in progress already."""
    folder = Path(t.folder)
    if (folder / DRAFT).exists():
        raise InProgress(f"“{t.title}” has an attempt in progress already")
    raw = (folder / TEST_TXT).read_bytes()
    test = ct.parse(raw)
    rule = test.choice_scoring or default_scoring
    started = assessments._now(now).astimezone(timezone.utc).replace(microsecond=0)
    attempt = TestAttempt(started=started, scoring=str(rule), test_sha256=hashlib.sha256(raw).hexdigest())
    write_draft(t, attempt, now)
    return attempt


def read_draft(t):
    """The attempt in progress, or None. A draft marked finished was being finished when
    the app stopped: it goes into the attempts now. An unreadable one is kept under
    another name, so that nothing is written over it. Raises OSError."""
    path = Path(t.folder) / DRAFT
    disk = assessments._disk_state(path)
    if disk is None:
        return None
    try:
        attempt = TestAttempt.from_json(assessments._read_json(path))
    except ValueError:
        assessments._set_aside(path, None)
        return None
    if attempt.finished is not None:
        _archive(path, attempt)
        return None
    attempt.disk = disk
    attempt.base = attempt.snapshot()
    return attempt


def write_draft(t, attempt, now=None):
    """Save attempt as the draft in progress, its changed answers dated now. If draft.json
    changed since attempt was read or written (another computer, through a sync tool),
    the two are merged question by question as R35e merges an assessment's: a question
    only one side changed takes that side's answer, and one both changed the newer edit,
    the other kept in the draft's "lost". The earlier start wins, and each question keeps
    the longer time. The answers taken from the other draft are in attempt.merged_in."""
    now = assessments._now(now)
    path = Path(t.folder) / DRAFT
    base = attempt.base or {}
    for n, answer in attempt.answers.items():
        old = base.get(n, TestAnswer())
        answer.edited = old.edited if answer.same_as(old) else now
    attempt.merged_in = {}
    disk = assessments._disk_state(path)
    if disk is not None and disk != attempt.disk:
        _merge_theirs(path, attempt, base)
    _write_json(path, attempt.to_json())
    attempt.disk = assessments._disk_state(path)
    attempt.base = attempt.snapshot()


def _merge_theirs(path, attempt, base):
    try:
        theirs = TestAttempt.from_json(assessments._read_json(path))
    except ValueError:
        assessments._set_aside(path, None)
        return
    if theirs.started < attempt.started:
        attempt.started, attempt.scoring, attempt.test_sha256 = theirs.started, theirs.scoring, theirs.test_sha256
    for n, seconds in theirs.times.items():
        attempt.times[n] = max(seconds, attempt.times.get(n, 0))
    for n in sorted(set(attempt.answers) | set(theirs.answers)):
        mine, other, old = attempt.answer(n), theirs.answer(n), base.get(n, TestAnswer())
        if mine.same_as(other) or other.same_as(old):
            continue
        if not mine.same_as(old) and assessments._older(other, mine):
            loser = other
        else:
            loser = mine
            attempt.answers[n] = other.copy()
            attempt.merged_in[n] = other.copy()
        if loser.answered():
            attempt.lost.append({"question": n, **loser.to_json()})


def score_attempt(test, attempt):
    """({question number: score text}, the choice score text "1.5 / 4") of attempt's choice
    questions, by its own rule; a question left unanswered scores 0."""
    rule = attempt.rule()
    scores, got, out_of = {}, Decimal(0), Decimal(0)
    for q in test.questions:
        if not q.is_choice:
            continue
        chosen = attempt.answer(q.number).chosen or ()
        score = rule.score(q.points, q.correct, chosen) if chosen else Decimal(0)
        scores[q.number] = ct.format_number(score)
        got += score
        out_of += q.points
    return scores, (str(ct.Score(got, out_of)) if out_of else None)


def finish(t, attempt, test, now=None):
    """Finish Attempt (A6): score its choice questions, and keep it among the attempts,
    named by its Attempt ID. draft.json is marked finished first, then moved: read_draft()
    completes a finish that stopped in between. Returns the attempt as kept."""
    attempt.finished = assessments._now(now).astimezone(timezone.utc).replace(microsecond=0)
    attempt.scores, attempt.choice_score = score_attempt(test, attempt)
    try:
        write_draft(t, attempt, now)
    except BaseException:
        attempt.finished = None
        raise
    attempt.path = _archive(Path(t.folder) / DRAFT, attempt)
    attempt.disk = attempt.base = None
    return attempt


def _archive(draft, attempt):
    target = assessments._attempt_path(draft.parent, attempt.started)
    draft.rename(target)
    sync_folder(target.parent)
    sync_folder(draft.parent)
    return target


def list_attempts(t):
    """The finished attempts, newest first, each with its path and its number (in start
    order). Those that can't be read are left out."""
    out = []
    for name in assessments._attempt_names(t.folder):
        path = Path(t.folder) / ATTEMPTS / name
        try:
            attempt = TestAttempt.from_json(assessments._read_json(path))
        except (OSError, ValueError) as e:
            log.warning("can't read %s: %s", path, e)
            continue
        attempt.path = path
        attempt.rated = _results_total(t.folder, path.stem)
        out.append(attempt)
    out.sort(key=lambda a: a.started)
    for i, attempt in enumerate(out, 1):
        attempt.number = i
    return out[::-1]


def answers_doc(test, attempt, exported, app, tz=None):
    """A finished attempt as an answers file (custom_test_txt.Answers, E1), for the test it
    was taken on; its dates in tz (None: this computer's time zone)."""
    def stamp(when):
        return ct.Stamp(when.astimezone(tz).replace(microsecond=0))

    spent = attempt.time_spent()
    questions = []
    for q in test.questions:
        answer = attempt.answer(q.number)
        score = attempt.scores.get(q.number)
        questions.append(replace(
            q, time_on_question=attempt.times.get(q.number),
            chosen=tuple(answer.chosen or ()) if q.is_choice else None,
            answer=None if q.is_choice or not answer.text.strip() else answer.text,
            score=ct.Score(ct.parse_number(score), q.points) if q.is_choice and score is not None else None))
    return ct.Answers(
        title=test.title, test_id=test.test_id, attempt_id=attempt.attempt_id, started=stamp(attempt.started),
        finished=stamp(attempt.finished), time_spent=spent,
        time_bracket=ct.bracket(spent, test.target_time, test.yellow_from), questions=questions,
        attempt_number=attempt.number, language=test.language, book=test.book, chapters=list(test.chapters),
        target_time=test.target_time, yellow_from=test.yellow_from, choice_scoring=attempt.rule(),
        time_on_questions=attempt.time_on_questions() if attempt.times else None,
        choice_score=ct.parse_score(attempt.choice_score, name="Choice score") if attempt.choice_score else None,
        exported=stamp(exported), app=app, instructions=test.instructions)


def answers_name(title, attempt, tz=None):
    """'<Title> - answers <YYYY-MM-DD HHMM>.txt' (E1), by the attempt's start; only "/" is
    replaced, as file names can't have it."""
    return f"{title.replace('/', '-')} - answers {attempt.started.astimezone(tz):%Y-%m-%d %H%M}.txt"


# -- results (G) ---------------------------------------------------------------------------

RESULTS_FORMAT = "notterizmus-test-results/1"  # results/<attempt>.json
EARLIER = "earlier"
_RESULTS_FIELDS = ("format", "attempt_id", "imported", "source", "sha256", "total", "scores", "rated", "rater")


@dataclass
class ResultsFound:
    """A results file's test and attempt (G1), checked against it (G2): earlier is the
    total of the results the attempt has already, which Replace puts aside."""
    test: CustomTest
    attempt: TestAttempt
    earlier: object = None  # ct.Score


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


def find_results_attempt(root, doc):
    """The test and attempt the results doc is for (G1), after checking it against the
    attempt as the rater's check --against does (G2, D11). Raises Gone, or
    custom_test_txt.TestFileError naming the line and question that don't fit."""
    tests, _broken = list_all(root)
    t = next((t for t in tests if t.test_id == doc.test_id), None)
    if t is None:
        raise Gone(f"these results are for the test “{doc.title}” ({doc.test_id}), which isn't imported")
    attempt = next((a for a in list_attempts(t) if a.attempt_id == doc.attempt_id), None)
    if attempt is None:
        try:
            started = datetime.strptime(doc.attempt_id, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
            when = f" started {day_and_time(started.astimezone())}"
        except ValueError:
            when = f" {doc.attempt_id}"
        raise Gone(f"these results are for an attempt at “{t.title}”{when}, which isn't there: it was moved to the "
                   "Trash, or taken on another computer")
    test = test_version(t, attempt.test_sha256)
    ct.check_against(doc, answers_doc(test, attempt, exported=attempt.finished or attempt.started, app=""))
    return ResultsFound(t, attempt, attempt.rated)


def results_file(t, attempt):
    """results/<attempt>.txt: where an attempt's results are kept (G4)."""
    return Path(t.folder) / RESULTS / f"{attempt.path.stem}.txt"


def store_results(t, attempt, data, doc, source="", now=None):
    """Keep data, results checked by find_results_attempt(), as the attempt's: byte for
    byte as results/<attempt>.txt, then what was read as its .json (G4). Results the
    attempt had already go to results/earlier/ first (Replace). Returns StoredResults."""
    path = results_file(t, attempt)
    path.parent.mkdir(exist_ok=True)
    now = assessments._now(now)
    if path.exists():
        earlier = path.parent / EARLIER
        earlier.mkdir(exist_ok=True)
        aside = f"{path.stem} replaced {now.astimezone(timezone.utc):{assessments._STAMP}}Z"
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
        d = assessments._read_json(path.with_suffix(".json"))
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
        d = assessments._read_json(path.with_suffix(".json"))
        return ct.parse_score(d["total"], total=True, name="Total score")
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        pass
    try:
        data = path.read_bytes()
        stored = StoredResults(ct.parse(data), path, assessments._modified(path), "", hashlib.sha256(data).hexdigest())
    except (OSError, ValueError) as e:
        log.warning("can't read %s: %s", path, e)
        return None
    try:
        _write_json(path.with_suffix(".json"), _results_json(stored, stored.doc.attempt_id))
    except OSError as e:
        log.warning("can't write %s: %s", path.with_suffix(".json"), e)
    return stored.total


_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def day_and_time(when, time=True, comma=False):
    """'8 Dec 15:02' (or '8 Dec', or '8 Dec, 15:02'), in English as the app's words are,
    whatever the locale's month names: strftime's %b follows LC_TIME, which GTK sets."""
    day = f"{when.day} {_MONTHS[when.month - 1]}"
    return day if not time else f"{day}{',' if comma else ''} {when:%H:%M}"


def score_category(score):
    """GOOD, PARTIAL or POOR for a question's score (ct.Score), in TopCoding's colors
    (assessments.result_category's thresholds)."""
    share = Fraction(score.got) / Fraction(score.max)
    return (assessments.GOOD if share >= assessments.GOOD_FROM else
            assessments.PARTIAL if share >= assessments.PARTIAL_FROM else assessments.POOR)


def total_category(score):
    """GOOD, PARTIAL or POOR for a total (ct.Score), by its percentage to one decimal, as
    assessments.final_category colors a report's."""
    percent = (Fraction(score.percent) if score.percent is not None
               else Fraction(int(Fraction(score.got) / Fraction(score.max) * 1000 + Fraction(1, 2)), 10))
    return (assessments.GOOD if percent >= assessments.FINAL_GOOD_FROM else
            assessments.PARTIAL if percent >= assessments.FINAL_PARTIAL_FROM else assessments.POOR)


def test_version(t, sha256):
    """The test as it was when an attempt was taken: test.txt, or the version kept in
    versions/ by a Replace. Raises OSError or ValueError."""
    folder = Path(t.folder)
    for path in (folder / TEST_TXT, folder / VERSIONS / f"{sha256}.txt"):
        try:
            raw = path.read_bytes()
        except FileNotFoundError:
            continue
        if path.name == TEST_TXT and hashlib.sha256(raw).hexdigest() != sha256:
            continue
        return ct.parse(raw)
    return read_test(t)  # (an attempt from before its version was kept: the test as it is)


# -- links ---------------------------------------------------------------------------------

def link_for(book_dir, chapter_paths, notes_root):
    """A TestLink to the book in book_dir and the chapters at chapter_paths."""
    return TestLink(Path(book_dir).name, [assessments.link_for(p, notes_root) for p in chapter_paths])


def suggest_book(name, books):
    """The book among books (library.scan()'s) whose name is most like name (a test's Book
    field), allowing for case, punctuation and typos; None if none is alike enough."""
    want = assessments._normal(name or "")
    if not want:
        return None
    best, best_ratio = None, 0.0
    for book in books:
        for have in {assessments._normal(book.name), assessments._normal(book.path.name)}:
            ratio = 1.0 if have == want else assessments._ratio(want, have)
            if ratio > best_ratio:
                best, best_ratio = book, ratio
    return best if best_ratio >= MATCH else None


def suggest_chapters(wanted, book):
    """The chapters of book (a library.Book) that wanted (custom_test_txt.Chapter, as a
    test's Chapters field gives them) name: by number, else by a title alike enough."""
    if book is None:
        return []
    out = []
    for want in wanted:
        number = _whole(want.number)
        title = assessments._normal(want.title or "")
        match = [ch for ch in book.chapters if number is not None and ch.number == number] or \
                [ch for ch in book.chapters if title and assessments._normal(ch.title) == title]
        if not match and title:
            ratio, best = max(((assessments._ratio(title, assessments._normal(ch.title)), ch) for ch in book.chapters),
                              default=(0.0, None), key=lambda pair: pair[0])
            match = [best] if ratio >= MATCH else []
        for ch in match[:1]:
            if ch not in out:
                out.append(ch)
    return sorted(out, key=lambda ch: (ch.number is None, ch.number or 0, ch.title.casefold()))


def resolve(link, books, notes_root):
    """(the book, [its chapters]) that link points to: (None, []) when it has no book, or
    its book is gone. The chapters are found as assessments.resolve() finds one, and those
    no longer found are left out. The book is found by its folder's name, else by the
    chapters found (another program renamed it)."""
    if link is None:
        return None, []
    chapters = [ch for ch in (assessments.resolve(c, books, notes_root) for c in link.chapters) if ch is not None]
    by_name = next((b for b in books if b.path.name == link.book), None) if link.book else None
    by_chapter = next((b for b in books for ch in chapters if any(library.same_file(ch.path, c.path)
                                                                      for c in b.chapters)), None)
    book = by_name or by_chapter
    if book is None:
        return None, []
    return book, [ch for ch in chapters if any(library.same_file(ch.path, c.path) for c in book.chapters)]


def resolve_links(found, books, notes_root):
    """[(test, its book or None, [its chapters])] for the tests found. A link found other
    than by its files (another program renamed or moved them) is brought up to date."""
    out = []
    for t in found:
        book, chapters = resolve(t.link, books, notes_root)
        if book is not None:
            fresh = replace(link_for(book.path, [ch.path for ch in chapters], notes_root),
                            extra=t.link.extra)
            if fresh.book != t.link.book or [c.file for c in fresh.chapters] != [c.file for c in t.link.chapters]:
                try:
                    t = set_link(t, fresh)
                except (OSError, ValueError) as e:  # it is found again next time
                    log.warning("can't update the link of %s: %s", t.folder, e)
        out.append((t, book, chapters))
    return out


def follow_moves(root, moved, notes_root):
    """After chapters were renamed or moved, or their book renamed ({old path: new path},
    as library's changes return), link the tests to the new paths. A book is followed
    when its folder is gone and its chapters moved to another. Returns the tests changed;
    the first error is raised after the others were changed."""
    if not moved:
        return []
    notes_root = Path(notes_root)
    where = {assessments._relative(old, notes_root): Path(new) for old, new in moved.items()}
    renamed_books = {Path(old).parent.name: Path(new).parent.name for old, new in moved.items()
                     if Path(old).parent.name != Path(new).parent.name and not Path(old).parent.exists()}
    found, _broken = list_all(root)
    changed, failed = [], None
    for t in found:
        if t.link is None:
            continue
        chapters = [replace(assessments.link_for(where[c.file], notes_root), extra=c.extra) if c.file in where else c
                    for c in t.link.chapters]
        book = renamed_books.get(t.link.book, t.link.book)
        if book != t.link.book or chapters != t.link.chapters:
            try:
                changed.append(set_link(t, replace(t.link, book=book, chapters=chapters)))
            except (OSError, ValueError) as e:
                failed = failed or e
    if failed:
        raise failed
    return changed


# -- words ---------------------------------------------------------------------------------

def describe_questions(facts):
    """'4 questions: 2 a/b/c/d, 1 multiple choice, 1 open · 12 points'."""
    kinds = [f"{n} {name}" for n, name in ((facts.single, "a/b/c/d"), (facts.multiple, "multiple choice"),
                                          (facts.open, "open")) if n]
    head = f"{facts.questions} question{'' if facts.questions == 1 else 's'}"
    points = f"{facts.points} point{'' if facts.points == '1' else 's'}"
    return f"{head}: {', '.join(kinds)} · {points}" if kinds else f"{head} · {points}"


def describe_time(facts):
    """'15 min, yellow from 12': the target and when the clock turns yellow, the minutes
    left out of the second when both are whole minutes."""
    if facts.target is None:
        return "no target time"
    yellow = ct.default_yellow(facts.target) if facts.yellow is None else facts.yellow
    if facts.target % 60 == 0 and yellow % 60 == 0:
        return f"{ct.format_duration(facts.target)}, yellow from {yellow // 60}"
    return f"{ct.format_duration(facts.target)}, yellow from {ct.format_duration(yellow)}"


_PARTS = {Fraction(1): "as much as", Fraction(1, 2): "half what", Fraction(1, 3): "a third of what",
          Fraction(1, 4): "a quarter of what", Fraction(2): "twice what"}


def describe_scoring(rule):
    """A ChoiceScoring in words, as the test page says it (R37, A1): "Wrong picks cost half
    what right ones earn, down to minus a question's points."."""
    if rule.wrong == 0:
        return "Wrong picks cost nothing."
    part = Fraction(-rule.wrong) / Fraction(rule.right)
    cost = _PARTS.get(part) or f"{ct.format_number(Decimal(part.numerator) / Decimal(part.denominator))} times what"
    words = f"Wrong picks cost {cost} right ones earn"
    if rule.floor is None:
        return words + ", with no lower limit."
    if rule.floor == 0:
        return words + ", but no question scores below 0."
    low = {Fraction(1): "a", Fraction(1, 2): "half a"}.get(Fraction(-rule.floor),
                                                         f"{ct.format_number(-rule.floor)} times a")
    return words + f", down to minus {low} question's points."


def describe_wrong(rule, kind):
    """The line under a choice question when wrong choices cost points (A3), or None. An
    a/b/c/d question has one right option, so a wrong pick costs a share of its points."""
    if rule.wrong == 0:
        return None
    part = Fraction(-rule.wrong) / Fraction(rule.right)
    if kind == "single":
        share = {Fraction(1): "all", Fraction(1, 2): "half", Fraction(1, 3): "a third of",
                 Fraction(1, 4): "a quarter of", Fraction(2): "twice"}.get(part)
        if share is None:
            share = f"{ct.format_number(Decimal(part.numerator) / Decimal(part.denominator))} times"
        return f"A wrong pick costs {share} the question's points."
    cost = _PARTS.get(part) or f"{ct.format_number(Decimal(part.numerator) / Decimal(part.denominator))} times what"
    return f"A wrong tick costs {cost} a right one earns."


def describe_chapters(chapters):
    """'chapters 5, 6' for library chapters; '' for none."""
    if not chapters:
        return ""
    names = [str(ch.number) if ch.number is not None else ch.title for ch in chapters]
    return f"chapter{'s' if len(names) > 1 else ''} {', '.join(names)}"


def _whole(number):
    """A chapter number as written ("5", "5.1") as library numbers chapters: whole, or None."""
    try:
        return int(number) if number is not None else None
    except ValueError:
        return None


# -- files ---------------------------------------------------------------------------------

def _write_json(path, data):
    assessments._write_json(path, data)


def _iso(when):
    return assessments._iso(when)


def _when(value):
    return assessments._when(value)


def _str(value):
    return assessments._str(value)


def _opt(value):
    """Text, or None where there is none."""
    return None if value is None else _str(value)
