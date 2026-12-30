"""Automated test for the GTK 4 window themes' style rules.

GTK can read style rules without a window, and reports each rule it doesn't
understand (a misspelt property, a colour it can't work out). This checks that
every window theme's rules are read without any complaint. It can't say how
the themes *look*; only Alan can judge that.

Run from the top of the repository:

    GALLEY_FILE=galley-gtk3 python3 -m unittest discover test

Skipped when testing the GTK 3 version.
"""
import importlib.machinery
import importlib.util
import os
import unittest
from pathlib import Path

GALLEY = Path(__file__).resolve().parent.parent / os.environ.get("GALLEY_FILE", "galley")
_loader = importlib.machinery.SourceFileLoader("galley_themes", str(GALLEY))
_spec = importlib.util.spec_from_loader("galley_themes", _loader)
galley = importlib.util.module_from_spec(_spec)
_loader.exec_module(galley)

IS_GTK4 = hasattr(galley, "FileItem")


@unittest.skipUnless(IS_GTK4, "these tests are for the GTK 4 version")
class ThemeRules(unittest.TestCase):
    def test_gtk_reads_every_themes_rules_without_complaint(self):
        for theme_id in galley.THEME_CYCLE:
            problems = []
            provider = galley.Gtk.CssProvider()
            provider.connect("parsing-error", lambda _p, section, error: problems.append(
                f"{error.message} (line {section.get_start_location().lines + 1})"))
            provider.load_from_string(galley.window_theme_css(galley.WINDOW_THEMES[theme_id]))
            self.assertEqual(problems, [], theme_id)

    def test_galleys_own_editor_panel_and_tab_rules_are_read_without_complaint(self):
        for face in ("", 'font-family: "Ubuntu Sans Mono"; font-weight: 700; '):
            problems = []
            provider = galley.Gtk.CssProvider()
            provider.connect("parsing-error", lambda _p, _s, error: problems.append(error.message))
            provider.load_from_string(galley.galley_css(face, 11.0, "#e8711a"))
            self.assertEqual(problems, [], face)


if __name__ == "__main__":
    unittest.main()
