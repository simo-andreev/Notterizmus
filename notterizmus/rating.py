"""Rate with Claude… (R38's F, W, B, S5): find Claude Code, build the command that rates
an answers file with the app's own copy of the rater skill, keep its run folder, and
read what it reports. GTK-free (N4): the window starts the process (Gio.Subprocess) and
shows the run.

The app never opens a network connection itself (R37's D10, as R38's D7 amends it): it
starts Claude Code, with your OK each time."""
from __future__ import annotations

import json
import logging
import os
import re
import shlex
import shutil
import tempfile
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

from . import custom_test_txt as ct
from .paths import cache_dir, state_dir

log = logging.getLogger(__name__)

PLUGIN = "notterizmus-tests"
RATER = f"{PLUGIN}:notterizmus-test-rater"
MIN_VERSION = (2, 1, 220)  # the oldest checked with every option W3 uses (the spike's, 2026-12-18)
TIMEOUT_MINUTES = 10       # W6, unless the rules file's [rater] timeout_minutes says otherwise
STOP_GRACE = 5             # W5: seconds between SIGTERM and SIGKILL
ANSWERS, RESULTS = "answers.txt", "results.txt"
KEEP_FAILED = 5            # B3

# What Claude Code is given of the app's environment: what it needs to find your sign-in,
# its own settings and programs, and a proxy. Not ANTHROPIC_API_KEY: a run counts toward
# your plan, never a separately billed key (D10).
_ENV = ("HOME", "USER", "LOGNAME", "PATH", "LANG", "LANGUAGE", "LC_ALL", "LC_CTYPE", "TMPDIR",
        "XDG_RUNTIME_DIR", "XDG_CONFIG_HOME", "XDG_CACHE_HOME", "XDG_DATA_HOME", "XDG_STATE_HOME",
        "CLAUDE_CONFIG_DIR", "HTTP_PROXY", "HTTPS_PROXY", "NO_PROXY", "http_proxy", "https_proxy", "no_proxy")

PROMPT = ("Rate the attempt in answers.txt with the notterizmus-test-rater skill. This is a run from "
          "Notterizmus: nobody reads this chat, so ask nothing. Save the results as results.txt in this "
          "folder, show no table, and end with one line: RATED, or NOT RATED: <reason>. This run allows only "
          "two commands, run from the current folder exactly in this form, without cd and without quotes "
          "around the path: `python3 {ntest} check|template|finalize|score …` (template's output may go to "
          "results.txt with >) and `date …`. Anything else is refused. Create, copy or delete no file but "
          "results.txt.")

NOT_INSTALLED = ("Claude Code isn't installed. Install it from claude.com/claude-code, or use Export Answers… and "
                 "rate the file in Claude.")
NOT_SIGNED_IN = "Claude Code isn't signed in. Run claude auth login in a terminal, then try again."
EXPIRED = "Claude Code's sign-in has expired. Run claude auth login in a terminal, then try again."
LOGIN = "auth login"
NO_PLUGIN = "The app's copy of the rater skill wasn't found, so this installation can't rate. Use Export Answers…"


class RateFailed(Exception):
    """A run, or what it needs, failed: str() is W9's message, said to you as it is. fix:
    the claude command that puts it right ("auth login"), if one does."""

    def __init__(self, message, fix=None):
        super().__init__(message)
        self.fix = fix


# -- finding Claude Code (F) ---------------------------------------------------------------

def plugin_dir():
    """The app's own copy of the plugin (S4, D9): claude/notterizmus-tests beside the app's
    package, which is where it is in a source checkout and where the Debian package puts it
    (/usr/share/notterizmus/claude/). None when it isn't there."""
    p = Path(__file__).resolve().parent.parent / "claude" / PLUGIN
    return p if (p / ".claude-plugin" / "plugin.json").is_file() else None


def plugin_version(plugin):
    """The plugin's version, from its plugin.json."""
    return json.loads((Path(plugin) / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))["version"]


def checker(plugin):
    """The rater's ntest.py, by the exact path the run allows (W3)."""
    return Path(plugin) / "skills" / "notterizmus-test-rater" / "scripts" / "ntest.py"


def confined(env=None):
    """Whether the app runs where it can't start Claude Code (D11): a snap or a Flatpak."""
    env = os.environ if env is None else env
    return bool(env.get("SNAP") or env.get("FLATPAK_ID")) or Path("/.flatpak-info").exists()


