"""Automated tests for the Files view's folder tree in the GTK 4 version.

The tree's data (a Gtk.TreeListModel of files and folders) works without a
window, so these tests build it on its own, in a temporary folder, and open
nothing on screen. They check that folders are read only when opened, that
refreshing a folder keeps the open subfolders open, and that the current
file is found and selected.

Run from the top of the repository:

    GALLEY_FILE=galley-gtk3 python3 -m unittest discover test

They are skipped when testing the GTK 3 version.
"""
import importlib.machinery
import importlib.util
import os
import tempfile
import unittest
from pathlib import Path

GALLEY = Path(__file__).resolve().parent.parent / os.environ.get("GALLEY_FILE", "galley")
_loader = importlib.machinery.SourceFileLoader("galley_panel", str(GALLEY))
_spec = importlib.util.spec_from_loader("galley_panel", _loader)
galley = importlib.util.module_from_spec(_spec)
_loader.exec_module(galley)

IS_GTK4 = hasattr(galley, "FileItem")


class _List:
    """Stands in for the list widget: scrolling does nothing here."""
    def scroll_to(self, *_args):
        pass


class FakeFiles:
    """Just enough of Window for the Files tree's code to run on its own."""

    def __init__(self, folder, current=None):
        self.files_root = galley.Gio.ListStore.new(galley.FileItem)
        self.files_model = galley.Gtk.TreeListModel.new(
            self.files_root, False, False, galley.Window._folder_children)
        self.files_selection = galley.Gtk.SingleSelection(model=self.files_model, autoselect=False,
                                                         can_unselect=True)
        self.files_tree = _List()
        self.folder_items = {}
        self.folder_refresh = {}
        self.loaded_folder = folder
        self.project_folder = folder
        self.md_path = Path(current) if current else None
        self.doc = self
        # A watcher per folder is normally made here; the tests don't need
        # them, so every folder is marked as already watched.
        self.file_monitors = _Everything()
        self._fill_folder(self.files_root, folder, None)

    def names(self):
        """The names showing in the tree now, top to bottom."""
        return [self.files_model.get_row(i).get_item().name
                for i in range(self.files_model.get_n_items())]

    def row(self, name):
        """The tree row showing the item called `name`."""
        return next(r for r in self._tree_rows() if r.get_item().name == name)


class _Everything(dict):
    """A table that claims to hold every folder (so none is watched)."""
    def __contains__(self, _key):
        return True


if IS_GTK4:
    for _name in ("_folder_children", "_load_folder", "_fill_folder", "_tree_rows",
                  "_refresh_folder", "reveal_in_files", "shown_folder"):
        setattr(FakeFiles, _name, galley.Window.__dict__[_name])


@unittest.skipUnless(IS_GTK4, "these tests are for the GTK 4 version")
class FilesTree(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.top = Path(self.tmp.name)
        (self.top / "essays" / "drafts").mkdir(parents=True)
        (self.top / "notes.md").write_text("n")
        (self.top / "ignored.png").write_text("x")
        (self.top / ".hidden").mkdir()
        (self.top / "essays" / "one.md").write_text("1")
        (self.top / "essays" / "drafts" / "two.md").write_text("2")

    def test_the_top_level_shows_folders_then_markdown_files(self):
        files = FakeFiles(str(self.top))
        self.assertEqual(files.names(), ["essays", "notes.md"])   # no .png, no hidden folder

    def test_a_folder_is_read_only_when_opened(self):
        files = FakeFiles(str(self.top))
        folder = files.row("essays").get_item()
        self.assertFalse(folder.loaded)                           # not read yet
        files._load_folder(folder)
        files.row("essays").set_expanded(True)
        self.assertEqual(files.names(), ["essays", "drafts", "one.md", "notes.md"])

    def test_refreshing_keeps_open_subfolders_open_and_shows_new_files(self):
        files = FakeFiles(str(self.top))
        files._load_folder(files.row("essays").get_item())
        files.row("essays").set_expanded(True)
        files._load_folder(files.row("drafts").get_item())
        files.row("drafts").set_expanded(True)
        (self.top / "added.md").write_text("new")
        (self.top / "essays" / "drafts" / "three.md").write_text("3")
        files._refresh_folder(str(self.top))
        self.assertEqual(files.names(), ["essays", "drafts", "three.md", "two.md", "one.md",
                                         "added.md", "notes.md"])

    def test_the_current_file_is_found_and_selected_opening_its_folders(self):
        current = self.top / "essays" / "drafts" / "two.md"
        files = FakeFiles(str(self.top), current)
        files.reveal_in_files()
        selected = files.files_selection.get_selected()
        self.assertEqual(files.files_model.get_row(selected).get_item().path, str(current))
        self.assertIn("drafts", files.names())

    def test_a_file_outside_the_folder_selects_nothing(self):
        files = FakeFiles(str(self.top), "/somewhere/else/other.md")
        files.reveal_in_files()
        self.assertEqual(files.files_selection.get_selected(), galley.Gtk.INVALID_LIST_POSITION)


if __name__ == "__main__":
    unittest.main()
