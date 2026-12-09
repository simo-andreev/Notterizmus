#!/usr/bin/env python3
"""Turn Notterizmus chapter files (.notz) into plain-text outlines.

    python3 notz_text.py CHAPTER.notz...    each chapter as an outline
    python3 notz_text.py --list [FOLDER]    the books and chapters in a notes folder
                                            (default: Notterizmus in the Documents folder)

The outline numbers the numbered items as the app does by default (Ⅰ), Ⅰ.1), Ⅰ.1.a),
Ⅰ.1.a.ⅰ)), gives each bullet its marker (• + - ! ?), writes tables row by row and the text
of drawings, and indents each level by four spaces. Blocks of a kind from a newer version
of the app are left out. Bold and italic are not marked.

It only reads chapters; it never writes one. Part of the notterizmus-test-generator skill
(Notterizmus's R37, S3): standard library only, so it runs wherever the skill does. Exit
status: 0, or 1 when a file can't be read or isn't a chapter (the others are still
printed), or 2 for bad arguments.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

INDENT = " " * 4
RULE = "=" * 60
MARKERS = {"dot": "•", "plus": "+", "minus": "-", "important": "!", "question": "?"}
DEFAULT_MARKER = "•"  # for a marker this script doesn't know (one added in the rules file)
NOT_A_CHAPTER = "this isn't a Notterizmus chapter file"

_ROMAN_UPPER = "ⅠⅡⅢⅣⅤⅥⅦⅧⅨⅩⅪⅫ"
_ROMAN_LOWER = "ⅰⅱⅲⅳⅴⅵⅶⅷⅸⅹⅺⅻ"
_ROMAN_PARTS = [(1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"), (90, "XC"),
                (50, "L"), (40, "XL"), (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")]


class NotAChapter(ValueError):
    pass


# --- numbering, as rules.py's defaults: Ⅰ, 1, a, ⅰ, and ⅰ again for deeper levels ---

def _roman(n, singles, letters):
    if 1 <= n <= 12:
        return singles[n - 1]
    units, rest, tens = n % 10, n - n % 10, ""
    for value, roman in _ROMAN_PARTS:
        while rest >= value:
            tens += roman
            rest -= value
    return "".join(letters[c] for c in tens) + (singles[units - 1] if units else "")


def _alpha(n):
    s = ""
    while n > 0:
        n, r = divmod(n - 1, 26)
        s = chr(ord("a") + r) + s
    return s


_LEVELS = (lambda n: _roman(n, _ROMAN_UPPER, dict(zip("IVXLCDM", "ⅠⅤⅩⅬⅭⅮⅯ"))),
           str,
           _alpha,
           lambda n: _roman(n, _ROMAN_LOWER, dict(zip("IVXLCDM", "ⅰⅴⅹⅼⅽⅾⅿ"))))


def label(numbers):
    """A numbered item's label from its place at each level: [1, 1, 1] -> "Ⅰ.1.a)"."""
    return ".".join(_LEVELS[min(i, len(_LEVELS) - 1)](n) for i, n in enumerate(numbers)) + ")"


# --- reading -------------------------------------------------------------------------

def load(path):
    """The chapter's JSON. Raises OSError when the file can't be read, NotAChapter when it
    isn't a chapter."""
    with open(path, encoding="utf-8-sig") as f:
        text = f.read()
    try:
        data = json.loads(text)
    except ValueError as e:
        raise NotAChapter(NOT_A_CHAPTER) from e
    fmt = data.get("format", "notterizmus/1") if isinstance(data, dict) else None
    if not isinstance(fmt, str) or not fmt.startswith("notterizmus/") \
            or not isinstance(data.get("content") or [], list):
        raise NotAChapter(NOT_A_CHAPTER)
    return data


def _text(value):
    return value.strip() if isinstance(value, str) else ""


def _runs_text(runs):
    if not isinstance(runs, list):
        return ""
    return "".join(r["t"] for r in runs if isinstance(r, dict) and isinstance(r.get("t"), str))


def _children(node):
    kids = node.get("children")
    return [k for k in kids if isinstance(k, dict)] if isinstance(kids, list) else []


