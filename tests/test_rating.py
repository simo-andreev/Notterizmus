"""Rate with Claude… without GTK (R38's F, W, B, S4, S5, N1): finding Claude Code, its
command, its run folder, what its stream-json says, W9's messages, B3's kept files and
S5's two ratings put together. The suites never run the real Claude Code: the streams
are the spike's recordings, sanitized (tests/fixtures/claude/)."""
from __future__ import annotations

import ast
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from notterizmus import custom_test_txt as ct, rating

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "tests" / "fixtures"
STREAMS = FIXTURES / "claude"
VERSION = rating.plugin_version(rating.plugin_dir())


def stream(name):
    return rating.read_stream((STREAMS / name).read_text(encoding="utf-8"))


def executable(path, text="#!/bin/sh\n"):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    path.chmod(path.stat().st_mode | stat.S_IXUSR)
    return path


class FindingClaudeCodeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_claude_on_path_then_in_local_bin(self):
        """F1: PATH first; ~/.local/bin, which a desktop launcher's PATH may lack, next."""
        on_path = executable(self.home / "bin" / "claude")
        local = executable(self.home / ".local" / "bin" / "claude")
        env = {"HOME": str(self.home), "PATH": str(self.home / "bin")}
        self.assertEqual(rating.find_command("claude", env), str(on_path))
        env["PATH"] = str(self.home / "nothing")
        self.assertEqual(rating.find_command("claude", env), str(local))
        local.unlink()
        self.assertIsNone(rating.find_command("claude", env))

    def test_the_rules_file_can_name_another_command(self):
        other = executable(self.home / "tools" / "claude-dev")
        env = {"HOME": str(self.home), "PATH": str(self.home / "tools")}
        self.assertEqual(rating.find_command("claude-dev", env), str(other))
        self.assertEqual(rating.find_command(str(other), env), str(other), "a full path")
        self.assertIsNone(rating.find_command(str(self.home / "missing"), env))
        self.assertIsNone(rating.find_command("claude-other", env), "a named command isn't looked for elsewhere")

    def test_not_offered_in_a_snap_or_a_flatpak(self):
        """D11."""
        self.assertTrue(rating.confined({"SNAP": "/snap/notterizmus/12"}))
        self.assertTrue(rating.confined({"FLATPAK_ID": "dev.simo.Notterizmus"}))
        self.assertEqual(rating.confined({}), Path("/.flatpak-info").exists())

    def test_versions(self):
        """F5: the oldest version with every option W3 uses."""
        self.assertEqual(rating.check_version("2.1.220 (Claude Code)\n"), "2.1.220")
        self.assertEqual(rating.check_version("3.0.1 (Claude Code)"), "3.0.1")
        with self.assertRaises(rating.RateFailed) as cm:
            rating.check_version("2.0.5 (Claude Code)")
        self.assertEqual(str(cm.exception), "Claude Code 2.0.5 is too old to rate: 2.1.220 or newer is needed. Run "
                                            "claude update in a terminal, then try again.")
        with self.assertRaises(rating.RateFailed):
            rating.check_version("command not found")

    def test_signed_in(self):
        """F4: only whether you are signed in, and the account's email."""
        self.assertEqual(rating.signed_in('{"loggedIn": true, "email": "you@example.com", "orgId": "x"}'),
                         "you@example.com")
        self.assertEqual(rating.signed_in('{"loggedIn": true}'), "your account")
        for text in ('{"loggedIn": false}', "", "not JSON", "[]"):
            with self.assertRaises(rating.RateFailed) as cm:
                rating.signed_in(text)
            self.assertEqual(str(cm.exception), rating.NOT_SIGNED_IN)

    def test_the_app_ships_its_own_plugin(self):
        """S4, D9: found beside the app's package, in a checkout as in the Debian package,
        whose checker is the app's own format module."""
        plugin = rating.plugin_dir()
        self.assertEqual(plugin, ROOT / "claude" / rating.PLUGIN)
        self.assertEqual(rating.checker(plugin).read_bytes(), (ROOT / "notterizmus" / "custom_test_txt.py").read_bytes())
        install = (ROOT / "debian" / "install").read_text(encoding="utf-8").splitlines()
        self.assertIn("notterizmus usr/share/notterizmus/", install)
        self.assertIn("claude/notterizmus-tests usr/share/notterizmus/claude/", install, "beside the app's package")


class RunTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_the_command(self):
        """W3, as the spike ran it."""
        plugin = rating.plugin_dir().resolve()
        ntest = plugin / "skills" / "notterizmus-test-rater" / "scripts" / "ntest.py"
        args = rating.arguments("/usr/bin/claude", plugin)
        self.assertEqual(args[:2], ["/usr/bin/claude", "-p"])
        self.assertIn(f"`python3 {ntest} check|template|finalize|score …`", args[2])
        self.assertEqual(args[3:], [
            "--plugin-dir", str(plugin), "--tools", "Bash,Read,Write,Edit,Skill",
            "--allowedTools", f"Bash(python3 {ntest} *)", "Bash(date *)", "Read(./**)", f"Read(/{plugin}/**)",
            "Edit(./**)", "Skill(notterizmus-tests:notterizmus-test-rater)",
            "--permission-mode", "dontAsk", "--strict-mcp-config", "--no-session-persistence",
            "--output-format", "stream-json", "--verbose"])
        self.assertEqual(rating.arguments("claude", plugin, "opus")[-2:], ["--model", "opus"], "[rater] model")
        started = rating.in_own_session(args, {"PATH": os.defpath})
        self.assertEqual(started[1:], args)
        self.assertTrue(started[0].endswith("setsid"), "in a session of its own, for Cancel (W5)")

    def test_what_claude_code_is_given_of_the_environment(self):
        """Never an API key (D10); ~/.local/bin on PATH (F1)."""
        env = rating.run_env({"HOME": "/home/you", "PATH": "/usr/bin:/bin", "LANG": "bg_BG.UTF-8",
                              "ANTHROPIC_API_KEY": "sk-not-for-claude-code", "DISPLAY": ":0",
                              "XDG_RUNTIME_DIR": "/run/user/1000"})
        self.assertEqual(env, {"HOME": "/home/you", "PATH": "/usr/bin:/bin:/home/you/.local/bin",
                               "LANG": "bg_BG.UTF-8", "XDG_RUNTIME_DIR": "/run/user/1000"})

    def test_the_run_folder(self):
        """W2: rate-<random>, mode 700, under $XDG_RUNTIME_DIR/notterizmus, else the cache."""
        runtime = self.dir / "run"
        runtime.mkdir()
        folder = rating.run_folder({"XDG_RUNTIME_DIR": str(runtime), "HOME": str(self.dir)})
        self.assertEqual(folder.parent, runtime / "notterizmus")
        self.assertTrue(folder.name.startswith("rate-"))
        self.assertEqual(stat.S_IMODE(folder.stat().st_mode), 0o700)
        self.assertEqual(list(folder.iterdir()), [], "empty: nothing of the notes folder")
        other = rating.run_folder({"HOME": str(self.dir), "XDG_CACHE_HOME": str(self.dir / "cache")})
        self.assertEqual(other.parent, self.dir / "cache" / "notterizmus")
        rating.remove_run_folder(folder)
        self.assertFalse(folder.exists(), "B4")

    def test_a_run_that_rated(self):
        s = stream("rated.jsonl")
        self.assertEqual(s.init["plugins"][0]["version"], "0.3.0")
        self.assertEqual(s.last_line, "RATED")
        plugin = s.init["plugins"][0]["version"]
        rating.check_run(s, 0, "2.1.220", plugin)  # (no error)
        self.assertIn("1 refused", rating.summary(s, 0, 81.2))
        self.assertNotIn("Token", rating.summary(s, 0, 81.2), "the log never gets the answers")

    def test_the_plugin_must_be_the_apps(self):
        """W3: the init message lists the plugin at the app's version."""
        with self.assertRaises(rating.RateFailed) as cm:
            rating.check_run(stream("rated.jsonl"), 0, "2.1.220", "9.9.9")
        self.assertIn("didn't load the app's rater skill (notterizmus-tests 9.9.9)", str(cm.exception))

    def test_w9s_messages(self):
        """W9: a failed run is one whose result has is_error, whatever its subtype says."""
        def why(s, status=1):
            with self.assertRaises(rating.RateFailed) as cm:
                rating.check_run(s, status, "2.1.220", "0.3.0")
            return str(cm.exception)

        limit = stream("usage-limit.jsonl")
        self.assertEqual(limit.result["subtype"], "success", "the recording's trap")
        self.assertEqual(why(limit), "Your Claude usage limit is reached; it resets 4:50am (Europe/Sofia). Rate again then.")
        self.assertEqual(limit.resets_at, datetime.fromtimestamp(1797648600, timezone.utc))
        limit.result["result"] = "Limit reached"
        self.assertTrue(why(limit).startswith("Your Claude usage limit is reached; it resets at "), "from resetsAt")
        self.assertEqual(why(stream("expired.jsonl")), rating.EXPIRED)
        self.assertEqual(why(rating.read_stream("")), "Claude Code stopped without rating: exit status 1")
        self.assertEqual(why(rating.read_stream('not JSON\n{"type": "result", "is_error": true, "result": "API Error: '
                                                '500 Internal server error"}')),
                         "Claude Code stopped without rating: API Error: 500 Internal server error")
        refused = stream("rated.jsonl")
        refused.result["result"] = "The file has no open question.\n\nNOT RATED: no open question to rate"
        self.assertEqual(why(refused, 0), "Claude didn't rate the attempt: no open question to rate")

    def test_failed_results_are_kept_the_last_five(self):
        """B3."""
        env = {"HOME": str(self.dir), "XDG_STATE_HOME": str(self.dir / "state")}
        for i in range(7):
            when = datetime(2026, 12, 19, 10, 0, i, tzinfo=timezone.utc)
            kept = rating.keep_failed(f"results {i}".encode(), when, env)
        self.assertEqual(kept.name, "rate-failed-2026-12-19T10-00-06Z.txt")
        names = sorted(p.name for p in (self.dir / "state" / "notterizmus").iterdir())
        self.assertEqual(names, [f"rate-failed-2026-12-19T10-00-0{i}Z.txt" for i in range(2, 7)])


