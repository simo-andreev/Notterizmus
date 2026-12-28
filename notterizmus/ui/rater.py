"""Rate with Claude… in the app (R38's W, B): one run at a time, owned by the app rather
than by a window (D12), so closing Tests and Assessments doesn't stop it. rating.py
does the GTK-free parts; this starts Claude Code with Gio.Subprocess and reads its
output asynchronously, so the main loop never waits on it (N2).

A window that shows runs adds itself with listen(): it is told when a run starts, each
second while it goes, and how it ended. With none listening, the main window's toast
says how it ended."""
from __future__ import annotations

import logging
import os
import signal
import subprocess
import time
import weakref
from dataclasses import dataclass, field

from gi.repository import Gio, GLib

from .. import rating
from .helpers import WORKER

log = logging.getLogger(__name__)


@dataclass
class Job:
    """A rating asked for (W1's OK given)."""
    key: str                  # the attempt's file, as text: which attempt is being rated
    kind: str                 # "practice" or "test"
    title: str                # what is rated, for the log and the toast
    answers: str              # the answers file's text (W2)
    store: object             # store(data, source) on WORKER: K2's checks and storing; returns what was stored
    times: int = 1            # 2 for practice (S5)
    command: str = ""
    version: str = ""
    model: str = ""
    timeout: int = rating.TIMEOUT_MINUTES * 60
    again: object = None      # what asks for it again after it failed (AssessmentsWindow.rate_again)
    done: list = field(default_factory=list)  # each finished rating's bytes


