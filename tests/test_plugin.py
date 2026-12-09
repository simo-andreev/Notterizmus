"""The Claude plugin with the custom tests' skills (R37, S1 and S2).

The plugin lives in claude/notterizmus-tests/. Each skill carries a copy of the format doc
(references/format.md) and of the format module (scripts/ntest.py); scripts/build-plugin.sh
makes the copies and zips each skill for the Claude app. These tests fail when a copy
differs from its source, so the skills never check files by an older rule."""
from __future__ import annotations

import ast
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLAUDE = ROOT / "claude"
PLUGIN = CLAUDE / "notterizmus-tests"
SKILLS = PLUGIN / "skills"
GENERATOR = SKILLS / "notterizmus-test-generator"
RATER = SKILLS / "notterizmus-test-rater"
COPIES = {"references/format.md": ROOT / "docs" / "formats" / "custom-tests.md",
          "scripts/ntest.py": ROOT / "notterizmus" / "custom_test_txt.py"}


def skills():
    return sorted(d for d in SKILLS.iterdir() if d.is_dir())


def front_matter(skill_md):
    text = skill_md.read_text(encoding="utf-8")
    m = re.match(r"---\n(.*?)\n---\n", text, re.S)
    if not m:
        return {}
    fields = {}
    for line in m.group(1).splitlines():
        name, _, value = line.partition(":")
        fields[name.strip()] = value.strip().strip('"')
    return fields


class PluginFilesTest(unittest.TestCase):
    def test_the_plugin_file(self):
        plugin = json.loads((PLUGIN / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
        self.assertEqual(plugin["name"], "notterizmus-tests")
        self.assertRegex(plugin["version"], r"^\d+\.\d+\.\d+$")
        self.assertTrue(plugin["description"])

    def test_the_marketplace_lists_the_plugin(self):
        market = json.loads((CLAUDE / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
        plugin = json.loads((PLUGIN / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
        self.assertTrue(market["name"])
        self.assertTrue(market["owner"]["name"])
        [entry] = market["plugins"]
        self.assertEqual(entry["name"], plugin["name"])
        self.assertEqual(entry["source"], "./notterizmus-tests")
        self.assertEqual(entry.get("version", plugin["version"]), plugin["version"])

    def test_the_generator_and_the_rater_are_there(self):
        self.assertEqual(skills(), [GENERATOR, RATER])

    def test_each_skill_md_has_its_name_and_a_description(self):
        for skill in skills():
            with self.subTest(skill.name):
                fields = front_matter(skill / "SKILL.md")
                self.assertEqual(fields.get("name"), skill.name)
                self.assertRegex(skill.name, r"^[a-z0-9-]{1,64}$")
                description = fields.get("description", "")
                self.assertTrue(description, "SKILL.md needs a description")
                self.assertLessEqual(len(description), 1024)
                self.assertNotRegex(description, "[<>]")

    def test_the_copies_are_their_sources(self):
        for skill in skills():
            for copy, source in COPIES.items():
                with self.subTest(skill=skill.name, copy=copy):
                    self.assertTrue((skill / copy).is_file(), f"{skill.name} has no {copy}: run scripts/build-plugin.sh")
                    self.assertEqual((skill / copy).read_bytes(), source.read_bytes(),
                                     f"{skill.name}/{copy} differs from {source.relative_to(ROOT)}: "
                                     "run scripts/build-plugin.sh")

    def test_skill_md_names_only_files_the_skill_has(self):
        for skill in skills():
            text = (skill / "SKILL.md").read_text(encoding="utf-8")
            for path in set(re.findall(r"\b((?:scripts|references)/[\w.-]+\.(?:py|md))", text)):
                with self.subTest(skill=skill.name, path=path):
                    self.assertTrue((skill / path).is_file())

    def test_each_skill_writes_the_plugin_version(self):
        version = json.loads((PLUGIN / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))["version"]
        self.assertIn(f"Generator: notterizmus-test-generator {version}",
                      (GENERATOR / "SKILL.md").read_text(encoding="utf-8"))
        self.assertIn(f"Rater: notterizmus-test-rater {version}", (RATER / "SKILL.md").read_text(encoding="utf-8"))

    def test_the_raters_eval_files_pass_the_checker(self):
        sys.path.insert(0, str(ROOT))
        from notterizmus import custom_test_txt as ct
        files = sorted((RATER / "evals" / "files").glob("*.txt"))
        self.assertEqual(len(files), 3)
        for f in files:
            with self.subTest(f.name):
                doc = ct.parse(f.read_bytes())
                self.assertEqual(doc.kind, "answers")
                stamp = doc.started.at.strftime("%Y-%m-%d %H%M")
                self.assertEqual(f.name, f"{doc.title} - answers {stamp}.txt")

    def test_the_scripts_use_only_the_standard_library(self):
        for script in sorted(SKILLS.glob("*/scripts/*.py")):
            tree = ast.parse(script.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                names = []
                if isinstance(node, ast.Import):
                    names = [a.name for a in node.names]
                elif isinstance(node, ast.ImportFrom):
                    self.assertEqual(node.level, 0, f"{script.name}: a relative import")
                    names = [node.module]
                for name in names:
                    with self.subTest(script=script.name, module=name):
                        self.assertIn(name.split(".")[0], sys.stdlib_module_names | {"__future__"})


class BuildPluginTest(unittest.TestCase):
    """scripts/build-plugin.sh, run on a copy of what it reads, so the repository's own files
    stay as they are."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        for path in ("scripts/build-plugin.sh", "docs/formats/custom-tests.md", "notterizmus/custom_test_txt.py"):
            (self.tmp / path).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / path, self.tmp / path)
        shutil.copytree(CLAUDE, self.tmp / "claude", ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))

    def test_it_makes_the_copies_and_a_zip_per_skill(self):
        skill = self.tmp / "claude" / "notterizmus-tests" / "skills" / GENERATOR.name
        for copy in COPIES:
            (skill / copy).write_text("stale\n", encoding="utf-8")
        (skill / "scripts" / "__pycache__").mkdir(exist_ok=True)
        (skill / "scripts" / "__pycache__" / "ntest.cpython-314.pyc").write_bytes(b"x")
        run = subprocess.run(["bash", str(self.tmp / "scripts" / "build-plugin.sh")], capture_output=True,
                             text=True, timeout=60)
        self.assertEqual(run.returncode, 0, run.stderr)
        for copy, source in COPIES.items():
            self.assertEqual((skill / copy).read_bytes(), source.read_bytes())
        with zipfile.ZipFile(self.tmp / "dist" / f"{GENERATOR.name}.zip") as z:
            names = z.namelist()
        self.assertTrue(all(n.startswith(GENERATOR.name + "/") for n in names), names)
        for path in ("SKILL.md", "references/format.md", "scripts/ntest.py", "scripts/notz_text.py"):
            self.assertIn(f"{GENERATOR.name}/{path}", names)
        self.assertFalse([n for n in names if "/evals/" in n or "__pycache__" in n or n.endswith(".pyc")], names)


if __name__ == "__main__":
    unittest.main()
