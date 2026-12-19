"""Custom tests as text files (no GTK): a test, an attempt's answers, and their results (R37).

The three formats are specified in docs/formats/custom-tests.md, version 1 of each. They
share one skeleton, the shape of TopCoding's assessment report:

    Replication and Partitioning
    ============================================================
    Format: notterizmus-test/1
    Test ID: replication-and-partitioning-7f3c9a2e
    Target time: 15 min

    Question 1
    ------------------------------------------------------------
    Type: single
    Prompt:
    Which guarantee was missing?
    Options:
    a) Monotonic reads
    b) Read-after-write consistency
    Correct: b

parse() reads any of the three, whole or nothing: anything wrong raises TestFileError,
naming the line and the question in the words tests/fixtures/custom_tests/invalid/
expected.json gives. write() writes them canonically (the parts in the documented order,
rules of 60 characters, escaping), so that what it writes reads back the same, and a file
it wrote is written again byte for byte. Fields it doesn't know are kept and written back.

The scoring rule of choice questions (ChoiceScoring) lives here too, so that the app, this
checker and the rater skill score alike.

This module is copied into the two Claude skills as scripts/ntest.py, their checker. So it
uses the standard library only and imports nothing from the package. It runs as a command,
python3 -m notterizmus.custom_test_txt check FILE (see main()).
"""
from __future__ import annotations

import argparse
import math
import re
import secrets
import sys
import unicodedata
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

VERSION = 1  # of each of the three formats
KINDS = ("test", "answers", "results")
TYPES = ("single", "multiple", "open")
BRACKETS = ("green", "yellow", "red", "none")
MAX_BYTES = 5 * 1024 * 1024
MAX_QUESTIONS = 200
MAX_TITLE = 200
MAX_OPTIONS = 10
MAX_POINTS = Decimal(100)
RULE = 60  # the "=" and "-" rules writers write


class TestFileError(ValueError):
    """Why a file can't be read, and where: line (from 1) and question (its number), each
    None where it doesn't apply. str() is the message as shown: "Line 12, question 1: …"."""

    def __init__(self, reason, line=None, question=None):
        self.reason, self.line, self.question = reason, line, question
        where = ", ".join(p for p in (f"line {line}" if line else "", f"question {question}" if question else "") if p)
        text = f"{where}: {reason}" if where else reason
        super().__init__(text[:1].upper() + text[1:])


class _Bad(ValueError):
    """A value that isn't right: the reason, to which the reader adds where it is."""


# -- values -----------------------------------------------------------------------------------

_NUMBER = r"[-−]?\d+(?:[.,]\d+)?"
_NUMBER_RE = re.compile(rf"^{_NUMBER}$")
_DURATION = re.compile(
    r"^(?:(\d+)\s*(?:hours|hour|hrs|hr|h)(?![a-z]))?\s*"
    r"(?:(\d+)\s*(?:minutes|minute|mins|min|m)(?![a-z]))?\s*"
    r"(?:(\d+)\s*(?:seconds|second|secs|sec|s)(?![a-z]))?$", re.IGNORECASE)
_STAMP = re.compile(r"^(\d{4})-(\d{2})-(\d{2})(?:[Tt]|\s+)(\d{1,2}):(\d{2})(?::(\d{2}))?\s*"
                    r"(?:([Zz])|([+\-−])(\d{2}):?(\d{2}))?$")
_TEST_ID = re.compile(r"^[a-z0-9][a-z0-9-]{2,79}$")
_ATTEMPT_ID = re.compile(r"^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})Z$")
_LANGUAGE = re.compile(r"^[A-Za-z]{2,3}(?:[-_][A-Za-z0-9]{1,8})*$")
_CHAPTER = re.compile(r"^(\d+(?:\.\d+)*)(?:\s+(.*))?$")
_SCORE = re.compile(rf"^(\?|{_NUMBER})\s*/\s*({_NUMBER})(?:\s*\(\s*({_NUMBER})\s*%\s*\))?$")
_CYRILLIC = dict(zip("абвгдежзийклмнопрстуфхцчшщъьюяёыэ", (
    "a b v g d e zh z i y k l m n o p r s t u f h ts ch sh sht a y yu ya yo y e").split()))


def parse_number(text):
    """A number as the files write it, "2", "1.5" or "-0.5", with at most two decimals;
    also "1,5" and "−0.5". Raises ValueError."""
    t = text.strip()
    if not _NUMBER_RE.match(t):
        raise _Bad(f"“{_short(t)}” isn't a number such as “2” or “1.5”")
    t = t.replace("−", "-").replace(",", ".")
    if "." in t and len(t.split(".")[1]) > 2:
        raise _Bad(f"“{text.strip()}” has more than two decimals")
    return Decimal(t)


def format_number(value):
    value = Decimal(value)
    return "0" if value == 0 else format(value.normalize(), "f")


def round_half_away(value, places=2):
    """value rounded to places decimals, halves away from zero, exactly: 0.125 is 0.13."""
    value = Fraction(value)
    whole = math.floor(abs(value) * 10 ** places + Fraction(1, 2))
    return Decimal(-whole if value < 0 else whole).scaleb(-places)


def percent(got, out_of):
    """got as a percentage of out_of, to one decimal."""
    return round_half_away(Fraction(got) * 100 / Fraction(out_of), 1)


def parse_duration(text):
    """Seconds, from "30 min", "1 h 15 min", "21 min 40 s", "45 s" or "1h15min". Raises ValueError."""
    m = _DURATION.match(text.strip())
    if not m or not any(m.groups()):
        raise _Bad(f"“{_short(text.strip())}” isn't a duration such as “30 min” or “1 h 15 min”")
    hours, minutes, seconds = (int(g or 0) for g in m.groups())
    return hours * 3600 + minutes * 60 + seconds


def format_duration(seconds):
    hours, rest = divmod(int(seconds), 3600)
    minutes, seconds = divmod(rest, 60)
    parts = [f"{n} {unit}" for n, unit in ((hours, "h"), (minutes, "min"), (seconds, "s")) if n]
    return " ".join(parts) or "0 s"


@dataclass(frozen=True)
class Stamp:
    """A date and time as the files write it: "2026-12-08 15:02:11 +02:00". at is aware
    when the file gives an offset from UTC, and seconds says whether it gives seconds."""
    at: datetime
    seconds: bool = True

    def __str__(self):
        text = self.at.strftime("%Y-%m-%d %H:%M") + (self.at.strftime(":%S") if self.seconds else "")
        offset = self.at.utcoffset()
        if offset is not None:
            minutes = int(offset.total_seconds()) // 60
            text += f" {'-' if minutes < 0 else '+'}{abs(minutes) // 60:02d}:{abs(minutes) % 60:02d}"
        return text


def parse_stamp(text):
    """A Stamp from "2026-12-08 15:02:11 +02:00", or the same with "T", "Z" or "+0200";
    seconds and offset may be left out. Raises ValueError."""
    m = _STAMP.match(text.strip())
    bad = _Bad(f"“{_short(text.strip())}” isn't a date and time such as “2026-12-08 15:02 +02:00”")
    if not m:
        raise bad
    year, month, day, hour, minute, second, utc, sign, off_h, off_m = m.groups()
    try:
        zone = None
        if utc:
            zone = timezone.utc
        elif sign:
            offset = timedelta(hours=int(off_h), minutes=int(off_m))
            zone = timezone(offset if sign == "+" else -offset)
        at = datetime(int(year), int(month), int(day), int(hour), int(minute), int(second or 0), tzinfo=zone)
    except ValueError:
        raise bad from None
    return Stamp(at, seconds=second is not None)


def slug(text):
    """text in lower-case Latin letters, digits and "-": Cyrillic is transliterated (as in
    Bulgarian) and accents dropped."""
    text = "".join(_CYRILLIC.get(c, c) for c in text.lower())
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-")


def new_id(title):
    """A new Test ID: the title's slug and 8 hex digits, "replication-and-partitioning-7f3c9a2e"."""
    base = slug(title)[:71].strip("-") or "test"
    return f"{base}-{secrets.token_hex(4)}"


def parse_test_id(text):
    t = text.strip().lower()
    if not _TEST_ID.match(t):
        example = next((s for s in (slug(text)[:80].strip("-"),) if len(s) >= 3), "my-test")
        raise _Bad(f"“{_short(text.strip())}” isn't a test ID: use 3 to 80 lower-case letters, digits and “-”, "
                   f"such as “{example}”")
    return t


