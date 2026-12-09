#!/usr/bin/env bash
# Build the Claude plugin with the custom tests' skills (R37, S2).
#   scripts/build-plugin.sh   copy the format doc and the format module into each skill,
#                             then zip each skill into dist/<skill>.zip for the Claude app
# The copies are committed, so the plugin also works straight from claude/ in Claude Code:
#   /plugin marketplace add ./claude
# tests/test_plugin.py fails while a copy differs from its source.
set -euo pipefail
ROOT="$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)"
SKILLS="$ROOT/claude/notterizmus-tests/skills"
DIST="$ROOT/dist"

mkdir -p "$DIST"
for skill in "$SKILLS"/*/; do
    skill="${skill%/}"
    name="$(basename "$skill")"
    mkdir -p "$skill/references" "$skill/scripts"
    cp "$ROOT/docs/formats/custom-tests.md" "$skill/references/format.md"
    cp "$ROOT/notterizmus/custom_test_txt.py" "$skill/scripts/ntest.py"
    # The skill's folder at the top of the zip, as the Claude app wants it, without its
    # evals and without Python's caches.
    python3 - "$SKILLS" "$name" "$DIST/$name.zip" <<'EOF'
import os
import sys
import zipfile

skills, name, target = sys.argv[1:]
with zipfile.ZipFile(target + ".part", "w", zipfile.ZIP_DEFLATED) as z:
    for folder, dirs, files in os.walk(os.path.join(skills, name)):
        rel = os.path.relpath(folder, skills)
        dirs[:] = sorted(d for d in dirs if d != "__pycache__" and not (rel == name and d == "evals"))
        for f in sorted(files):
            if not f.endswith(".pyc"):
                z.write(os.path.join(folder, f), os.path.join(rel, f))
os.replace(target + ".part", target)
EOF
    echo "dist/$name.zip"
done
