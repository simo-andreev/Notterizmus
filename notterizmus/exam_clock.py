"""The exam clock of a custom test's attempt (R37, C1–C3): real time from Start to Finish,
with no pause, in the brackets the test file sets (no GTK).

It is given the time rather than reading it, so the page asks it what to show at a time
of the page's choosing, and UI tests give it a made-up one (C7)."""
from __future__ import annotations

import math

from .custom_test_txt import bracket, default_yellow


def time_spent(started, finished):
    """Whole seconds from started to finished (aware datetimes); a clock set back counts as 0."""
    return max(0, math.floor((finished - started).total_seconds()))


def clock_text(seconds):
    """'12:34', or '1:02:03' past an hour."""
    hours, rest = divmod(int(seconds), 3600)
    minutes, seconds = divmod(rest, 60)
    return f"{hours}:{minutes:02d}:{seconds:02d}" if hours else f"{minutes}:{seconds:02d}"


def spoken(seconds):
    """'12 minutes 34 seconds': for tooltips, screen readers and messages."""
    hours, rest = divmod(int(seconds), 3600)
    minutes, seconds = divmod(rest, 60)
    parts = [f"{n} {unit}{'' if n == 1 else 's'}" for n, unit in ((hours, "hour"), (minutes, "minute"),
                                                                    (seconds, "second")) if n]
    return " ".join(parts) or "0 seconds"


class ExamClock:
    """An attempt's clock: started (an aware datetime), the target and the time the clock
    turns yellow in seconds (None: no target; 80% of it)."""

    def __init__(self, started, target=None, yellow=None):
        self.started, self.target = started, target
        self.yellow = None if target is None else (default_yellow(target) if yellow is None else yellow)

    def elapsed(self, now):
        return time_spent(self.started, now)

    def bracket(self, now):
        return bracket(self.elapsed(now), self.target, self.yellow)

    def text(self, now):
        """'12:34 left' until the target, then '+1:40 over'; '12:34' without a target."""
        elapsed = self.elapsed(now)
        if self.target is None:
            return clock_text(elapsed)
        if elapsed <= self.target:
            return f"{clock_text(self.target - elapsed)} left"
        return f"+{clock_text(elapsed - self.target)} over"

    def description(self, now):
        """'12 minutes 34 seconds left, green': the clock in words, with its bracket, for
        its tooltip and accessible description (color is never the only sign)."""
        elapsed = self.elapsed(now)
        if self.target is None:
            return spoken(elapsed)
        words = (f"{spoken(self.target - elapsed)} left" if elapsed <= self.target
                 else f"{spoken(elapsed - self.target)} over")
        return f"{words}, {self.bracket(now)}"

    def next_tick(self, now):
        """Seconds until the shown time next changes: on the second of the start."""
        since = (now - self.started).total_seconds()
        if since < 0:
            return -since
        return math.floor(since) + 1 - since

    def next_change(self, now):
        """Whole seconds until the bracket changes, or None if it won't again."""
        if self.target is None:
            return None
        elapsed = self.elapsed(now)
        if elapsed < self.yellow:
            return self.yellow - elapsed
        if elapsed <= self.target:
            return self.target + 1 - elapsed
        return None

    def message(self, turned):
        """What the window says when the clock turns yellow or red (C4)."""
        if turned == "yellow":
            return f"{spoken(self.target - self.yellow)} left"
        if turned == "red":
            return "Time's up; the clock keeps counting"
        return None