def find_command(setting="claude", env=None):
    """The claude command (F1): the rules file's [rater] command, else claude on PATH, else
    ~/.local/bin/claude (which a desktop launcher's PATH may lack); None if there is none."""
    env = os.environ if env is None else env
    setting = (setting or "claude").strip()
    if "/" in setting:
        p = Path(os.path.expanduser(setting))
        return str(p) if p.is_file() and os.access(p, os.X_OK) else None
    found = shutil.which(setting, path=env.get("PATH", os.defpath))
    if found or setting != "claude":
        return found
    home = Path(env.get("HOME") or Path.home())
    local = home / ".local" / "bin" / "claude"
    return str(local) if local.is_file() and os.access(local, os.X_OK) else None


def parse_version(text):
    """(2, 1, 220) from `claude --version`'s "2.1.220 (Claude Code)"; None if it has none."""
    m = re.search(r"(\d+)\.(\d+)\.(\d+)", text or "")
    return tuple(int(g) for g in m.groups()) if m else None


def check_version(text):
    """The version as text (F5), or RateFailed when it is older than MIN_VERSION."""
    version = parse_version(text)
    if version is None:
        raise RateFailed(f"Claude Code didn't say its version: {_short(text) or 'nothing'}")
    if version < MIN_VERSION:
        need = ".".join(map(str, MIN_VERSION))
        raise RateFailed(f"Claude Code {'.'.join(map(str, version))} is too old to rate: {need} or newer is needed. "
                         "Run claude update in a terminal, then try again.", "update")
    return ".".join(map(str, version))


def signed_in(text):
    """The account's email from `claude auth status --json` (F4), or RateFailed when you
    aren't signed in. Nothing else in it is read."""
    try:
        status = json.loads(text)
    except ValueError:
        raise RateFailed(NOT_SIGNED_IN, LOGIN) from None
    if not isinstance(status, dict) or not status.get("loggedIn"):
        raise RateFailed(NOT_SIGNED_IN, LOGIN)
    email = status.get("email")
    return email if isinstance(email, str) and email else "your account"


# -- a terminal with the command typed (W9) ------------------------------------------------

# Each with what goes before the command it runs; the desktop's default terminal first.
_TERMINALS = (("xdg-terminal-exec",), ("ptyxis", "--"), ("kgx", "--"), ("gnome-terminal", "--"), ("konsole", "-e"),
              ("xfce4-terminal", "-x"), ("x-terminal-emulator", "-e"), ("xterm", "-e"))
# The line is put at bash's prompt to be edited, or run with Enter; then your own shell.
_TYPED = ('PATH="$PATH:$HOME/.local/bin"; echo "Press Enter to run this, then go back to Notterizmus."; '
          'read -e -r -p "$ " -i "$1" line && eval "$line"; exec "${SHELL:-bash}"')


def fix_line(fix, setting="claude"):
    """The command to type for a RateFailed's fix: claude, or the rules file's own path."""
    setting = (setting or "claude").strip()
    return f"{shlex.quote(os.path.expanduser(setting)) if '/' in setting else setting} {fix}"


def terminal_argv(line, which=shutil.which):
    """The command that opens a terminal with line typed at its prompt, not run; None
    without a terminal."""
    for name, *before in _TERMINALS:
        found = which(name)
        if found:
            return [found, *before, "bash", "-c", _TYPED, "notterizmus", line]
    return None


# -- a run (W) -----------------------------------------------------------------------------

def run_env(env=None):
    """The environment Claude Code runs in: the app's, but for what it needn't see."""
    env = os.environ if env is None else env
    out = {k: env[k] for k in _ENV if env.get(k)}
    home = env.get("HOME") or str(Path.home())
    local = os.path.join(home, ".local", "bin")
    path = out.get("PATH", os.defpath)
    if local not in path.split(os.pathsep):  # (where Claude Code's installer puts it: F1)
        out["PATH"] = f"{path}{os.pathsep}{local}"
    return out