def attempt_id(started):
    """The Attempt ID of an attempt started at started, an aware datetime."""
    return started.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_attempt_id(text):
    t = text.strip()
    m = _ATTEMPT_ID.match(t)
    try:
        if m:
            datetime(*(int(g) for g in m.groups()))
            return t
    except ValueError:
        pass
    raise _Bad(f"“{_short(t)}” isn't an attempt ID such as “2026-12-08T13:02:11Z”")


def parse_language(text):
    """A language tag, "en", "bg" or "en-GB"; also "bg_BG". Raises ValueError."""
    t = text.strip()
    if not _LANGUAGE.match(t):
        raise _Bad(f"“{_short(t)}” isn't a language tag such as “en” or “bg”")
    first, *rest = re.split("[-_]", t)
    return "-".join([first.lower()] + [p.upper() if len(p) == 2 else p.title() if len(p) == 4 else p.lower()
                                       for p in rest])


def parse_letters(text):
    """Option letters: "b", "a, c" (also "A,C"), or none (an empty tuple). Raises ValueError."""
    t = text.strip()
    if t.casefold() == "none":
        return ()
    letters = tuple(item.strip().lower() for item in t.split(","))
    if not all(re.fullmatch(r"[a-z]", letter) for letter in letters):
        raise _Bad(f"“{_short(t)}” isn't a list of letters such as “a, c”")
    for n, letter in enumerate(letters):
        if letter in letters[:n]:
            raise _Bad(f"“{t}” names {letter} twice")
    return letters


def format_letters(letters):
    return ", ".join(letters) or "none"


@dataclass(frozen=True)
class Chapter:
    """One of a test's chapters: its number, its title, or both."""
    number: str | None
    title: str | None

    def __str__(self):
        return " ".join(p for p in (self.number, self.title) if p)

    def matches(self, other):
        """Whether two references name the same chapter, by number or by title."""
        if self.number and other.number and _chapter_number(self.number) == _chapter_number(other.number):
            return True
        return bool(self.title and other.title and self.title.casefold() == other.title.casefold())


def _chapter_number(number):
    return tuple(int(n) for n in number.split("."))


def parse_chapter(text):
    t = " ".join(text.split())
    m = _CHAPTER.match(t)
    return Chapter(m.group(1), m.group(2) or None) if m else Chapter(None, t)


def parse_chapters(text):
    """Chapters separated by “;”: "5 Replication; 6 Partitioning". Raises ValueError."""
    items = text.split(";")
    for n, item in enumerate(items):
        if not item.strip():
            where = ("before the first “;”" if n == 0 else "after the last “;”" if n == len(items) - 1
                     else "between two “;”")
            raise _Bad(f"“Chapters:” has an empty item {where}")
    return [parse_chapter(item) for item in items]


@dataclass(frozen=True)
class Score:
    """A score as the files write it, "1.5 / 2", or a total with its percentage, "7.1 / 12
    (59.2%)". got is None in a results template ("? / 2") until the question is scored."""
    got: Decimal | None
    max: Decimal
    percent: Decimal | None = None

    def __str__(self):
        got = "?" if self.got is None else format_number(self.got)
        text = f"{got} / {format_number(self.max)}"
        return text if self.percent is None else f"{text} ({self.percent:.1f}%)"


def parse_score(text, *, unscored=False, total=False, name="Score"):
    """A Score. unscored allows the template's "?", total a percentage. Raises ValueError."""
    t = text.strip()
    m = _SCORE.match(t)
    if not m or (m.group(1) == "?" and not unscored):
        raise _Bad(f"“{_short(t)}” isn't a score such as “1.5 / 2”")
    if m.group(3) is not None and not total:
        if name == "Score":
            raise _Bad(f"“{t}” isn't a question's score: only the total has a percentage")
        raise _Bad(f"“{name}: {t}” can't have a percentage: only the total has one")
    return Score(None if m.group(1) == "?" else parse_number(m.group(1)), parse_number(m.group(2)),
                 None if m.group(3) is None else parse_number(m.group(3)))


# -- the scoring rule -------------------------------------------------------------------------

@dataclass(frozen=True)
class ChoiceScoring:
    """How choice questions are scored: what each right option chosen counts (above 0),
    what each wrong one counts (0 or below), and the lowest share of its points a question
    can score (0 or below, or None for no limit). An option left alone counts nothing."""
    right: Decimal = Decimal(2)
    wrong: Decimal = Decimal(-1)
    floor: Decimal | None = Decimal(-1)

    def __str__(self):
        floor = "none" if self.floor is None else format_number(self.floor)
        return f"right {format_number(self.right)}, wrong {format_number(self.wrong)}, floor {floor}"

    def score(self, points, correct, chosen):
        """A choice question's score: its points times the share its chosen options count,
        out of what all its right options would count, raised to the floor; rounded to two
        decimals, halves away from zero."""
        correct, chosen = set(correct), set(chosen)
        if not correct:
            raise ValueError("a choice question has at least one right option")
        counted = len(chosen & correct) * Fraction(self.right) + len(chosen - correct) * Fraction(self.wrong)
        share = counted / (len(correct) * Fraction(self.right))
        if self.floor is not None:
            share = max(share, Fraction(self.floor))
        return round_half_away(Fraction(points) * share)


DEFAULT_SCORING = ChoiceScoring()


def parse_choice_scoring(text):
    """A ChoiceScoring from "right 2, wrong -1, floor -1", its settings in any order. Raises ValueError."""
    shown = f"Choice scoring: {text.strip()}"
    settings = {}
    for item in re.split(r",\s*(?=[^\d\s])", text.strip()):  # not at a decimal comma: "right 1,5"
        m = re.fullmatch(r"(right|wrong|floor)\s+(\S+)", item.strip(), re.IGNORECASE)
        if not m:
            raise _Bad(f"“{_short(shown)}” isn't a scoring rule such as “right 2, wrong -1, floor -1”")
        name = m.group(1).lower()
        if name in settings:
            raise _Bad(f"“{shown}” gives “{name}” twice")
        settings[name] = m.group(2)
    if len(settings) < 3:
        raise _Bad(f"“{shown}” needs all three settings, such as “right 2, wrong -1, floor -1”")
    right, wrong = parse_number(settings["right"]), parse_number(settings["wrong"])
    floor = None if settings["floor"].casefold() == "none" else parse_number(settings["floor"])
    if right <= 0:
        raise _Bad(f"“{shown}”, but a right option must count more than 0, such as “right 2”")
    if wrong > 0:
        raise _Bad(f"“{shown}”, but a wrong option must count 0 or less, such as “wrong -1”")
    if floor is not None and floor > 0:
        raise _Bad(f"“{shown}”, but the floor must be 0 or less, or none, such as “floor -1”")
    return ChoiceScoring(right, wrong, floor)


def default_yellow(target):
    """When the clock turns yellow when the test doesn't say: at 80% of the target, to the second."""
    return (target * 4 + 2) // 5


def bracket(elapsed, target, yellow=None):
    """The clock's bracket after elapsed seconds: green before yellow, yellow until the
    target, red after it; none without a target."""
    if target is None:
        return "none"
    if elapsed < (default_yellow(target) if yellow is None else yellow):
        return "green"
    return "yellow" if elapsed <= target else "red"


# -- the three kinds of file ------------------------------------------------------------------

@dataclass
class Option:
    letter: str
    text: str


@dataclass
class Question:
    """A question of a test, or of an answers file, which adds the attempt's answer, how
    long the question was on screen and the app's score."""
    number: int
    type: str  # "single", "multiple" or "open"
    prompt: str
    points: Decimal = Decimal(1)
    suggested_time: int | None = None  # seconds
    topic: str | None = None
    chapter: str | None = None  # as written; one of the header's chapters
    extra: dict = field(default_factory=dict)  # fields this version doesn't know, as written
    options: list = field(default_factory=list)  # Option, from a
    correct: tuple = ()  # the right letters
    explanation: str | None = None
    sample_answer: str | None = None
    key_points: list = field(default_factory=list)  # each without its "- "
    # answers files
    time_on_question: int | None = None  # seconds
    chosen: tuple | None = None  # Your choice or Your choices: letters, () for none
    answer: str | None = None  # Your answer; None when it was left blank
    score: Score | None = None  # the app's, for a choice question
    revealed: bool = False  # practice of an assessment: the answer was changed after its Reveal (R38)
    lines: dict = field(default_factory=dict, repr=False, compare=False)  # part -> its line, when read

    @property
    def is_choice(self):
        return self.type != "open"