# --- the outline ---------------------------------------------------------------------

def title_line(data):
    chapter = data.get("chapter") if isinstance(data.get("chapter"), dict) else {}
    book, title, number = _text(data.get("book")), _text(chapter.get("title")), chapter.get("number")
    has_number = isinstance(number, int) and not isinstance(number, bool)
    name = f"chapter {number}" if has_number else ""
    if title:
        name = f"{name}: {title}" if name else title
    if book:
        return f"{book}, {name}" if has_number else f"{book}: {name}" if name else book
    return (name[:1].upper() + name[1:]) if name else "Chapter"


def outline(data):
    """The chapter as an outline: its title underlined, its language, then its notes."""
    head = [title_line(data), RULE]
    lang = _text(data.get("lang"))
    if lang:
        head.append(f"Language: {lang}")
    body = []
    count = 0
    for node in data.get("content") or []:
        if not isinstance(node, dict):
            continue
        if node.get("kind") == "heading":
            count += 1
            if body:
                body.append("")
            _heading(node, [count], 0, body)
        else:
            _leaf(node, 0, body)
    return "\n".join(head + [""] + (body or ["(no notes)"])) + "\n"


def _item(depth, lead, text, out):
    """One line of the outline, and its text's further lines lined up under the first."""
    lines = text.split("\n")
    out.append((INDENT * depth + lead + lines[0]).rstrip())
    out.extend((INDENT * depth + " " * len(lead) + line).rstrip() for line in lines[1:])


def _heading(node, numbers, depth, out):
    text = _runs_text(node.get("runs"))
    _item(depth, label(numbers) + (" " if text else ""), text, out)
    count = 0
    for child in _children(node):
        if child.get("kind") == "heading":
            count += 1
            _heading(child, numbers + [count], depth + 1, out)
        else:
            _leaf(child, depth + 1, out)


def _leaf(node, depth, out):
    kind = node.get("kind")
    if kind == "bullet":
        text = _runs_text(node.get("runs"))
        kids = _children(node)
        if not text.strip() and not kids:
            return  # an empty bullet says nothing
        marker = MARKERS.get(node.get("marker") or "dot", DEFAULT_MARKER)
        _item(depth, marker + " ", text, out)
        for child in kids:
            _leaf(child, depth + 1, out)
    elif kind == "table":
        _table(node.get("data"), depth, out)
    elif kind == "drawing":
        _drawing(node.get("data"), depth, out)
    elif kind == "heading":  # not where the app puts one, but its text is still notes
        _item(depth, "", _runs_text(node.get("runs")), out)
    # any other kind comes from a newer version: left out, with what is inside it


def _cell(cell):
    return " ".join(_runs_text(cell).split()).replace("|", "\\|")


def _table(data, depth, out):
    data = data if isinstance(data, dict) else {}
    rows = [r for r in data.get("rows") or [] if isinstance(r, list)] if isinstance(data.get("rows"), list) else []
    if not rows:
        out.append(INDENT * depth + "Table, empty")
        return
    out.append(INDENT * depth + "Table:")
    width = max(len(r) for r in rows)
    for i, row in enumerate(rows):
        cells = [_cell(c) for c in row] + [""] * (width - len(row))
        out.append((INDENT * (depth + 1) + "| " + " | ".join(cells) + " |").rstrip())
        if i == 0 and data.get("header"):
            out.append(INDENT * (depth + 1) + "|" + "---|" * width)


def _number(value):
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) else 0


def _drawing(data, depth, out):
    """The text in a drawing, top to bottom and left to right."""
    elements = data.get("elements") if isinstance(data, dict) else None
    texts = [e for e in elements if isinstance(e, dict) and e.get("type") == "text" and not e.get("isDeleted")] \
        if isinstance(elements, list) else []
    texts.sort(key=lambda e: (_number(e.get("y")), _number(e.get("x"))))
    lines = []
    for e in texts:
        text = e.get("originalText") if isinstance(e.get("originalText"), str) else e.get("text")
        lines += [line.strip() for line in text.split("\n") if line.strip()] if isinstance(text, str) else []
    if not lines:
        out.append(INDENT * depth + "Drawing, with no text")
        return
    out.append(INDENT * depth + "Drawing:")
    out.extend(INDENT * (depth + 1) + line for line in lines)


