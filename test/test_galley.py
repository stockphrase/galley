"""Automated tests for Galley.

These check the parts of Galley that work on text alone, without opening a
window: front matter, Markdown conversion, word counts, tables, lists,
headings, footnotes, folder listings, Zotero searches and bibliography entries. Run them after
changing Galley, to catch anything a change has broken by accident.

Run from the top of the repository:

    python3 -m unittest discover tests

Each test prints nothing when it passes. A failure shows what was expected
and what Galley actually produced.
"""
import importlib.machinery
import importlib.util
import unittest
from pathlib import Path

# Galley is a single file with no ".py" on the end, so it's loaded by path.
# Loading it doesn't open a window: that only happens in main().
GALLEY = Path(__file__).resolve().parent.parent / "galley"
_loader = importlib.machinery.SourceFileLoader("galley", str(GALLEY))
_spec = importlib.util.spec_from_loader("galley", _loader)
galley = importlib.util.module_from_spec(_spec)
_loader.exec_module(galley)
Window = galley.Window   # its table, list and heading helpers need no window


class FrontMatter(unittest.TestCase):
    def test_reads_settings_and_returns_the_rest(self):
        meta, body = galley.split_front_matter("---\ntitle: An Essay\nauthor: Alan\n---\n\n# Start\n")
        self.assertEqual(meta.get("title"), "An Essay")
        self.assertEqual(body.strip(), "# Start")

    def test_unquoted_colon_still_works(self):
        meta, _ = galley.split_front_matter("---\ntitle: Writing 3: Technical Writing\n---\nText\n")
        self.assertEqual(meta.get("title"), "Writing 3: Technical Writing")

    def test_a_rule_at_the_top_is_not_front_matter(self):
        text = "---\n\nJust text after a rule\n\n---\n\nMore\n"
        meta, body = galley.split_front_matter(text)
        self.assertEqual(meta, {})
        self.assertEqual(body, text)

    def test_no_front_matter(self):
        self.assertEqual(galley.split_front_matter("# Heading\n"), ({}, "# Heading\n"))


class Conversion(unittest.TestCase):
    def test_front_matter_never_appears_in_the_output(self):
        html = galley.md_to_html("---\ntitle: Secret Title\ndate: 2026\n---\n\nVisible text.\n")
        self.assertNotIn("Secret Title", html)
        self.assertIn("Visible text.", html)

    def test_smart_punctuation(self):
        html = galley.md_to_html('"Quotes" -- dashes... it\'s')
        for entity in ("&ldquo;", "&rdquo;", "&ndash;", "&hellip;", "&rsquo;"):
            self.assertIn(entity, html)

    def test_code_keeps_straight_quotes(self):
        self.assertIn('<code>"code"</code>', galley.md_to_html('Some `"code"` here.'))

    def test_tables_and_footnotes(self):
        html = galley.md_to_html("| A | B |\n|---|---|\n| 1 | 2 |\n\nNote.[^1]\n\n[^1]: The note.\n")
        self.assertIn("<table>", html)
        self.assertIn('class="footnote"', html)


class WordCount(unittest.TestCase):
    def count(self, markdown_text):
        return galley.text_stats(galley.html_text(galley.md_to_html(markdown_text)))

    def test_counts_words_not_markup(self):
        words, _chars = self.count("# Week 1\n\nDon't skip the **well-known** [reading](https://x.org).\n")
        # Week, 1, Don't, skip, the, well-known, reading
        self.assertEqual(words, 7)

    def test_front_matter_and_footnote_numbers_not_counted(self):
        words, _ = self.count("---\ntitle: Ten Words In This Title Should Not Count At All\n---\n\nOne two.[^1]\n\n[^1]: Three.\n")
        self.assertEqual(words, 3)

    def test_selection_ignores_link_addresses(self):
        words, _ = galley.text_stats(galley.markdown_text("See [the forum](https://lms.edu/forum/123) now."))
        self.assertEqual(words, 4)   # See, the, forum, now


class Tables(unittest.TestCase):
    def test_split_cells_respects_code_and_escapes(self):
        self.assertEqual(Window.split_cells("| a | `x|y` | b \\| c |"), ["a", "`x|y`", "b \\| c"])

    def test_format_lines_up_columns_and_keeps_alignment(self):
        out = Window.format_table(["|Date|Reading|", "|:--|--:|", "| Sept 8 | Strunk |"])
        self.assertEqual(out, ["| Date   | Reading |",
                               "| :----- | ------: |",
                               "| Sept 8 | Strunk  |"])

    def test_format_keeps_extra_cells(self):
        out = Window.format_table(["|A|B|", "|---|---|", "|1|2|extra|"])
        self.assertTrue(all(row.count("|") == 4 for row in out))
        self.assertIn("extra", out[2])

    def test_table_blocks_needs_a_rule_row_and_skips_code(self):
        lines = ["Text with a | pipe.", "", "| A | B |", "|---|---|", "| 1 | 2 |", "",
                 "```", "| not | a table |", "|---|---|", "```"]
        self.assertEqual(Window.table_blocks(Window, lines), [(2, 4)])