@dataclass
class Test:
    title: str
    test_id: str
    questions: list = field(default_factory=list)
    language: str | None = None
    book: str | None = None
    chapters: list = field(default_factory=list)  # Chapter
    target_time: int | None = None  # seconds
    yellow_from: int | None = None  # seconds; None: 80% of the target
    choice_scoring: ChoiceScoring | None = None  # None: the app's default
    created: Stamp | None = None
    generator: str | None = None
    sources: str | None = None
    instructions: str | None = None
    extra: dict = field(default_factory=dict)  # header fields this version doesn't know
    lines: dict = field(default_factory=dict, repr=False, compare=False)
    kind = "test"


@dataclass
class Answers:
    """One finished attempt at a test, as Export Answers writes it."""
    title: str  # the test's, without " (answers)"
    test_id: str
    attempt_id: str
    started: Stamp
    finished: Stamp
    time_spent: int  # seconds
    time_bracket: str
    questions: list = field(default_factory=list)
    attempt_number: int | None = None
    assessment: str | None = None  # practice of a TopCoding assessment: its title and when it was completed (R38)
    language: str | None = None
    book: str | None = None
    chapters: list = field(default_factory=list)
    target_time: int | None = None
    yellow_from: int | None = None
    choice_scoring: ChoiceScoring | None = None  # the rule the scores came from
    time_on_questions: int | None = None
    choice_score: Score | None = None
    exported: Stamp | None = None
    app: str | None = None
    instructions: str | None = None
    extra: dict = field(default_factory=dict)
    lines: dict = field(default_factory=dict, repr=False, compare=False)
    kind = "answers"


@dataclass
class ResultQuestion:
    number: int
    score: Score
    feedback: str | None = None
    extra: dict = field(default_factory=dict)
    lines: dict = field(default_factory=dict, repr=False, compare=False)


@dataclass
class Results:
    """The rater's results for one attempt."""
    title: str  # the test's, without " (results)"
    test_id: str
    attempt_id: str
    total_score: Score
    questions: list = field(default_factory=list)
    rated: Stamp | None = None
    rater: str | None = None
    summary: str | None = None
    extra: dict = field(default_factory=dict)
    lines: dict = field(default_factory=dict, repr=False, compare=False)
    kind = "results"


# -- names, labels and parts ------------------------------------------------------------------

_NAMES = {n.casefold(): n for n in (
    "Format", "Test ID", "Attempt ID", "Attempt number", "Language", "Book", "Chapters", "Target time",
    "Yellow from", "Choice scoring", "Created", "Generator", "Sources", "Started", "Finished", "Time spent",
    "Time bracket", "Time on questions", "Choice score", "Exported", "App", "Total score", "Rated", "Rater",
    "Instructions", "Summary", "Type", "Points", "Suggested time", "Time on question", "Topic", "Chapter",
    "Prompt", "Options", "Correct", "Explanation", "Sample answer", "Key points", "Your choice",
    "Your choices", "Your answer", "Score", "Feedback", "Assessment", "Revealed")}

_HEADER = {
    "test": ("test id", "language", "book", "chapters", "target time", "yellow from", "choice scoring", "created",
             "generator", "sources"),
    "answers": ("test id", "attempt id", "attempt number", "assessment", "language", "book", "chapters",
                "target time", "yellow from", "choice scoring", "started", "finished", "time spent", "time bracket",
                "time on questions", "choice score", "exported", "app"),
    "results": ("test id", "attempt id", "total score", "rated", "rater"),
}
_HEADER_REQUIRED = {
    "test": ("test id",),
    "answers": ("test id", "attempt id", "started", "finished", "time spent", "time bracket"),
    "results": ("test id", "attempt id", "total score"),
}
_PREAMBLE = {"test": "instructions", "answers": "instructions", "results": "summary"}
_A_FILE = {"test": "a test file", "answers": "an answers file", "results": "a results file"}
_LABELS = {  # a question's blocks
    "test": ("prompt", "options", "explanation", "sample answer", "key points"),
    "answers": ("prompt", "options", "explanation", "your answer", "sample answer", "key points"),
    "results": ("feedback",),
}
_AFTER = {  # the fields that may come after a question's blocks; also "Your answer: none" in answers
    "test": ("correct",),
    "answers": ("correct", "your choice", "your choices", "score"),
    "results": (),
}
_FIELDS = {  # a question's fields this version knows
    "test": ("type", "points", "suggested time", "topic", "chapter", "correct"),
    "answers": ("type", "points", "suggested time", "time on question", "topic", "chapter", "correct",
                "your choice", "your choices", "score", "your answer", "revealed"),
    "results": ("score",),
}
_ALL = ("type", "points", "suggested time", "time on question", "topic", "chapter", "prompt")
_ALLOWED = {
    "test": {"single": _ALL + ("options", "correct", "explanation"),
             "multiple": _ALL + ("options", "correct", "explanation"),
             "open": _ALL + ("sample answer", "key points")},
    "answers": {"single": _ALL + ("options", "your choice", "correct", "score", "explanation"),
                "multiple": _ALL + ("options", "your choices", "correct", "score", "explanation"),
                "open": _ALL + ("revealed", "your answer", "sample answer", "key points")},
}
_REQUIRED = {  # in the order writers use
    "test": {"single": ("prompt", "options", "correct"), "multiple": ("prompt", "options", "correct"),
             "open": ("prompt", "sample answer")},
    "answers": {"single": ("prompt", "options", "your choice", "correct", "score"),
                "multiple": ("prompt", "options", "your choices", "correct", "score"),
                "open": ("prompt", "your answer", "sample answer")},
}
_A_QUESTION = {"single": "an a/b/c/d question", "multiple": "a multiple-choice question", "open": "an open question"}

_HEADING = re.compile(r"^question\s+(\d+)$", re.IGNORECASE)
_HEADING_WITH_TEXT = re.compile(r"^question\s+(\d+)(?!\d)\s*(\S.*)$", re.IGNORECASE)
_DASHES = re.compile(r"^-{10,}$")
_LABEL = re.compile(r"^([^\s:\\][^:]*):$")  # at the start of the line: inside a block, nothing else is structure
_FIELD = re.compile(r"^([^\s:\\][^:]*):[ \t]*(\S.*)$")
_OPTION = re.compile(r"^([A-Za-z])\)(?:[ \t]+(.*))?$")


def _same_text(a, b):
    return " ".join(a.split()).casefold() == " ".join(b.split()).casefold()


def _key(name):
    return " ".join(name.split()).casefold()


def _name(key, written=None):
    return _NAMES.get(key, written or key)


def _split_field(line):
    """(name, value) of a "Name: value" line, the value possibly empty; (None, None) if it isn't one."""
    name, sep, value = line.partition(":")
    name = name.strip()
    return (name, value.strip()) if sep and name else (None, None)


def _starts_part(kind, line):
    """The key of the part line starts inside a question's block, and whether that part is
    a block; None if line is text there."""
    if m := _LABEL.match(line):
        key = _key(m.group(1))
        return (key, True) if key in _LABELS[kind] else None
    if m := _FIELD.match(line):
        key = _key(m.group(1))
        if key in _AFTER[kind] or (kind == "answers" and key == "your answer" and m.group(2).casefold() == "none"):
            return key, False
    return None


def _is_structure(kind, context, line, next_line):
    """Whether line, followed by next_line, would be read as structure inside the block
    context ("preamble" or a question's block): what a backslash keeps as text."""
    if _HEADING.match(line) and next_line is not None and _DASHES.match(next_line):
        return True
    if context == "preamble":
        m = _LABEL.match(line)
        return bool(m) and _key(m.group(1)) == _PREAMBLE[kind]
    if context == "options" and _OPTION.match(line):
        return True
    return _starts_part(kind, line) is not None


def _unescape(kind, context, line, next_line):
    if line.startswith("\\") and _is_structure(kind, context, line.lstrip("\\"), next_line):
        return line[1:]
    return line


@dataclass
class _Part:
    key: str
    line: int  # from 1
    written: str  # the line as written
    block: bool
    value: str = ""  # a field's
    text: list = field(default_factory=list)  # a block's lines: (line number, line as written)
    in_text: bool = False  # met inside a block, where it may have been meant as text