def run_folder(env=None):
    """A new, empty folder for one run (W2): rate-<random>, mode 700, under
    $XDG_RUNTIME_DIR/notterizmus, else the cache folder."""
    env = os.environ if env is None else env
    runtime = env.get("XDG_RUNTIME_DIR")
    base = Path(runtime) / "notterizmus" if runtime and Path(runtime).is_dir() else cache_dir(env)
    base.mkdir(parents=True, exist_ok=True, mode=0o700)
    return Path(tempfile.mkdtemp(prefix="rate-", dir=base))  # (mode 700)


def remove_run_folder(folder):
    """B4: however the run ended."""
    shutil.rmtree(folder, ignore_errors=True)


def arguments(command, plugin, model=""):
    """The command line (W3), without the program that starts it in its own session."""
    plugin = str(Path(plugin).resolve())
    ntest = str(checker(plugin))
    args = [command, "-p", PROMPT.format(ntest=ntest),
            "--plugin-dir", plugin,
            "--tools", "Bash,Read,Write,Edit,Skill",
            "--allowedTools", f"Bash(python3 {ntest} *)", "Bash(date *)", "Read(./**)", f"Read(/{plugin}/**)",
            "Edit(./**)", f"Skill({RATER})",
            "--permission-mode", "dontAsk",
            "--strict-mcp-config",
            "--no-session-persistence",
            "--output-format", "stream-json", "--verbose"]
    if model:
        args += ["--model", model]
    return args


def in_own_session(args, env=None):
    """args started in a session of their own, so Cancel can stop the whole group (W5):
    through setsid, which execs in place (the child Gio.Subprocess forks isn't a group
    leader), so the pid stays the group's."""
    env = os.environ if env is None else env
    setsid = shutil.which("setsid", path=env.get("PATH", os.defpath)) or (
        "/usr/bin/setsid" if Path("/usr/bin/setsid").exists() else None)
    return [setsid, *args] if setsid else list(args)


@dataclass
class Stream:
    """What Claude Code's stream-json said: its init message, its result, and when a
    usage limit resets, if it says."""
    init: dict | None = None
    result: dict | None = None
    resets_at: datetime | None = None

    @property
    def text(self):
        """The result's text: Claude's last message."""
        return (self.result or {}).get("result") or ""

    @property
    def last_line(self):
        lines = [ln.strip() for ln in self.text.strip().splitlines() if ln.strip()]
        return lines[-1] if lines else ""


def read_stream(text):
    """A Stream from stream-json's lines. Lines that aren't JSON are passed over."""
    s = Stream()
    for line in (text or "").splitlines():
        try:
            m = json.loads(line)
        except ValueError:
            continue
        if not isinstance(m, dict):
            continue
        if m.get("type") == "system" and m.get("subtype") == "init":
            s.init = m
        elif m.get("type") == "result":
            s.result = m
        elif m.get("type") == "rate_limit_event":
            when = (m.get("rate_limit_info") or {}).get("resetsAt")
            if isinstance(when, (int, float)):
                s.resets_at = datetime.fromtimestamp(when, timezone.utc)
    return s


def summary(stream, status, seconds):
    """What the log gets of a run (W9): its exit status, duration, turns and the last
    message, never the answers or the results."""
    r = stream.result or {}
    return (f"exit status {status}, {seconds:.0f} s, {r.get('num_turns', '?')} turns, "
            f"{len(r.get('permission_denials') or [])} refused, last message: {_short(stream.last_line, 200)!r}")


def check_run(stream, status, version, plugin_version_, now=None):
    """Raises RateFailed with W9's message for a run that didn't rate; returns quietly for
    one that says RATED. A run has failed when its result has is_error, whatever its
    subtype says (the spike's finding 4)."""
    r = stream.result
    if r is None:
        why = _short(stream.text) or f"exit status {status}"
        raise RateFailed(f"Claude Code stopped without rating: {why}")
    text = stream.text
    if r.get("is_error"):
        if "Failed to authenticate" in text or r.get("api_error_status") == 401:
            raise RateFailed(EXPIRED, LOGIN)
        if r.get("api_error_status") == 429 or re.search(r"\b(usage|session|weekly) limit\b", text, re.I):
            raise RateFailed(limit_message(stream, now))
        raise RateFailed(f"Claude Code stopped without rating: {_short(stream.last_line) or 'no message'}")
    if not _loaded(stream.init, plugin_version_):
        raise RateFailed(f"Claude Code didn't load the app's rater skill ({PLUGIN} {plugin_version_}), so it "
                         "didn't rate.")
    last = stream.last_line
    if last.startswith("NOT RATED"):
        why = last.partition(":")[2].strip()
        raise RateFailed(f"Claude didn't rate the attempt: {why}" if why else "Claude didn't rate the attempt.")
    if status != 0:
        raise RateFailed(f"Claude Code stopped without rating (exit status {status}): {_short(last) or 'no message'}")


