"""What the window remembers between runs: state.json in the state folder (no GTK).

It was in the config folder until RV12 (PLAN.md): that file is read while the state
folder has none, so nothing is forgotten on the move, and left as it is for an older
version. Once a save has written the new file, only that is read.

A file that can't be read, or isn't a JSON object, counts as empty, and a setting of the
wrong kind is left out, so that the window's default applies: a broken file used to stop
the app from starting (CR22 in CODE_REVIEW.md). Saving replaces the file in one step."""
from __future__ import annotations

import json
from pathlib import Path

from .files import atomic_write
from .paths import config_dir, state_dir

KINDS = {"last_file": str, "last_book": str, "spell_lang": str, "spell": bool, "sidebar": bool,
         "sidebar_width": int, "zoom": int, "window_width": int, "window_height": int, "maximized": bool,
         "line_numbers": bool, "page_breaks": bool}
SHOWN_BY_DEFAULT = ("line_numbers", "page_breaks")  # R36: both on until turned off

DEFAULT_WIDTH, DEFAULT_HEIGHT = 1100, 800  # the window's size until one is remembered
MIN_SIZE = 360  # px: a remembered width or height below this isn't used (RV9)


def path():
    return state_dir() / "state.json"


def old_path():
    """Where state.json was before RV12."""
    return config_dir() / "state.json"


def _fits(key, value):
    kind = KINDS.get(key)
    if kind is None:
        return True  # a setting from a newer version: kept as it is
    if kind is int:
        return isinstance(value, int) and not isinstance(value, bool)
    return isinstance(value, kind)


def load(file=None):
    if file is None:
        file = path()
        if not file.exists() and old_path().exists():
            file = old_path()  # not saved since the move (RV12)
    try:
        data = json.loads(Path(file).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    return {k: v for k, v in data.items() if _fits(k, v)}


def shown(settings, key):
    """Whether the line numbers or the page breaks (key) are shown: on unless turned off."""
    return settings.get(key, key in SHOWN_BY_DEFAULT) is True


def window_size(settings):
    """(width, height, maximized) to open the window with: as it was when it was closed
    (RV9 in PLAN.md), each side at its default if none was remembered or it's too small."""
    def side(key, default):
        value = settings.get(key)
        return value if isinstance(value, int) and not isinstance(value, bool) and value >= MIN_SIZE else default
    return (side("window_width", DEFAULT_WIDTH), side("window_height", DEFAULT_HEIGHT),
            settings.get("maximized") is True)


def save(settings, file=None):
    with atomic_write(file or path()) as f:
        json.dump(settings, f, ensure_ascii=False, indent=1)