# -- reading ----------------------------------------------------------------------------------

def parse(data):
    """The test, answers or results in data (the file's bytes, or its text), as its Format
    line says. Raises TestFileError."""
    return _Reader(_lines(data)).read()


def _lines(data):
    if isinstance(data, (bytes, bytearray)):
        data = bytes(data)
        if len(data) > MAX_BYTES:
            raise TestFileError("the file is larger than 5 MB, too large for a Notterizmus test file")
        if b"\x00" in data:
            raise TestFileError("this is a binary file, not a Notterizmus test file")
        if data.startswith(b"\xef\xbb\xbf"):
            data = data[3:]
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError as e:
            raise TestFileError("this isn't UTF-8 text; save the file as UTF-8",
                                line=data[:e.start].count(b"\n") + 1) from None
    else:
        text = str(data)
        if len(text) > MAX_BYTES // 4 and len(text.encode("utf-8", "surrogatepass")) > MAX_BYTES:
            raise TestFileError("the file is larger than 5 MB, too large for a Notterizmus test file")
        if "\x00" in text:
            raise TestFileError("this is a binary file, not a Notterizmus test file")
        text = text.removeprefix("\ufeff")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = [line.rstrip(" \t") for line in text.split("\n")]
    if text.endswith("\n"):
        lines.pop()  # it ends the last line; no line follows it
    return lines