# --- the notes folder ----------------------------------------------------------------

def notes_folder(env=None):
    """<Documents>/Notterizmus, with the Documents folder from user-dirs.dirs, as
    `xdg-user-dir DOCUMENTS` finds it (it is localized: ~/Документи), else ~/Documents."""
    env = os.environ if env is None else env
    home = Path(env.get("HOME") or Path.home())
    config = Path(env.get("XDG_CONFIG_HOME") or home / ".config")
    documents = home / "Documents"
    try:
        with open(config / "user-dirs.dirs", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line.startswith("XDG_DOCUMENTS_DIR="):
                    value = line.split("=", 1)[1].strip().strip('"')
                    documents = Path(value.replace("$HOME", str(home)))
    except OSError:
        pass
    return documents / "Notterizmus"


def _shown(path):
    return not path.name.startswith(".")


def listing(folder):
    """The books (folders) and their chapters, then the earlier tests and reports."""
    folder = Path(folder)
    out = [f"Notes folder: {folder}", ""]
    books = sorted(p for p in folder.iterdir() if p.is_dir() and _shown(p))
    for book in books:
        out.append(f"{book.name}/")
        chapters = sorted(p for p in book.glob("*.notz") if p.is_file() and _shown(p))
        for path in chapters:
            try:
                data = load(path)
            except OSError as e:
                out.append(f"  {path.name}: can't read it ({e.strerror or e})")
                continue
            except NotAChapter:
                out.append(f"  {path.name}: {NOT_A_CHAPTER}")
                continue
            chapter = data.get("chapter") if isinstance(data.get("chapter"), dict) else {}
            facts = [f"chapter {chapter['number']}" if isinstance(chapter.get("number"), int) else "",
                     _text(chapter.get("title")), _text(data.get("lang"))]
            out.append(f"  {path.name}: " + ", ".join(f for f in facts if f))
        if not chapters:
            out.append("  (no chapters)")
    if not books:
        out.append("(no books)")
    extra = []
    for name, what in ((".custom-tests", "Custom tests"), (".assessments", "TopCoding reports")):
        if (folder / name).is_dir():
            count = sum(1 for p in (folder / name).iterdir() if p.is_dir() and _shown(p))
            extra.append(f"{what}: {count} in {name}/")
    return "\n".join(out + ([""] + extra if extra else [])) + "\n"


# --- command line --------------------------------------------------------------------

def main(argv=None, env=None):
    parser = argparse.ArgumentParser(
        prog="notz_text.py", description="Print Notterizmus chapters (.notz) as plain-text outlines.")
    parser.add_argument("chapters", nargs="*", metavar="CHAPTER", help="a .notz file")
    parser.add_argument("--list", nargs="?", const="", metavar="FOLDER", dest="folder",
                        help="list the books and chapters in a notes folder "
                             "(default: Notterizmus in your Documents folder)")
    args = parser.parse_args(argv)
    if args.folder is None and not args.chapters:
        parser.print_usage(sys.stderr)
        print("notz_text.py: give one or more chapters, or --list", file=sys.stderr)
        return 2
    status = 0
    if args.folder is not None:
        folder = Path(args.folder) if args.folder else notes_folder(env)
        if not folder.is_dir():
            print(f"notz_text.py: no notes folder at {folder}", file=sys.stderr)
            return 1
        sys.stdout.write(listing(folder))
    printed = 0
    for path in args.chapters:
        try:
            text = outline(load(path))
        except OSError as e:
            print(f"notz_text.py: {path}: can't read it ({e.strerror or e})", file=sys.stderr)
            status = 1
            continue
        except NotAChapter:
            print(f"notz_text.py: {path}: {NOT_A_CHAPTER}", file=sys.stderr)
            status = 1
            continue
        sys.stdout.write(("\n" if printed else "") + text)
        printed += 1
    return status


if __name__ == "__main__":
    sys.exit(main())