def limit_message(stream, now=None):
    """A usage limit reached (W9), with the time Claude Code gives."""
    m = re.search(r"resets\s+(.+?)\s*$", stream.text.strip())
    if m:
        return f"Your Claude usage limit is reached; it resets {m.group(1)}. Rate again then."
    if stream.resets_at is not None:
        at = stream.resets_at.astimezone()
        return f"Your Claude usage limit is reached; it resets at {at:%H:%M}. Rate again then."
    return "Your Claude usage limit is reached. Rate again once it resets."


def _loaded(init, version):
    """Whether the init message lists the app's plugin at its version (W3)."""
    if init is None:
        return False
    return any(isinstance(p, dict) and p.get("name") == PLUGIN and str(p.get("version")) == version
               for p in init.get("plugins") or [])


def source(version, model=""):
    """The results' source in their .json (B1): "Claude Code 2.1.220", and the model if set."""
    return f"Claude Code {version}" + (f", model {model}" if model else "")


def results_of(folder):
    """The bytes of the run's results.txt, or None when it wrote none."""
    try:
        return (Path(folder) / RESULTS).read_bytes()
    except FileNotFoundError:
        return None


def keep_failed(data, now=None, env=None):
    """Results that failed the checks (B3): kept as rate-failed-<stamp>.txt in the state
    folder, the last five only. Returns the file's path."""
    folder = state_dir(env)
    folder.mkdir(parents=True, exist_ok=True)
    now = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    path = folder / f"rate-failed-{now:%Y-%m-%dT%H-%M-%S}Z.txt"
    n = 1
    while path.exists():
        n += 1
        path = folder / f"rate-failed-{now:%Y-%m-%dT%H-%M-%S}Z-{n}.txt"
    path.write_bytes(data)
    for old in sorted(folder.glob("rate-failed-*.txt"))[:-KEEP_FAILED]:
        old.unlink(missing_ok=True)
    return path


# -- two ratings and their mean (S5) ---------------------------------------------------

STEP = Fraction(1, 20)  # 5% of a question's points


def combine(first, second):
    """One results document from two ratings of the same attempt (S5): each question gets
    the mean of its two scores, rounded down to a step of 5% of its points where it falls
    between two; its feedback is the lower score's, or the first's when they're equal; the
    summary and the rest are the first's. The total is added up again."""
    if [q.number for q in first.questions] != [q.number for q in second.questions]:
        raise RateFailed("The two ratings don't have the same questions, so they can't be put together.")
    questions = []
    for a, b in zip(first.questions, second.questions):
        points = Fraction(a.score.max)
        mean = (Fraction(a.score.got) + Fraction(b.score.got)) / 2
        step = points * STEP
        got = ct.round_half_away((mean / step).__floor__() * step, 2) if points else Decimal(0)
        lower = b if b.score.got < a.score.got else a
        feedback = lower.feedback
        if got == a.score.max:
            feedback = None  # full marks: no Feedback (the format's rule)
        elif not feedback:
            feedback = a.feedback or b.feedback
        questions.append(ct.ResultQuestion(a.number, ct.Score(got, a.score.max), feedback=feedback, extra=dict(a.extra)))
    out = ct.Results(title=first.title, test_id=first.test_id, attempt_id=first.attempt_id,
                     total_score=first.total_score, questions=questions, rated=first.rated, rater=first.rater,
                     summary=first.summary, extra=dict(first.extra))
    return ct.finalize(out)


@dataclass
class Rating:
    """A rating asked for: what is rated, and how it went so far."""
    key: str                 # the attempt's file: one run at a time, and its progress shown where it belongs
    answers: str             # the answers file's text
    times: int = 1           # 2 for practice (S5)
    done: list = field(default_factory=list)  # each finished rating's results (ct.Results)
    data: list = field(default_factory=list)  # and their bytes


def _short(text, n=160):
    text = " ".join((text or "").split())
    return text if len(text) <= n else text[:n - 1] + "…"