class _Reader:
    def __init__(self, lines):
        self.lines = lines
        self.kind = None

    def fail(self, reason, line=None, question=None):
        raise TestFileError(reason, line=line, question=question)

    def read(self, totals=True):
        lines = self.lines
        i = next((k for k, line in enumerate(lines) if line.strip()), None)
        if i is None:
            self.fail("the file is empty")
        rule = lines[i + 1].strip() if i + 1 < len(lines) else ""
        if not re.fullmatch(r"=+", rule):
            self.fail("this doesn't look like a Notterizmus test file: its first line should be the title, "
                      "underlined with a line of “=”", line=min(i + 2, len(lines)))
        if len(rule) < 10:
            self.fail(f"the title's underline has {len(rule)} “=”; it needs at least 10", line=i + 2)
        title = lines[i].strip()
        if len(title) > MAX_TITLE:
            self.fail(f"the title is {len(title)} characters long; it can have at most {MAX_TITLE}", line=i + 1)

        header, end = self.header(i + 2)
        headings = [(k, int(m.group(1))) for k in range(end, len(lines) - 1)
                    if (m := _HEADING.match(lines[k])) and _DASHES.match(lines[k + 1])]
        preamble = self.preamble(end, headings[0][0] if headings else len(lines))
        if not headings:
            self.fail("the file has no questions: none starts with “Question 1” underlined with a line of “-”")

        values = {key: value for key, (value, _line, _written) in header["values"].items()}
        doc_type = {"test": Test, "answers": Answers, "results": Results}[self.kind]
        doc = doc_type(title=title.removesuffix(f" ({self.kind})") if self.kind != "test" else title,
                       **{key.replace(" ", "_"): value for key, value in values.items()})
        doc.extra, doc.lines = header["extra"], {key: line for key, (_v, line, _w) in header["values"].items()}
        doc.lines["format"] = i + 3
        if self.kind == "results":
            doc.summary = preamble
        else:
            doc.instructions = preamble
        for n, (k, number) in enumerate(headings):
            if number != n + 1:
                self.fail(f"the first question should be “Question 1”, not “Question {number}”" if n == 0
                          else f"question {n + 1} is missing: question {number} comes after question {n}" if number > n + 1
                          else f"question {number} appears twice: this one should be question {n + 1}", line=k + 1)
            if n == MAX_QUESTIONS:
                self.fail(f"a file can have at most {MAX_QUESTIONS} questions", line=k + 1)
            parts = self.scan(k + 2, headings[n + 1][0] if n + 1 < len(headings) else len(lines), number)
            if self.kind == "results":
                doc.questions.append(self.result_question(parts, number, k + 1))
            else:
                doc.questions.append(self.question(parts, number, k + 1, getattr(doc, "chapters", [])))
        if self.kind == "answers":
            self.check_answers(doc, header["values"], i + 3)
        elif self.kind == "results" and totals:
            check_total(doc, header["values"]["total score"][2])
        return doc

    # the header, and the preamble after it

    def header(self, start):
        """The header's fields, which start at line start, and where the header ends."""
        lines = self.lines
        end = start
        while end < len(lines) and lines[end].strip():
            end += 1
        missing = ("the line after the title's underline should give the format, such as "
                   "“Format: notterizmus-test/1”; this isn't a Notterizmus test file")
        if start >= end:
            self.fail(missing, line=start + 1)
        name, value = _split_field(lines[start].strip())
        if name is None or _key(name) != "format":
            if any(_key(_split_field(lines[k].strip())[0] or "") == "format" for k in range(start + 1, end)):
                shown = f"{name}:" if name is not None else _short(lines[start].strip())
                self.fail(f"the header should start with “Format:”, not “{shown}”", line=start + 1)
            self.fail(missing, line=start + 1)
        if not value:
            self.fail("“Format:” has no value", line=start + 1)
        m = re.fullmatch(r"notterizmus-([a-z]+)/(\d+)", value, re.IGNORECASE)
        if m and m.group(1).lower() in KINDS and int(m.group(2)) > VERSION:
            self.fail(f"this file was made by a newer version ({value}); update Notterizmus to import it")
        if not m or m.group(1).lower() not in KINDS or int(m.group(2)) != VERSION:
            self.fail(f"“{_short(value)}” isn't a format Notterizmus reads: it reads notterizmus-test/1, "
                      "notterizmus-answers/1 and notterizmus-results/1", line=start + 1)
        self.kind = kind = m.group(1).lower()

        values, extra, seen = {}, {}, {"format"}
        for k in range(start + 1, end):
            line = lines[k].strip()
            if self.heading_at(k) or _key(line.rstrip(":")) == _PREAMBLE[kind] and line.endswith(":"):
                self.fail(f"the header needs a blank line after it, before “{_short(line)}”", line=k + 1)
            name, value = _split_field(line)
            if name is None:
                self.fail(f"“{_short(line)}” should be a “Name: value” line of the header", line=k + 1)
            key = _key(name)
            if not value:
                self.fail(f"“{_name(key, name)}:” has no value", line=k + 1)
            if key in seen:
                self.fail(f"“{_name(key, name)}:” appears twice", line=k + 1)
            seen.add(key)
            if key in _HEADER[kind]:
                values[key] = (self.convert(key, value, k + 1), k + 1, value)
            else:
                extra[name] = value
        for key in _HEADER_REQUIRED[kind]:
            if key not in values:
                name = _NAMES[key]
                self.fail(f"the header needs {'an' if name[0] in 'AEIOU' else 'a'} “{name}:”", line=start + 1)
        if "yellow from" in values:
            yellow, line, written = values["yellow from"]
            if "target time" not in values:
                self.fail("“Yellow from:” needs a “Target time:”", line=line)
            if yellow >= values["target time"][0]:
                self.fail(f"“Yellow from: {written}” must be below the target time, {values['target time'][2]}", line=line)
        return {"values": values, "extra": extra}, end

    def heading_at(self, k):
        lines = self.lines
        return bool(_HEADING.match(lines[k])) and k + 1 < len(lines) and bool(_DASHES.match(lines[k + 1]))

    def preamble(self, start, end):
        """The text of the block before the questions, from line start to line end; None if there is none."""
        kind, label = self.kind, _NAMES[_PREAMBLE[self.kind]]
        block = None
        for k in range(start, end):
            raw, line = self.lines[k], self.lines[k].strip()
            if block is not None:
                m = _LABEL.match(raw)
                if not (m and _key(m.group(1)) == _PREAMBLE[kind]):
                    block.text.append((k + 1, raw))
                    continue
                self.fail(f"“{label}:” appears twice", line=k + 1)
            if not line:
                continue
            self.heading_like(line, k, None)
            name, value = _split_field(line)
            if name is not None and _key(name) == _PREAMBLE[kind]:
                if value:
                    self.fail(f"“{label}:” is a label: put its text on the lines below it", line=k + 1)
                block = _Part(_PREAMBLE[kind], k + 1, raw, block=True)
            elif name is not None and not value:
                self.fail(f"{_A_FILE[kind]} can't have “{name}:”; before the questions, it can have only “{label}:”",
                          line=k + 1)
            else:
                self.fail(f"“{_short(line)}” isn't in a block: before the questions, {_A_FILE[kind]} can have only "
                          f"“{label}:”", line=k + 1)
        if block is None:
            return None
        self.close(block, None)
        return self.text(block, "preamble")

    def heading_like(self, line, k, question):
        """Fails for a line where a part should start that looks like a question's heading but isn't one."""
        m = _HEADING_WITH_TEXT.match(line)
        if m and k + 1 < len(self.lines) and _DASHES.match(self.lines[k + 1]):
            self.fail(f"a question starts with “Question {m.group(1)}” alone on its line, not “{_short(line)}”",
                      line=k + 1, question=question)
        if _HEADING.match(line):
            self.fail(f"“{_short(line)}” isn't underlined with a line of “-”, so it doesn't start a question",
                      line=k + 1, question=question)

    # a question's parts

    def scan(self, start, end, number):
        """The parts of the question whose lines, after its heading, run from start to end."""
        kind, lines = self.kind, self.lines
        parts, block, blocks_begun = {}, None, False

        def add(part):
            first = parts.get(part.key)
            if first is not None:
                reason = f"“{_name(part.key, _split_field(first.written.strip())[0])}:” appears twice"
                if first.in_text:
                    reason += f"; if the one on line {first.line} is text, write it as “\\{first.written}”"
                self.fail(reason, line=part.line, question=number)
            parts[part.key] = part
            return part

        for k in range(start, end):
            raw = lines[k]
            if block is not None:
                found = _starts_part(kind, raw)
                if found is None:
                    block.text.append((k + 1, raw))
                    continue
                self.close(block, number)
                key, is_block = found
                part = add(_Part(key, k + 1, raw, is_block, value=_split_field(raw)[1], in_text=True))
                block = part if is_block else None
                continue
            line = raw.strip()
            if not line:
                continue
            self.heading_like(line, k, number)
            name, value = _split_field(line)
            if name is not None and not value:  # a label
                key = _key(name)
                if key not in _LABELS[kind]:
                    self.fail(self.unknown_label(name), line=k + 1, question=number)
                block = add(_Part(key, k + 1, raw, block=True))
                blocks_begun = True
            elif name is not None:  # a field
                key = _key(name)
                blank_answer = kind == "answers" and key == "your answer" and value.casefold() == "none"
                if key in _LABELS[kind] and not blank_answer:
                    self.fail(f"“{_name(key, name)}:” is a label: put its text on the lines below it", line=k + 1,
                              question=number)
                if blocks_begun and key not in _AFTER[kind] and not blank_answer:
                    self.fail(self.not_in_block(line), line=k + 1, question=number)
                add(_Part(key, k + 1, raw, block=False, value=value))
            else:
                if blocks_begun:
                    self.fail(self.not_in_block(line), line=k + 1, question=number)
                example = "Feedback" if kind == "results" else "Prompt"
                self.fail(f"“{_short(line)}” is neither a “Name: value” field nor a label such as “{example}:”",
                          line=k + 1, question=number)
        if block is not None:
            self.close(block, number)
        return parts

    def unknown_label(self, name):
        if self.kind == "results":
            return f"“{name}:” isn't a label of a question in a results file: the only one is “Feedback:”"
        labels = [f"“{_NAMES[key]}:”" for key in _LABELS[self.kind]]
        where = "of a test question" if self.kind == "test" else "of a question in an answers file"
        return f"“{name}:” isn't a label {where}: they are {', '.join(labels[:-1])} and {labels[-1]}"

    def not_in_block(self, line):
        example = "Feedback" if self.kind == "results" else "Explanation"
        return f"“{_short(line)}” isn't in a block: text goes under a label, such as “{example}:”"

    def close(self, block, number):
        if any(raw for _n, raw in block.text):
            return
        label = _NAMES[block.key]
        if block.key == "your answer":
            reason = f"“{label}:” has no text; a blank answer is “Your answer: none”"
        elif self.kind == "results":
            reason = f"“{label}:” has no text: write it, or remove the label"
        else:
            reason = f"“{label}:” has no text"
        self.fail(reason, line=block.line, question=number)

    def text(self, block, context):
        out = []
        for n, raw in block.text:
            out.append(_unescape(self.kind, context, raw, self.lines[n] if n < len(self.lines) else None))
        return _join(out)

    def convert(self, key, value, line, question=None):
        try:
            return _CONVERT[key](value, _NAMES[key], self.kind)
        except _Bad as e:
            reason = str(e)
        self.fail(reason, line=line, question=question)

    def field(self, parts, key, number):
        part = parts[key]
        return self.convert(key, part.value, part.line, number)

    def question(self, parts, number, heading, chapters):
        """A test's or an answers file's question from its parts."""
        kind = self.kind
        if "type" not in parts:
            self.fail("the question needs a “Type:”: single, multiple or open", line=heading, question=number)
        qtype = self.field(parts, "type", number)
        for part in sorted(parts.values(), key=lambda p: p.line):
            if part.key in _FIELDS[kind] + _LABELS[kind] and part.key not in _ALLOWED[kind][qtype]:
                self.fail(self.not_allowed(qtype, part.key), line=part.line, question=number)
        for key in _REQUIRED[kind][qtype]:
            if key not in parts:
                self.fail(self.missing(qtype, key), line=heading, question=number)

        q = Question(number, qtype, self.text(parts["prompt"], "prompt"))
        q.lines = {"heading": heading, **{key: part.line for key, part in parts.items()}}
        for key in ("points", "suggested time", "time on question", "revealed", "topic", "chapter"):
            if key in parts and key in _FIELDS[kind]:
                setattr(q, key.replace(" ", "_"), self.field(parts, key, number))
        if q.chapter is not None and chapters and not any(parse_chapter(q.chapter).matches(c) for c in chapters):
            self.fail(f"“Chapter: {q.chapter}” isn't one of the header's chapters: {'; '.join(map(str, chapters))}",
                      line=parts["chapter"].line, question=number)
        q.extra = {_split_field(part.written.strip())[0]: part.value for part in parts.values()
                   if part.key not in _FIELDS[kind] + _LABELS[kind]}
        if q.is_choice:
            q.options = self.options(parts["options"], number)
            last = q.options[-1].letter
            if kind == "answers":
                key = "your choice" if qtype == "single" else "your choices"
                q.chosen = self.field(parts, key, number)
                shown = f"{_NAMES[key]}: {parts[key].value}"
                if qtype == "single" and len(q.chosen) > 1:
                    self.fail(f"an a/b/c/d question takes one choice, but “{shown}” names {len(q.chosen)}",
                              line=parts[key].line, question=number)
                if any(letter > last for letter in q.chosen):
                    self.fail(f"“{shown}”, but the options only go from a to {last}", line=parts[key].line,
                              question=number)
            q.correct = self.field(parts, "correct", number)
            shown, line = f"Correct: {parts['correct'].value}", parts["correct"].line
            if qtype == "single" and not q.correct:
                self.fail(f"“{shown}”, but an a/b/c/d question has one right option", line=line, question=number)
            if qtype == "single" and len(q.correct) > 1:
                self.fail(f"an a/b/c/d question has one right option, but “{shown}” names {len(q.correct)}",
                          line=line, question=number)
            if not q.correct:
                self.fail(f"“{shown}”, but a multiple-choice question has at least one right option", line=line,
                          question=number)
            if any(letter > last for letter in q.correct):
                self.fail(f"“{shown}”, but the options only go from a to {last}", line=line, question=number)
            if qtype == "multiple" and len(q.correct) == len(q.options):
                self.fail("a multiple-choice question must leave at least one option wrong", line=line, question=number)
            if kind == "answers":
                q.score = self.field(parts, "score", number)
            if "explanation" in parts:
                q.explanation = self.text(parts["explanation"], "explanation")
        else:
            if kind == "answers":
                answer = parts["your answer"]
                q.answer = self.text(answer, "your answer") if answer.block else None
            q.sample_answer = self.text(parts["sample answer"], "sample answer")
            if "key points" in parts:
                q.key_points = self.key_points(parts["key points"], number)
        return q

    def not_allowed(self, qtype, key):
        if qtype == "multiple" and key == "your choice":
            return "a multiple-choice question takes “Your choices:”, not “Your choice:”"
        if qtype == "single" and key == "your choices":
            return "an a/b/c/d question takes “Your choice:”, not “Your choices:”"
        if qtype == "open" and key == "score":
            return "an open question has no “Score:” in an answers file; the rater scores it"
        return f"{_A_QUESTION[qtype]} can't have “{_NAMES[key]}:”"

    def missing(self, qtype, key):
        a = _A_QUESTION[qtype]
        return {
            "prompt": "the question needs a “Prompt:”",
            "options": f"{a} needs “Options:”",
            "correct": f"{a} needs “Correct:”, its right option{'' if qtype == 'single' else 's'}",
            "your choice": f"{a} needs “Your choice:”, a letter or none",
            "your choices": f"{a} needs “Your choices:”, letters or none",
            "score": f"{a} needs a “Score:”",
            "your answer": f"{a} needs “Your answer:”; a blank answer is “Your answer: none”",
            "sample answer": f"{a} needs a “Sample answer:”",
        }[key]

    def options(self, block, number):
        options = []  # [letter, line, lines]
        for n, raw in block.text:
            m = _OPTION.match(raw)
            if m:
                letter = m.group(1).lower()
                if len(options) == MAX_OPTIONS:
                    self.fail(f"a question can have at most {MAX_OPTIONS} options, a) to j)", line=n, question=number)
                if letter != chr(ord("a") + len(options)):
                    where = f"comes after “{options[-1][0]})”" if options else "comes first"
                    self.fail(f"“{letter})” {where}: options are lettered in order, a), b), c)…", line=n, question=number)
                options.append([letter, n, [m.group(2) or ""]])
            elif options:
                following = self.lines[n] if n < len(self.lines) else None
                options[-1][2].append(_unescape(self.kind, "options", raw, following))
            elif raw.strip():
                self.fail(f"“{_short(raw.strip())}” isn't an option: each option starts with its letter, such as “a) ”",
                          line=n, question=number)
        result = []
        for letter, n, text in options:
            option = Option(letter, _join(text))
            if not option.text:
                self.fail(f"option {letter}) has no text", line=n, question=number)
            same = next((o for o in result if _same_text(o.text, option.text)), None)
            if same is not None:
                self.fail(f"options {same.letter}) and {letter}) are the same", line=n, question=number)
            result.append(option)
        if len(result) < 2:
            self.fail(f"“Options:” has only {len(result)} option; a question needs at least 2", line=block.line,
                      question=number)
        return result

    def key_points(self, block, number):
        points = []
        for n, raw in block.text:
            line = raw.strip()
            if not line:
                continue
            if not line.startswith("- ") or not line[2:].strip():
                self.fail(f"each key point is a line starting with “- ”, but “{_short(line)}” isn't", line=n,
                          question=number)
            points.append(line[2:].strip())
        return points

    def result_question(self, parts, number, heading):
        if "score" not in parts:
            self.fail("the question needs a “Score:”", line=heading, question=number)
        score, part = self.field(parts, "score", number), parts["score"]
        if score.got is None:
            self.fail(f"“Score: {part.value}” is still the template's: give the question its score", line=part.line,
                      question=number)
        if score.max <= 0:
            self.fail(f"“Score: {part.value}” is out of {format_number(score.max)}, but a question's points are above 0",
                      line=part.line, question=number)
        if score.got > score.max:
            self.fail(f"“Score: {part.value}” is above the question's {format_number(score.max)} points",
                      line=part.line, question=number)
        q = ResultQuestion(number, score)
        q.lines = {"heading": heading, **{key: p.line for key, p in parts.items()}}
        if "feedback" in parts:
            q.feedback = self.text(parts["feedback"], "feedback")
        q.extra = {_split_field(p.written.strip())[0]: p.value for p in parts.values() if p.key not in ("score", "feedback")}
        return q

    # the checks of a whole file, last

    def check_answers(self, doc, values, format_line):
        choice = [q for q in doc.questions if q.is_choice]
        if choice and doc.choice_scoring is None:
            self.fail("the header needs “Choice scoring:”, because the test has choice questions", line=format_line)
        if choice and doc.choice_score is None:
            self.fail("the header needs a “Choice score:”, because the test has choice questions", line=format_line)
        if doc.finished.at < doc.started.at:
            self.fail("“Finished:” is before “Started:”", line=values["finished"][1])
        apart = int((doc.finished.at - doc.started.at).total_seconds())
        if doc.time_spent != apart:
            self.fail(f"“Time spent: {values['time spent'][2]}”, but “Started:” and “Finished:” are "
                      f"{format_duration(apart)} apart", line=values["time spent"][1])
        right = bracket(apart, doc.target_time, doc.yellow_from)
        if doc.time_bracket != right:
            shown = f"Time bracket: {values['time bracket'][2]}"
            if doc.target_time is None:
                reason = f"“{shown}”, but the test has no target time, so it is none"
            else:
                yellow = default_yellow(doc.target_time) if doc.yellow_from is None else doc.yellow_from
                reason = (f"“{shown}”, but {format_duration(apart)} against a {format_duration(doc.target_time)} "
                          f"target, yellow from {format_duration(yellow)}, is {right}")
            self.fail(reason, line=values["time bracket"][1])
        got = out_of = Decimal(0)
        for q in choice:
            score = doc.choice_scoring.score(q.points, q.correct, q.chosen)
            if q.score.got != score or q.score.max != q.points:
                name = "Your choice" if q.type == "single" else "Your choices"
                self.fail(f"“Score: {q.score}”, but “{name}: {format_letters(q.chosen)}” scores "
                          f"{Score(score, q.points)} by the rule “{doc.choice_scoring}”", line=q.lines["score"],
                          question=q.number)
            got, out_of = got + score, out_of + q.points
        if doc.choice_score is not None and (doc.choice_score.got != got or doc.choice_score.max != out_of):
            self.fail(f"“Choice score: {values['choice score'][2]}”, but the choice questions' scores add up to "
                      f"{Score(got, out_of)}", line=values["choice score"][1])