class Rater:
    """The one run (W7)."""

    def __init__(self):
        self.job = None
        self.rating = 0          # which of job.times is going (W4: "1 of 2")
        self.started = None      # time.monotonic() when the job started
        self._proc = None
        self._folder = None
        self._cancel = None      # Gio.Cancellable of the communicate call
        self._stopping = None    # "cancel", "timeout" or "quit" once asked to stop
        self._sources = []
        self._listeners = []     # weak references

    # -- who is told -------------------------------------------------------------------

    def listen(self, listener):
        """listener.rating_event(event, job, detail): "started", "tick", "rated" (detail:
        what store() returned), "failed" (detail: (message, kept file or None,
        the claude command that puts it right or None)),
        "cancelled"."""
        self._listeners = [r for r in self._listeners if r() is not None and r() is not listener]
        self._listeners.append(weakref.ref(listener))

    def unlisten(self, listener):
        self._listeners = [r for r in self._listeners if r() is not None and r() is not listener]

    def _tell(self, event, job, detail=None):
        told = False
        for ref in list(self._listeners):
            listener = ref()
            if listener is not None:
                listener.rating_event(event, job, detail)
                told = True
        if not told and event in ("rated", "failed"):
            self._toast_elsewhere(event, job, detail)

    def _toast_elsewhere(self, event, job, detail):
        app = Gio.Application.get_default()
        win = getattr(app, "win", None)
        if win is None:
            return
        if event == "rated":
            win.toast(f"Rated “{job.title}”: open it in Tests and Assessments to see the results")
        else:
            win.toast(f"“{job.title}” wasn't rated: {detail[0]}", "Try Again",
                      lambda: win.assessments_window().rate_again(job))

    # -- state -------------------------------------------------------------------------

    @property
    def running(self):
        return self.job is not None

    def is_rating(self, key):
        return self.job is not None and self.job.key == str(key)

    def progress(self):
        """'Rating with Claude… 1:12' (W4), or with two ratings, which one."""
        if self.job is None:
            return ""
        seconds = int(time.monotonic() - self.started)
        which = f" {self.rating} of {self.job.times}" if self.job.times > 1 else ""
        return f"Rating with Claude{which}… {seconds // 60}:{seconds % 60:02d}"

    # -- before a run: what W1 needs -------------------------------------------------

    @staticmethod
    def prepare(setting):
        """(command, version, email) for W1, or RateFailed (F1, F3–F5). Runs on WORKER:
        it starts `claude --version` and `claude auth status --json`."""
        if rating.plugin_dir() is None:
            raise rating.RateFailed(rating.NO_PLUGIN)
        command = rating.find_command(setting)
        if command is None:
            raise rating.RateFailed(rating.NOT_INSTALLED)
        env = rating.run_env()
        try:
            out = subprocess.run([command, "--version"], capture_output=True, text=True, timeout=30, env=env,
                                 stdin=subprocess.DEVNULL)
            version = rating.check_version(out.stdout or out.stderr)
            status = subprocess.run([command, "auth", "status", "--json"], capture_output=True, text=True,
                                    timeout=30, env=env, stdin=subprocess.DEVNULL)
        except (OSError, subprocess.SubprocessError) as e:
            raise rating.RateFailed(f"Claude Code couldn't be started: {getattr(e, 'strerror', None) or e}") from e
        log.info("Claude Code %s at %s", version, command)
        return command, version, rating.signed_in(status.stdout)

    # -- the run -----------------------------------------------------------------------

    def start(self, job):
        """Rate job: job.times runs of Claude Code, one after the other."""
        if self.job is not None:
            raise rating.RateFailed("Another attempt is being rated")
        self.job, self.rating, self.started, self._stopping = job, 0, time.monotonic(), None
        self._sources = [GLib.timeout_add_seconds(1, self._tick),
                         GLib.timeout_add(int(job.timeout * job.times * 1000), self._timed_out)]
        self._tell("started", job)
        self._next()

    def _next(self):
        job = self.job
        self.rating += 1
        WORKER.run(lambda text=job.answers: _new_folder(text), done=lambda folder: self._spawn(job, folder),
                   failed=lambda e: self._failed(job, f"The run folder couldn't be made: "
                                                      f"{getattr(e, 'strerror', None) or e}"))

    def _spawn(self, job, folder):
        if job is not self.job:  # stopped meanwhile
            rating.remove_run_folder(folder)
            return
        self._folder = folder
        if self._stopping:
            self._ended(job)
            return
        plugin = rating.plugin_dir()
        argv = rating.in_own_session(rating.arguments(job.command, plugin, job.model))
        launcher = Gio.SubprocessLauncher.new(Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_PIPE)
        launcher.set_cwd(str(folder))
        launcher.set_environ([f"{k}={v}" for k, v in rating.run_env().items()])
        launcher.set_stdin_file_path(os.devnull)  # (else Claude Code waits 3 s for input)
        try:
            self._proc = launcher.spawnv(argv)
        except GLib.Error as e:
            self._failed(job, f"Claude Code couldn't be started: {e.message}")
            return
        self._cancel = Gio.Cancellable()
        self._run_started = time.monotonic()
        self._proc.communicate_utf8_async(None, self._cancel, self._communicated, job)

    def _communicated(self, proc, result, job):
        try:
            _ok, out, err = proc.communicate_utf8_finish(result)
        except GLib.Error as e:
            out, err = "", e.message
        if job is not self.job:
            return
        self._proc = self._cancel = None
        if self._stopping:
            self._ended(job)
            return
        status = proc.get_exit_status() if proc.get_if_exited() else -1
        stream = rating.read_stream(out)
        log.info("rating %s of %s, %s: %s", self.rating, job.times, job.title,
                 rating.summary(stream, status, time.monotonic() - self._run_started))
        if err and err.strip():
            log.debug("Claude Code's errors: %s", err.strip()[-2000:])
        try:
            rating.check_run(stream, status, job.version, rating.plugin_version(rating.plugin_dir()))
            data = rating.results_of(self._folder)
            if data is None:
                raise rating.RateFailed(f"Claude Code stopped without rating: {stream.last_line or 'no results'}")
        except rating.RateFailed as e:
            self._failed(job, str(e), fix=e.fix)
            return
        finally:
            rating.remove_run_folder(self._folder)  # (B4)
            self._folder = None
        job.done.append(data)
        if len(job.done) < job.times:
            self._next()
            return
        source = rating.source(job.version, job.model)
        WORKER.run(lambda: _combined_and_stored(job, source), done=lambda stored: self._rated(job, stored),
                   failed=lambda e: self._store_failed(job, e))

    def _rated(self, job, stored):
        if job is not self.job:
            return
        self._clear()
        self._tell("rated", job, stored)

    def _store_failed(self, job, error):
        if job is not self.job:
            return
        kept = getattr(error, "kept", None)
        why = str(error) if isinstance(error, rating.RateFailed) else (
            f"The results don't fit the attempt: {getattr(error, 'strerror', None) or error}")
        self._failed(job, why, kept)

    def _failed(self, job, message, kept=None, fix=None):
        if job is not self.job:
            return
        log.warning("rating %s failed: %s", job.title, message)
        self._stop_process()
        self._clear()
        self._tell("failed", job, (message, kept, fix))

    # -- stopping (W5, W6, W8) ---------------------------------------------------------

    def cancel(self, why="cancel"):
        """Cancel (W5), the timeout (W6) or quitting (W8): stop the process group, store
        nothing."""
        job = self.job
        if job is None or self._stopping:
            return
        self._stopping = why
        if self._proc is None:  # between two ratings, or not started yet: _spawn ends it
            return
        self._stop_process()

    def _stop_process(self):
        proc = self._proc
        if proc is None:
            return
        _signal(proc, signal.SIGTERM)
        GLib.timeout_add_seconds(rating.STOP_GRACE, lambda: _signal(proc, signal.SIGKILL) and False)

    def stop_now(self):
        """The app is quitting without asking (a logout, a signal): stop the process now."""
        if self._proc is not None:
            _signal(self._proc, signal.SIGTERM)
        if self._folder is not None:
            rating.remove_run_folder(self._folder)

    def _timed_out(self):
        job = self.job
        if job is not None:
            self.cancel("timeout")
        return GLib.SOURCE_REMOVE

    def _ended(self, job):
        """A stopped run's process is gone."""
        why = self._stopping
        if self._folder is not None:
            rating.remove_run_folder(self._folder)
            self._folder = None
        self._clear()
        if why == "timeout":
            minutes = rating.ct.format_number(rating.ct.round_half_away(job.timeout * job.times / 60, 1))
            self._tell("failed", job, (f"Claude Code didn't finish rating in {minutes} minute"
                                       f"{'s' if minutes != '1' else ''}", None, None))
        else:
            self._tell("cancelled", job)

    def _tick(self):
        if self.job is None:
            return GLib.SOURCE_REMOVE
        self._tell("tick", self.job)
        return GLib.SOURCE_CONTINUE

    def _clear(self):
        for src in self._sources:
            if GLib.MainContext.default().find_source_by_id(src) is not None:  # (not run out)
                GLib.source_remove(src)
        self._sources = []
        self.job, self._proc, self._cancel, self._stopping = None, None, None, None