class TwoRatingsTest(unittest.TestCase):
    """S5: a practice attempt is rated twice and the mean kept (phase 3's finding)."""

    def results(self, scores, feedback):
        text = (FIXTURES / "practice_design_a_rate_limiter_results.txt").read_text(encoding="utf-8")
        doc = ct.parse(text)
        for q, got, fb in zip(doc.questions, scores, feedback):
            q.score = ct.Score(Decimal(got), q.score.max)
            q.feedback = fb
        doc.summary = f"Summary {feedback[0]}"
        return ct.finalize(doc)

    def test_means_rounded_down_feedback_of_the_lower(self):
        first = self.results(["0.85", "0.7", "0.4", "1"], ["a1", "a2", "a3", None])
        second = self.results(["0.9", "0.6", "0.4", "0.95"], ["b1", "b2", "b3", "b4"])
        both = rating.combine(first, second)
        q = both.questions
        self.assertEqual([str(x.score.got) for x in q[:4]], ["0.85", "0.65", "0.40", "0.95"],
                         "0.875 and 0.975 are rounded down; equal scores stay")
        self.assertEqual([x.feedback for x in q[:4]], ["a1", "b2", "a3", "b4"],
                         "the lower score's, the first's when equal")
        self.assertEqual(both.summary, "Summary a1", "the first rating's")
        self.assertEqual(str(both.total_score), "2.85 / 19 (15.0%)")
        self.assertEqual(rating.combine(first, first).questions[3].feedback, None, "full marks: no feedback")
        ct.parse(ct.write(both))  # (a results file the app reads)

    def test_ratings_of_different_questions_are_refused(self):
        first = self.results(["1"], ["a"])
        second = self.results(["1"], ["b"])
        second.questions = second.questions[:-1]
        with self.assertRaises(rating.RateFailed):
            rating.combine(first, second)