def check_total(results, written=None):
    """Fails if the results' Total score isn't their questions' scores added up."""
    got = sum((q.score.got for q in results.questions), Decimal(0))
    out_of = sum((q.score.max for q in results.questions), Decimal(0))
    total, line = results.total_score, results.lines.get("total score")
    shown = f"Total score: {written or total}"
    if total.got is None:
        raise TestFileError(f"“{shown}” is still the template's: add the scores up with “ntest.py finalize”", line=line)
    if total.got != got or total.max != out_of:
        raise TestFileError(f"“{shown}”, but the questions' scores add up to {Score(got, out_of, percent(got, out_of))}",
                            line=line)
    if total.percent is not None and total.percent != percent(got, out_of):
        raise TestFileError(f"“{shown}”, but {Score(got, out_of)} is {percent(got, out_of):.1f}%", line=line)


def check_against(results, answers):
    """Fails if results don't fit the attempt in answers: the same test, attempt and
    questions, each out of its points, with the app's choice scores and no open question
    below 0. The lines named are the results'."""
    if results.test_id != answers.test_id:
        raise TestFileError(f"these results are for the test “{results.test_id}”, but the answers are for "
                            f"“{answers.test_id}”", line=results.lines.get("test id"))
    if results.attempt_id != answers.attempt_id:
        raise TestFileError(f"these results are for the attempt {results.attempt_id}, but the answers are for "
                            f"{answers.attempt_id}", line=results.lines.get("attempt id"))
    if len(results.questions) != len(answers.questions):
        raise TestFileError(f"the results have {_count(len(results.questions), 'question')}, but the answers have "
                            f"{len(answers.questions)}")
    for r, a in zip(results.questions, answers.questions):
        line, number = r.lines.get("score"), r.number
        if r.score.max != a.points:
            raise TestFileError(f"“Score: {r.score}” is out of {format_number(r.score.max)}, but the question has "
                                f"{_count(a.points, 'point')}", line=line, question=number)
        if a.is_choice:
            rule = answers.choice_scoring or DEFAULT_SCORING
            score = a.score or Score(rule.score(a.points, a.correct, a.chosen or ()), a.points)
            if r.score.got != score.got:
                raise TestFileError(f"the results give {r.score}, but {_your_choice(a)} {score}", line=line,
                                    question=number)
        elif r.score.got < 0:
            raise TestFileError(f"“Score: {r.score}”, but an open question scores from 0 to its points", line=line,
                                question=number)