def _signal(proc, signum):
    """signum to the run's process group (it is started in a session of its own), else
    to the process. False: nothing more to do."""
    if proc.get_identifier() is None:  # (it has exited)
        return False
    try:
        os.killpg(int(proc.get_identifier()), signum)
    except (OSError, ValueError):
        proc.send_signal(signum)
    return False


def _new_folder(text):
    """W2: the run folder, with the answers file in it."""
    folder = rating.run_folder()
    (folder / rating.ANSWERS).write_text(text, encoding="utf-8")
    return folder


def _combined_and_stored(job, source):
    """The results to store: the one rating, or two put together (S5); stored by the
    job, which checks them as Import does (B1, D13). Results that fail the checks are kept
    in the state folder (B3), and the error says where."""
    from .. import custom_test_txt as ct
    data = job.done[-1]
    try:
        if len(job.done) > 1:
            data = ct.write(rating.combine(*(ct.parse(d) for d in job.done[:2]))).encode("utf-8")
        return job.store(data, source)
    except rating.RateFailed:
        raise
    except (ct.TestFileError, ValueError, OSError) as e:
        error = rating.RateFailed(f"The results don't fit the attempt: {getattr(e, 'strerror', None) or e}")
        try:
            error.kept = rating.keep_failed(data)
        except OSError as kept_error:
            log.warning("couldn't keep the failed results: %s", kept_error)
            error.kept = None
        raise error from e


RATER = Rater()  # the app's one run (D12)