class NoNetworkTest(unittest.TestCase):
    """N1: the app never opens a network connection itself (R37's D10, R38's D7)."""

    NETWORK = ("socket", "ssl", "http.client", "urllib.request", "http", "ftplib", "smtplib", "asyncio")

    def test_no_module_of_the_app_imports_one(self):
        for path in sorted((ROOT / "notterizmus").rglob("*.py")):
            tree = ast.parse(path.read_text(encoding="utf-8"), str(path))
            for node in ast.walk(tree):
                names = [a.name for a in node.names] if isinstance(node, ast.Import) else \
                    [node.module or ""] if isinstance(node, ast.ImportFrom) and not node.level else []
                for name in names:
                    self.assertFalse(any(name == n or name.startswith(n + ".") for n in self.NETWORK),
                                     f"{path.relative_to(ROOT)} imports {name}")

    def test_nor_do_the_gtk_free_modules_bring_one_in(self):
        code = ("import sys, importlib, pkgutil, notterizmus\n"
                "for m in pkgutil.iter_modules(notterizmus.__path__):\n"
                "    if not m.ispkg and m.name != '__main__': importlib.import_module('notterizmus.' + m.name)\n"
                "print(sorted(n for n in ('socket', 'ssl', 'http.client', 'urllib.request') if n in sys.modules))\n")
        out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, cwd=ROOT, check=True)
        self.assertEqual(out.stdout.strip(), "[]")


class TerminalTest(unittest.TestCase):
    """Open Terminal: the command that puts a failure right, typed for you but not run."""

    def test_only_the_failures_a_command_puts_right_name_one(self):
        with self.assertRaises(rating.RateFailed) as cm:
            rating.signed_in('{"loggedIn": false}')
        self.assertEqual(cm.exception.fix, "auth login")
        self.assertIn("claude auth login", str(cm.exception))
        with self.assertRaises(rating.RateFailed) as cm:
            rating.check_version("2.0.5 (Claude Code)")
        self.assertEqual(cm.exception.fix, "update")
        self.assertIsNone(rating.RateFailed("something else").fix)

    def test_the_line_names_claude_or_the_quoted_path_the_rules_file_gives(self):
        self.assertEqual(rating.fix_line("auth login", "claude"), "claude auth login")
        self.assertEqual(rating.fix_line("auth login", ""), "claude auth login")
        self.assertEqual(rating.fix_line("update", "/opt/my tools/claude"), "'/opt/my tools/claude' update")

    def test_the_default_terminal_comes_first_and_none_is_said(self):
        def which(*there):
            return lambda name: f"/usr/bin/{name}" if name in there else None
        argv = rating.terminal_argv("claude update", which("xdg-terminal-exec", "ptyxis"))
        self.assertEqual(argv[:3], ["/usr/bin/xdg-terminal-exec", "bash", "-c"])
        self.assertEqual(argv[-1], "claude update")
        self.assertEqual(rating.terminal_argv("x", which("gnome-terminal"))[:3],
                         ["/usr/bin/gnome-terminal", "--", "bash"])
        self.assertIsNone(rating.terminal_argv("x", which()))

    def test_the_command_waits_at_the_prompt_for_enter(self):
        """In a real pseudo-terminal: typed, not run, until Enter."""
        import pty
        import select
        import time
        argv = rating.terminal_argv("echo ran-$((40+2))", lambda name: name)
        argv = argv[argv.index("bash"):]
        pid, fd = pty.fork()
        if pid == 0:
            os.environ.update(SHELL="/bin/true", TERM="dumb")
            os.execvp(argv[0], argv)
        out = b""

        def read(until, timeout):
            nonlocal out
            end = time.monotonic() + timeout
            while until not in out and time.monotonic() < end:
                if select.select([fd], [], [], 0.1)[0]:
                    try:
                        out += os.read(fd, 4096)
                    except OSError:  # it ended
                        break
        try:
            read(b"echo ran-$((40+2))", 10)
            self.assertIn(b"echo ran-$((40+2))", out)
            read(b"ran-42", 0.5)
            self.assertNotIn(b"ran-42", out, "nothing runs by itself")
            os.write(fd, b"\n")
            read(b"ran-42", 10)
            self.assertIn(b"ran-42", out)
        finally:
            os.close(fd)
            os.waitpid(pid, 0)


if __name__ == "__main__":
    unittest.main()