def _your_choice(q):
    """What was chosen in a choice question, as a reason to the score that follows."""
    chosen, answer = format_letters(q.chosen or ()), format_letters(q.correct)
    if q.type == "single":
        if not q.chosen:
            return f"you chose none (the answer is {answer}), which scores"
        if set(q.chosen) == set(q.correct):
            return f"your choice {chosen} was right, which scores"
        return f"your choice {chosen} was wrong (the answer is {answer}), which scores"
    if not q.chosen:
        return f"you ticked none (the answer is {answer}), which scores"
    return f"your choices {chosen} (the answer is {answer}) score"


def _plain(value, _name, _kind):
    return value


def _positive_duration(value, name, _kind):
    seconds = parse_duration(value)
    if seconds <= 0:
        raise _Bad(f"“{name}: {value}” must be above 0")
    return seconds


def _exact_stamp(value, name, _kind):
    stamp = parse_stamp(value)
    if not stamp.seconds or stamp.at.tzinfo is None:
        raise _Bad(f"“{name}:” needs seconds and an offset from UTC, such as “2026-12-08 15:02:11 +02:00”")
    return stamp


def _whole(value, name, _kind):
    if not re.fullmatch(r"\d+", value):
        raise _Bad(f"“{_short(value)}” isn't a whole number")
    if int(value) < 1:
        raise _Bad(f"“{name}: {value}” must be above 0")
    return int(value)


def _points(value, name, _kind):
    points = parse_number(value)
    if points <= 0:
        raise _Bad(f"“{name}: {value}” must be above 0")
    if points > MAX_POINTS:
        raise _Bad(f"“{name}: {value}” is more than {MAX_POINTS}, the most a question can have")
    return points


def _type(value, _name, _kind):
    t = value.casefold()
    if t not in TYPES:
        raise _Bad(f"“{_short(value)}” isn't a question type: single, multiple or open")
    return t


def _yes_no(value, name, _kind):
    t = value.casefold()
    if t not in ("yes", "no"):
        raise _Bad(f"“{name}: {_short(value)}” should be yes or no")
    return t == "yes"


def _bracket(value, _name, _kind):
    t = value.casefold()
    if t not in BRACKETS:
        raise _Bad(f"“{_short(value)}” isn't a time bracket: green, yellow, red or none")
    return t


_CONVERT = {
    "test id": lambda v, n, k: parse_test_id(v),
    "attempt id": lambda v, n, k: parse_attempt_id(v),
    "attempt number": _whole,
    "language": lambda v, n, k: parse_language(v),
    "book": _plain, "generator": _plain, "sources": _plain, "app": _plain, "rater": _plain, "topic": _plain,
    "chapter": _plain, "assessment": _plain, "revealed": _yes_no,
    "chapters": lambda v, n, k: parse_chapters(v),
    "target time": _positive_duration, "yellow from": _positive_duration, "suggested time": _positive_duration,
    "time spent": lambda v, n, k: parse_duration(v), "time on questions": lambda v, n, k: parse_duration(v),
    "time on question": lambda v, n, k: parse_duration(v),
    "choice scoring": lambda v, n, k: parse_choice_scoring(v),
    "created": lambda v, n, k: parse_stamp(v), "exported": lambda v, n, k: parse_stamp(v),
    "rated": lambda v, n, k: parse_stamp(v),
    "started": _exact_stamp, "finished": _exact_stamp,
    "time bracket": _bracket,
    "choice score": lambda v, n, k: parse_score(v, name=n),
    "total score": lambda v, n, k: parse_score(v, unscored=True, total=True, name=n),
    "type": _type, "points": _points,
    "correct": lambda v, n, k: parse_letters(v), "your choice": lambda v, n, k: parse_letters(v),
    "your choices": lambda v, n, k: parse_letters(v),
    "score": lambda v, n, k: parse_score(v, unscored=k == "results"),
}


# -- writing ----------------------------------------------------------------------------------

def write(doc):
    """doc's text, in the form writers use: LF line endings, the parts in the documented
    order, and escaping. Texts are written without spaces at line ends or blank lines
    around them; an empty text writes its label alone (the template's)."""
    kind = doc.kind
    title = doc.title if kind == "test" else f"{doc.title} ({kind})"
    out = [title, "=" * RULE, f"Format: notterizmus-{kind}/{VERSION}"]
    for key in _HEADER[kind]:
        value = getattr(doc, key.replace(" ", "_"))
        if value is not None and value != [] and value != "":
            out.append(f"{_NAMES[key]}: {_format(key, value)}")
    out += [f"{name}: {value}" for name, value in doc.extra.items()]
    out.append("")
    preamble = doc.summary if kind == "results" else doc.instructions
    if preamble is not None:
        _block(out, kind, "preamble", _NAMES[_PREAMBLE[kind]], preamble)
        out.append("")
    for n, q in enumerate(doc.questions):
        if n:
            out.append("")
        out += [f"Question {q.number}", "-" * RULE]
        if kind == "results":
            out.append(f"Score: {q.score}")
            out += [f"{name}: {value}" for name, value in q.extra.items()]
            _block(out, kind, "feedback", "Feedback", q.feedback)
        else:
            _write_question(out, kind, q)
    return "\n".join(out) + "\n"


def _format(key, value):
    if key in ("target time", "yellow from", "time spent", "time on questions", "suggested time", "time on question"):
        return format_duration(value)
    if key == "chapters":
        return "; ".join(map(str, value))
    return str(value)


def _write_question(out, kind, q):
    fields = [("Type", q.type), ("Points", None if q.points == 1 else format_number(q.points)),
              ("Suggested time", q.suggested_time and format_duration(q.suggested_time))]
    if kind == "answers":
        fields.append(("Time on question", None if q.time_on_question is None else format_duration(q.time_on_question)))
        fields.append(("Revealed", "yes" if q.revealed else None))
    fields += [("Topic", q.topic), ("Chapter", q.chapter), *q.extra.items()]
    out += [f"{name}: {value}" for name, value in fields if value]
    _block(out, kind, "prompt", "Prompt", q.prompt)
    if q.is_choice:
        out.append("Options:")
        for option in q.options:
            lines = _clean(option.text)
            out.append(f"{option.letter}) {lines[0]}".rstrip() if lines else f"{option.letter})")
            out += _escape(kind, "options", lines[1:])
        if kind == "answers":
            out.append(f"{'Your choice' if q.type == 'single' else 'Your choices'}: {format_letters(q.chosen or ())}")
        out.append(f"Correct: {format_letters(q.correct)}")
        if kind == "answers" and q.score is not None:
            out.append(f"Score: {q.score}")
        _block(out, kind, "explanation", "Explanation", q.explanation)
    else:
        if kind == "answers":
            if q.answer is None or not q.answer.strip():
                out.append("Your answer: none")
            else:
                _block(out, kind, "your answer", "Your answer", q.answer)
        _block(out, kind, "sample answer", "Sample answer", q.sample_answer)
        if q.key_points:
            out.append("Key points:")
            out += [f"- {point.strip()}" for point in q.key_points]


def _block(out, kind, context, label, text):
    if text is None:
        return
    out.append(f"{label}:")
    out += _escape(kind, context, _clean(text))


