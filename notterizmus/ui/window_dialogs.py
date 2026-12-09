"""The window's other dialogs (CR38 in CODE_REVIEW.md): Search Commands, Earlier
Versions, Plain Text, the formatting rules and notes folder, About, Keyboard Shortcuts
and Go to Line.

Uses the window's doc, editor, rules, toast() and _is_guide(), and WindowSaving's
_flush_save(), _backup() and _backup_folder()."""
from __future__ import annotations

import logging
from pathlib import Path

from gi.repository import Adw, Gio, GLib, Gtk

from .. import APP_ID, APP_NAME, VERSION, backups, library, paths
from ..commands import SHORTCUTS, shortcut_keys
from ..export import to_plain
from ..layout import layout
from ..model import Document, why_unreadable
from ..rules import Rules, user_rules_path
from . import command_search
from .helpers import notes_root, run_once
from .helpers import trash_path as _trash_file
from .versions import VersionsDialog

log = logging.getLogger(__name__)

RULES_TEMPLATE = Path(__file__).resolve().parent.parent / "rules.example.toml"


class WindowDialogs:
    def on_go_to_line(self, *_):
        """Ctrl+L (R36): a line number, and the cursor goes to that printed line."""
        ed = self.editor
        ed.update_pages()
        last = ed.pages.lines if ed.pages is not None else 0
        if not last:
            return
        dlg = Adw.AlertDialog(heading="Go to Line")
        entry = Adw.EntryRow(title=f"Line, 1–{last}", input_purpose=Gtk.InputPurpose.DIGITS)
        here = ed.cursor_line()
        if here:
            entry.set_text(str(here))
        lb = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, css_classes=["boxed-list"])
        lb.append(entry)
        dlg.set_extra_child(lb)
        dlg.add_response("cancel", "Cancel")
        dlg.add_response("go", "Go")
        dlg.set_response_appearance("go", Adw.ResponseAppearance.SUGGESTED)
        dlg.set_default_response("go")
        dlg.set_close_response("cancel")

        def valid(*_):
            text = entry.get_text().strip()
            dlg.set_response_enabled("go", text.isdigit())

        def answered(_dlg, response):
            text = entry.get_text().strip()
            if response == "go" and text.isdigit():
                # after the dialog has given the focus back, or it would take it again
                dlg.connect("closed", lambda *_: ed.go_to_line(int(text)))

        def enter(*_):  # Enter in the entry: Go (the dialog's default is the window's to take)
            if dlg.get_response_enabled("go"):
                dlg.emit("response", "go")
                dlg.close()

        entry.connect("changed", valid)
        entry.connect("entry-activated", enter)
        dlg.connect("response", answered)
        valid()
        dlg.set_focus(entry)
        dlg.present(self)

    def on_commands(self, *_):
        """Search Commands (Ctrl+Shift+P)."""
        # The search field takes the primary selection, which collapses the chapter's
        # selection; remember it so Bold, Italic and the like still apply to it.
        view = self.editor.cur_view
        sel = view.selection_offsets() if view is not None else None

        def restore():
            if view is not None and sel and view.get_root() is not None:
                view.grab_focus()
                view.select_range(*sel)
        dlg = command_search.CommandSearch(command_search.build(self), before_run=restore)
        dlg.present(self)
        GLib.idle_add(run_once, dlg.entry.grab_focus)

    def on_versions(self, *_):
        """Earlier Versions: pick a kept copy of this chapter, preview it, restore it."""
        if not self.doc or self._is_guide() or not self.doc.path:
            self.toast("Open a chapter of a book first")
            return
        self._flush_save()
        found = backups.list_backups(self._backup_folder())
        VersionsDialog(found, self.doc.path, self.rules, self.restore_version,
                       on_delete=self.delete_versions).present(self)

    def delete_versions(self, versions_dialog):
        """Delete Versions… in Earlier Versions: after asking, move all of this chapter's
        copies to the Trash (RV6). New copies are kept again as you go on editing."""
        path = Path(self.doc.path)
        label = library.Chapter(*library.parse_name(path.stem), path).label
        n = versions_dialog.count
        dlg = Adw.AlertDialog(
            heading="Delete Earlier Versions?",
            body=f"The {n} kept cop{'ies' if n != 1 else 'y'} of “{label}” will be moved to the Trash. "
                 "The chapter stays as it is, and new copies are kept as you go on editing.")
        dlg.add_response("cancel", "Cancel")
        dlg.add_response("delete", "Delete")
        dlg.set_response_appearance("delete", Adw.ResponseAppearance.DESTRUCTIVE)
        dlg.set_default_response("cancel")
        dlg.set_close_response("cancel")

        def answered(_dlg, response):
            if response != "delete":
                return
            versions_dialog.close()
            root = paths.backups_dir()
            folder = backups.folder_for(path, notes_root(), root)
            try:
                if folder.is_dir():
                    _trash_file(folder)
            except (OSError, GLib.Error) as e:
                why = getattr(e, "message", None) or getattr(e, "strerror", None) or e
                log.warning("Earlier Versions of %s couldn't go to the Trash: %s", path, why)
                self.toast(f"Could not move the earlier versions to Trash: {why}")
                return
            try:
                backups.remove_empty_parents(folder.parent, root)
            except OSError as e:
                log.debug("couldn't remove the empty folders above %s: %s", folder, e)
            self.toast(f"Earlier versions of “{label}” moved to Trash")
        dlg.connect("response", answered)
        dlg.present(versions_dialog)

    def restore_version(self, path):
        """Put an earlier version's content in the editor; Ctrl+Z takes it back."""
        try:
            earlier = Document.load(path)
        except (OSError, ValueError) as e:
            log.warning("couldn't read the earlier version %s: %s", path, e.__cause__ or e)
            self.toast(f"Could not read that version: {why_unreadable(e)}")
            return
        self._flush_save()
        self._backup(force=True)  # what you had a moment ago is kept too
        self.editor.replace_content(earlier.root)
        self.toast("Earlier version restored. Ctrl+Z takes it back.")

    def on_show_plain(self, *_):
        text = to_plain(layout(self.doc.root, self.rules))
        dlg = Adw.Dialog(title="Plain Text", content_width=900, content_height=650)
        tv = Adw.ToolbarView()
        tv.add_top_bar(Adw.HeaderBar())
        view = Gtk.TextView(editable=False, monospace=True, left_margin=16, right_margin=16,
                            top_margin=12, bottom_margin=12)
        view.get_buffer().set_text(text)
        sw = Gtk.ScrolledWindow(child=view, vexpand=True)
        tv.set_content(sw)
        dlg.set_child(tv)
        dlg.present(self)

    def on_edit_rules(self, *_):
        p = user_rules_path()
        if not p.exists():
            try:
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(RULES_TEMPLATE.read_text(encoding="utf-8"), encoding="utf-8")
            except OSError as e:  # (CR27)
                self.toast(f"Could not create {p}: {e.strerror or e}")
                return
        Gtk.FileLauncher.new(Gio.File.new_for_path(str(p))).launch(self, None, None)
        self.toast("Edit, save, then use “Reload Formatting Rules”")

    def on_reload_rules(self, *_):
        self.rules = Rules.load()
        self.editor.set_rules(self.rules)
        if self._assessments is not None:  # (its tests' default scoring rule)
            self._assessments.rules = self.rules
        self.toast(f"Rules error: {self.rules.error}" if self.rules.error else "Formatting rules reloaded")

    def on_open_folder(self, *_):
        root = notes_root()
        root.mkdir(parents=True, exist_ok=True)
        Gtk.FileLauncher.new(Gio.File.new_for_path(str(root))).launch(self, None, None)

    def on_about(self, *_):
        notes_version, notes = paths.latest_release(APP_ID)
        dlg = Adw.AboutDialog(
            application_name=APP_NAME,
            application_icon=APP_ID,
            version=VERSION,
            comments="Outline editor for book chapter notes, formatted for pasting into TopCoding.",
            license_type=Gtk.License.GPL_3_0,
        )
        if notes:  # written once, in data/dev.simo.Notterizmus.metainfo.xml
            dlg.set_release_notes_version(notes_version or VERSION)
            dlg.set_release_notes(notes)
        dlg.present(self)

    def on_shortcuts(self, *_):
        trig = {v.get("label", k): (v.get("trigger", ""), v["symbol"]) for k, v in self.rules["markers"].items()}
        dlg = Adw.ShortcutsDialog()
        for title, items in SHORTCUTS:  # CR37: keys from the one command table
            sec = Adw.ShortcutsSection(title=title)
            for label, keys in items:
                sec.add(Adw.ShortcutsItem(title=label, accelerator=" ".join(shortcut_keys(keys))))
            dlg.add(sec)
        types = Adw.ShortcutsSection(title="Item type: type at the start of an item, then Space")
        types.add(Adw.ShortcutsItem(title=f"Numbered item — “{self.rules['heading']['trigger']}”", accelerator=""))
        for label, (t, sym) in trig.items():
            types.add(Adw.ShortcutsItem(title=f"{label} {sym} — “{t}”", accelerator=""))
        dlg.add(types)
        dlg.present(self)