class Lists(unittest.TestCase):
    def test_list_markers(self):
        for line, marker in [("- item", "- "), ("  12. item", "  12. "), ("* [ ] task", "* [ ] ")]:
            self.assertEqual(Window.LIST_ITEM.match(line).group(), marker)

    def test_a_rule_is_not_a_list(self):
        self.assertIsNone(Window.LIST_ITEM.match("---"))

    def test_quotes(self):
        self.assertEqual(Window.QUOTE.match("> > nested").group(), "> > ")


class Headings(unittest.TestCase):
    def test_outline_headings(self):
        text = "---\ntitle: X\n---\n\n# One\n\n```\n# not a heading\n```\n\nTwo\n---\n\n### Three\n"
        found = [(level, title) for level, title, _line in Window.headings(Window, text)]
        self.assertEqual(found, [(1, "One"), (2, "Two"), (3, "Three")])

    def test_heading_line_numbers_count_the_front_matter(self):
        text = "---\ntitle: X\n---\n\n# One\n"
        (_level, _title, line), = Window.headings(Window, text)
        self.assertEqual(text.split("\n")[line], "# One")


class Footnotes(unittest.TestCase):
    def test_next_number(self):
        self.assertEqual(galley.next_footnote_label("No notes yet."), "1")
        self.assertEqual(galley.next_footnote_label("A[^1] B[^2]\n\n[^1]: x\n[^2]: y\n"), "3")

    def test_named_notes_are_left_alone(self):
        self.assertEqual(galley.next_footnote_label("A[^quintilian] B[^4]\n"), "5")

    def test_new_note_goes_after_the_last_note(self):
        lines = ["Text[^1].", "", "[^1]: First.", "    continued.", "", "More text."]
        self.assertEqual(galley.footnote_definition_line(lines), 4)

    def test_new_note_goes_before_a_bibliography(self):
        lines = ["Text.", "", galley.BIB_START, "## Bibliography", galley.BIB_END]
        self.assertEqual(galley.footnote_definition_line(lines), 2)

    def test_new_note_otherwise_goes_at_the_end(self):
        self.assertEqual(galley.footnote_definition_line(["Text.", ""]), 2)


class Files(unittest.TestCase):
    def test_folder_listing(self):
        import tempfile, os
        with tempfile.TemporaryDirectory() as folder:
            for name in ("b.md", "A.markdown", "notes.txt", "photo.jpg", ".hidden.md"):
                open(os.path.join(folder, name), "w").close()
            for name in ("Week 2", "archive", ".git"):
                os.mkdir(os.path.join(folder, name))
            shown = [(name, is_folder) for name, _path, is_folder in galley.list_folder(folder)]
            # Folders first, then files, each sorted by name; hidden items
            # and other kinds of file left out.
            self.assertEqual(shown, [("archive", True), ("Week 2", True),
                                     ("A.markdown", False), ("b.md", False), ("notes.txt", False)])

    def test_missing_folder_is_empty(self):
        self.assertEqual(galley.list_folder("/no/such/folder"), [])


class Zotero(unittest.TestCase):
    def test_search_options(self):
        query = galley.parse_cite_query('clarity tag:"first year" #style author:Williams type:book')
        self.assertEqual(query["words"], ["clarity"])
        self.assertEqual(query["tag"], ["first year", "style"])
        self.assertEqual(query["author"], ["Williams"])
        self.assertEqual(query["type"], ["book"])

    def test_spaces_after_the_colon(self):
        query = galley.parse_cite_query('tag: rhetoric author:  Williams collection: "Plain style" clarity')
        self.assertEqual(query["tag"], ["rhetoric"])
        self.assertEqual(query["author"], ["Williams"])
        self.assertEqual(query["collection"], ["Plain style"])
        self.assertEqual(query["words"], ["clarity"])

    def test_an_option_with_nothing_after_it_yet(self):
        query = galley.parse_cite_query("clarity tag: ")
        self.assertEqual(query["tag"], [])
        self.assertEqual(query["words"], ["clarity"])

    def test_web_addresses_are_just_words(self):
        self.assertEqual(galley.parse_cite_query("see http://x.org")["words"], ["see", "http://x.org"])

    def test_links(self):
        text = "[A](zotero://select/items/@strunk1999) [B](zotero://select/library/items/ABCD1234)"
        self.assertEqual(galley.CITEKEY_LINK.findall(text), ["strunk1999"])
        self.assertEqual(galley.ZOTERO_LINK.findall(text), ["ABCD1234"])

    def test_bibliography_entries(self):
        md = galley.csl_to_markdown('Strunk, W. <i>The Elements of Style</i>. Longman, 1999. '
                                    '<a href="https://doi.org/x">https://doi.org/x</a>.</div>')
        self.assertEqual(md, "Strunk, W. *The Elements of Style*. Longman, 1999. https://doi.org/x.")

    def test_numbered_entries_do_not_become_lists(self):
        md = galley.csl_to_markdown('<div class="csl-left-margin">1. </div>'
                                    '<div class="csl-right-inline">Orwell. 1946.</div>')
        self.assertTrue(md.startswith("1\\."))


if __name__ == "__main__":
    unittest.main()