def _clean(text):
    """text's lines, without spaces at their ends or blank lines around them."""
    lines = [line.rstrip(" \t") for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n")]
    while lines and not lines[0]:
        lines.pop(0)
    while lines and not lines[-1]:
        lines.pop()
    return lines


def _escape(kind, context, lines):
    """lines, with a backslash before each that would otherwise be read as structure."""
    return ["\\" + line if _is_structure(kind, context, line.lstrip("\\"), lines[n + 1] if n + 1 < len(lines) else None)
            else line for n, line in enumerate(lines)]


def _join(lines):
    return "\n".join(_clean("\n".join(lines))) if lines else ""


# -- the rater's steps ------------------------------------------------------------------------

def template(answers):
    """Results to fill in for answers: the choice questions scored as the app scored them,
    the open ones "?", and an empty Feedback where a question is short of full marks, and
    an empty Summary."""
    questions = []
    for q in answers.questions:
        if q.is_choice:
            questions.append(ResultQuestion(q.number, Score(q.score.got, q.points),
                                            feedback=None if q.score.got == q.points else ""))
        else:
            questions.append(ResultQuestion(q.number, Score(None, q.points), feedback=""))
    out_of = sum((q.points for q in answers.questions), Decimal(0))
    if all(q.is_choice for q in answers.questions):
        got = sum((q.score.got for q in questions), Decimal(0))
        total = Score(got, out_of, percent(got, out_of))
    else:
        total = Score(None, out_of)
    return Results(answers.title, answers.test_id, answers.attempt_id, total, questions, summary="")


def finalize(results):
    """results with their Total score added up from their questions' scores."""
    got = sum((q.score.got for q in results.questions), Decimal(0))
    out_of = sum((q.score.max for q in results.questions), Decimal(0))
    results.total_score = Score(got, out_of, percent(got, out_of))
    return results


# -- the command line: ntest.py -----------------------------------------------------------------

class _Usage(Exception):
    """A bad argument: exit status 2."""


def _count(n, word):
    return f"{format_number(n) if isinstance(n, Decimal) else n} {word}{'' if n == 1 else 's'}"


def _by_type(questions, value):
    totals = {}
    for q in questions:
        totals[q.type] = totals.get(q.type, 0) + value(q)
    return ", ".join(f"{format_number(Decimal(totals[t]))} {t}" for t in TYPES if t in totals)


def summary(doc):
    """What check says about a valid file."""
    questions = doc.questions
    if doc.kind == "results":
        return f"results, {_count(len(questions), 'question')}, {doc.total_score}"
    points = sum((q.points for q in questions), Decimal(0))
    text = f"{doc.kind}, {_count(len(questions), 'question')} ({_by_type(questions, lambda q: 1)}), {_count(points, 'point')}"
    if doc.kind == "test":
        return text + (f", target {format_duration(doc.target_time)}" if doc.target_time else ", no target time")
    spent = format_duration(doc.time_spent)
    text += (f", {spent} against a {format_duration(doc.target_time)} target ({doc.time_bracket})" if doc.target_time
             else f", {spent}, no target time")
    return text + (f", choices {doc.choice_score}" if doc.choice_score is not None else "")


def _load(path, kinds=KINDS, totals=True):
    try:
        data = Path(path).read_bytes()
    except OSError as e:
        raise _Usage(f"can't read {path}: {e.strerror or e}") from None
    doc = _Reader(_lines(data)).read(totals=totals)
    if doc.kind not in kinds:
        raise _Usage(f"{path} is {'an' if doc.kind == 'answers' else 'a'} {doc.kind} file; this needs "
                     f"{' or '.join(('an ' if k == 'answers' else 'a ') + k for k in kinds)} file")
    return doc


def _check(args):
    doc = _load(args.file, ("results",) if args.against else KINDS)
    if args.against:
        try:
            answers = _load(args.against, ("answers",))
        except TestFileError as e:
            print(f"The answers file has an error: {e}", file=sys.stderr)
            return 1
        check_against(doc, answers)
    print("OK: " + summary(doc) + (", and they fit the answers" if args.against else ""))
    return 0


def open_score(points, fraction):
    """A share of an open question's points as the rater scores it: fraction to a step of
    5%, then times points, to two decimals. open_score(8, 0.7) is 5.6."""
    steps = round_half_away(Fraction(fraction) * 20, 0)
    return round_half_away(Fraction(steps) / 20 * Fraction(points), 2)


def _score(args):
    if len(args.args) == 2:
        try:
            points, fraction = parse_number(args.args[0]), Decimal(args.args[1].strip().replace(",", "."))
        except (ValueError, ArithmeticError):
            raise _Usage(f"score POINTS FRACTION takes two numbers, such as “score 8 0.7”, not "
                         f"“{' '.join(args.args)}”") from None
        if points <= 0 or not 0 <= fraction <= 1:
            raise _Usage("score POINTS FRACTION takes points above 0 and a fraction from 0 to 1, such as “score 8 0.7”")
        print(format_number(open_score(points, fraction)))
        return 0
    if len(args.args) != 1:
        raise _Usage("score takes an answers file, or POINTS FRACTION")
    answers = _load(args.args[0], ("answers",))
    rule = answers.choice_scoring or DEFAULT_SCORING
    print(f"By the rule “{rule}”:")
    for q in answers.questions:
        if q.is_choice:
            print(f"Question {q.number}, {q.type}: chose {format_letters(q.chosen)}, the answer is "
                  f"{format_letters(q.correct)}: {Score(rule.score(q.points, q.correct, q.chosen), q.points)}")
        else:
            print(f"Question {q.number}, open: for the rater, out of {format_number(q.points)}")
    if answers.choice_score is not None:
        print(f"Choice score: {answers.choice_score}")
    return 0


def _template(args):
    sys.stdout.write(write(template(_load(args.answers, ("answers",)))))
    return 0


def _finalize(args):
    results = finalize(_load(args.results, ("results",), totals=False))
    Path(args.results).write_text(write(results), encoding="utf-8")
    print(f"Total score: {results.total_score}")
    return 0


def _new_id(args):
    print(new_id(args.title))
    return 0


def _stats(args):
    doc = _load(args.test, ("test", "answers"))
    questions = doc.questions
    print(doc.title)
    print(f"{_count(len(questions), 'question')}: {_by_type(questions, lambda q: 1)}")
    points = sum((q.points for q in questions), Decimal(0))
    print(f"{_count(points, 'point')}: {_by_type(questions, lambda q: q.points)}")
    timed = [q.suggested_time for q in questions if q.suggested_time]
    if timed:
        line = f"Suggested times: {format_duration(sum(timed))}"
        if len(timed) < len(questions):
            line += f" for {len(timed)} of the {len(questions)} questions"
        if doc.target_time:
            share = round_half_away(Fraction(sum(timed) * 100, doc.target_time), 0)
            line += f", {share}% of the target, {format_duration(doc.target_time)}"
        print(line)
    else:
        print("Suggested times: none")
    for qtype in ("single", "multiple"):
        chosen = [q for q in questions if q.type == qtype]
        if chosen:
            letters = "abcdefghij"[:max(len(q.options) for q in chosen)]
            counts = ", ".join(f"{x} {sum(x in q.correct for q in chosen)}" for x in letters)
            print(f"Right letters of the {qtype} questions: {counts}")
    return 0


def main(argv=None):
    prog = "ntest.py" if Path(__file__).name == "ntest.py" else "python3 -m notterizmus.custom_test_txt"
    parser = argparse.ArgumentParser(prog=prog, description="Check Notterizmus's custom test files (tests, answers "
                                     "and results) and help to rate an attempt.")
    commands = parser.add_subparsers(dest="command", required=True, metavar="COMMAND")
    c = commands.add_parser("check", help="check a file of any of the three kinds")
    c.add_argument("file", metavar="FILE")
    c.add_argument("--against", metavar="ANSWERS", help="check a results file against its answers file too")
    c.set_defaults(run=_check)
    c = commands.add_parser("score", help="each choice question's score and the sum, or with POINTS FRACTION, an "
                            "open question's score: the fraction to 5%%, times the points")
    c.add_argument("args", nargs="+", metavar="ANSWERS | POINTS FRACTION")
    c.set_defaults(run=_score)
    c = commands.add_parser("template", help="a results file to fill in, on standard output")
    c.add_argument("answers", metavar="ANSWERS")
    c.set_defaults(run=_template)
    c = commands.add_parser("finalize", help="write a results file's Total score from its questions' scores")
    c.add_argument("results", metavar="RESULTS")
    c.set_defaults(run=_finalize)
    c = commands.add_parser("new-id", help="a new Test ID for a test of this title")
    c.add_argument("title", metavar="TITLE")
    c.set_defaults(run=_new_id)
    c = commands.add_parser("stats", help="a test's questions by type, points, suggested times against the "
                            "target, and how the right letters are spread")
    c.add_argument("test", metavar="TEST")
    c.set_defaults(run=_stats)
    args = parser.parse_args(argv)
    try:
        return args.run(args)
    except TestFileError as e:
        print(e, file=sys.stderr)
        return 1
    except _Usage as e:
        print(f"{prog}: {e}", file=sys.stderr)
        return 2


def _short(text, limit=60):
    text = text.strip()
    return text if len(text) <= limit else text[:limit - 1].rstrip() + "…"


if __name__ == "__main__":
    sys.exit(main())
