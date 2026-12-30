"""Automated tests for Galley.

These check the parts of Galley that work on text alone, without opening a
window: front matter, Markdown conversion, word counts, tables, lists,
headings, footnotes, folder listings, Zotero searches and bibliography entries. Run them after
changing Galley, to catch anything a change has broken by accident.

Run from the top of the repository:

    python3 -m unittest discover test

To test another version of the program, such as the GTK 4 port, name it:

    GALLEY_FILE=galley-gtk3 python3 -m unittest discover test

Each test prints nothing when it passes. A failure shows what was expected
and what Galley actually produced.
"""
import importlib.machinery
import importlib.util
import os
import unittest
from pathlib import Path

# Galley is a single file with no ".py" on the end, so it's loaded by path.
# Loading it doesn't open a window: that only happens in main().
# GALLEY_FILE chooses which file to test (the default is "galley").
GALLEY = Path(__file__).resolve().parent.parent / os.environ.get("GALLEY_FILE", "galley")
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

    def test_a_name_does_not_count_toward_the_next_number(self):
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


class FootnoteTidying(unittest.TestCase):
    def test_renumbers_in_reading_order_and_reorders_notes(self):
        text = "B.[^3] A.[^1] B again.[^3]\n\n[^1]: Note A.\n[^3]: Note B.\n"
        self.assertEqual(galley.renumbered_footnotes(text),
                         "B.[^1] A.[^2] B again.[^1]\n\n[^1]: Note B.\n[^2]: Note A.\n")

    def test_names_become_numbers_and_code_is_left_alone(self):
        text = "X.[^2] Y.[^orwell]\n\n`[^9]`\n\n[^orwell]: O.\n[^2]: X note.\n"
        out = galley.renumbered_footnotes(text)
        self.assertIn("X.[^1] Y.[^2]", out)               # the name becomes 2
        self.assertIn("`[^9]`", out)                      # inline code untouched
        self.assertIn("[^1]: X note.\n[^2]: O.", out)

    def test_notes_of_several_lines_move_whole(self):
        text = "A.[^2] B.[^1]\n\n[^1]: B note.\n[^2]: A note,\n    continued.\n"
        out = galley.renumbered_footnotes(text)
        self.assertIn("[^1]: A note,\n    continued.", out)
        self.assertIn("[^2]: B note.", out)

    def test_numbers_with_letters_become_ordinary_numbers(self):
        text = "A.[^1] B.[^2] Squeezed in.[^2a] C.[^3]\n\n[^1]: a\n[^2]: b\n[^2a]: b2\n[^3]: c\n"
        self.assertIsNotNone(galley.footnotes_out_of_order(text))   # flagged
        self.assertEqual(galley.renumbered_footnotes(text),
                         "A.[^1] B.[^2] Squeezed in.[^3] C.[^4]\n\n[^1]: a\n[^2]: b\n[^3]: b2\n[^4]: c\n")
        self.assertEqual(galley.next_footnote_label("X[^2a]"), "3")

    def test_names_count_as_out_of_order(self):
        text = "A[^1] B[^orwell] C[^2]"
        self.assertEqual(text[galley.footnotes_out_of_order(text):][:9], "[^orwell]")
        self.assertEqual(galley.next_footnote_label("A[^1] B[^orwell]"), "2")

    def test_unreferenced_notes_are_kept_and_numbered_last(self):
        out = galley.renumbered_footnotes("A.[^5]\n\n[^2]: Orphan.\n[^5]: A note.\n")
        self.assertIn("[^1]: A note.\n[^2]: Orphan.", out)

    def test_a_footnote_inserted_between_two_others(self):
        # What Insert Footnote does: the next free number (3) goes between 1
        # and 2, its note goes last, then renumbering puts everything in order.
        text = "A.[^1][^3] B.[^2]\n\n[^1]: Note A.\n[^2]: Note B.\n[^3]: \n"
        new, mapping = galley.footnote_renumbering(text)
        self.assertEqual(new, "A.[^1][^2] B.[^3]\n\n[^1]: Note A.\n[^2]: \n[^3]: Note B.\n")
        self.assertEqual(mapping["3"], "2")

    def test_add_footnote_with_text(self):
        text, label = galley.add_footnote("Claim.\n\n[^1]: Old note.\n", 5, "[Strunk 1999](zotero:x)")
        self.assertEqual(label, "2")
        self.assertEqual(text, "Claim[^2].\n\n[^1]: Old note.\n[^2]: [Strunk 1999](zotero:x)\n")
        self.assertEqual(text[:galley.note_end(text, "2")].splitlines()[-1], "[^2]: [Strunk 1999](zotero:x)")

    def test_repeats(self):
        text = "A[^1] B[^2] C[^1]\n\n[^1]: a\n[^2]: b\n"
        self.assertEqual(list(galley.footnote_repeats(text)), ["1"])

    def test_make_a_repeat_a_new_footnote(self):
        # The second [^1] was meant as a new footnote: it becomes [^3] with its
        # own note, and renumbering then puts all three in reading order.
        text = "A[^1] B[^2] C[^1]\n\n[^1]: a\n[^2]: b\n"
        second = galley.footnote_repeats(text)["1"][1]   # where Galley's menu gets it from
        made, label = galley.make_new_footnote(text, second)
        self.assertEqual((made.count("[^1]"), label), (2, "3"))
        final, mapping = galley.footnote_renumbering(made)
        self.assertEqual(final, "A[^1] B[^2] C[^3]\n\n[^1]: a\n[^2]: b\n[^3]: \n")

    def test_repeat_after_the_original_becomes_the_new_footnote(self):
        text = "A[^1] B[^2] C[^3] D[^2]\n\n[^1]: a\n[^2]: b\n[^3]: c\n"
        made, label = galley.split_repeated_footnote(text, "2")
        final, mapping = galley.footnote_renumbering(made)
        self.assertEqual(final, "A[^1] B[^2] C[^3] D[^4]\n\n[^1]: a\n[^2]: b\n[^3]: c\n[^4]: \n")
        self.assertEqual(mapping[label], "4")

    def test_repeat_before_the_original_becomes_the_new_footnote(self):
        # [^4] typed after [^2], where a 3 belongs: that one is new, and the
        # existing note 4 stays with the 4 that follows 3.
        text = "A[^1] B[^2] New[^4] C[^3] D[^4] E[^5]\n\n[^1]: a\n[^2]: b\n[^3]: c\n[^4]: d\n[^5]: e\n"
        made, label = galley.split_repeated_footnote(text, "4")
        final, mapping = galley.footnote_renumbering(made)
        self.assertEqual(final.split("\n\n")[0], "A[^1] B[^2] New[^3] C[^4] D[^5] E[^6]")
        self.assertIn("[^3]: \n[^4]: c\n[^5]: d\n[^6]: e", final)
        self.assertEqual(mapping[label], "3")

    def test_side_by_side_repeat_treats_the_later_one_as_new(self):
        text = "A[^1] B[^1]\n\n[^1]: a\n"
        final, _ = galley.footnote_renumbering(galley.split_repeated_footnote(text, "1")[0])
        self.assertEqual(final, "A[^1] B[^2]\n\n[^1]: a\n[^2]: \n")

    def test_context_snippet(self):
        text = "Most sentences improve when needless words are cut.[^4] More."
        # A few words leading up to the footnote, starting at a whole word.
        self.assertEqual(galley.context_snippet(text, text.index("[^4]")),
                         "…needless words are cut.[^4]")

    def test_nothing_to_renumber(self):
        self.assertIsNone(galley.renumbered_footnotes("No footnotes at all."))

    def test_problems_found(self):
        text = "A[^1] B[^2] C[^4]\n\n[^1]: one\n[^1]: again\n[^2]: two\n[^6]: six\n"
        kinds = [(kind, label) for kind, label, _pos in galley.footnote_problems(text)]
        self.assertEqual(kinds, [("missing", "4"), ("duplicate", "1"), ("unused", "6")])

    def test_out_of_order(self):
        self.assertIsNone(galley.footnotes_out_of_order("A[^1] B[^2] A again[^1] C[^3]"))
        text = "A[^1] B[^2] E[^5] C[^3]"
        self.assertEqual(text[galley.footnotes_out_of_order(text):][:4], "[^5]")
        self.assertIsNotNone(galley.footnotes_out_of_order("A[^1] B[^3]"))   # a gap
        self.assertIsNotNone(galley.footnotes_out_of_order("Named[^orwell] only."))   # names get numbers

    def test_footnotes_in_code_are_not_problems(self):
        text = "Text.\n\n```\nExample[^1]\n[^2]: example note\n```\n"
        self.assertEqual(galley.footnote_problems(text), [])


class NotesView(unittest.TestCase):
    TEXT = ("Second here.[^2] First here.[^1]\n\n"
            "[^1]: The first note.\n"
            "[^2]: The second note,\n    continued.\n\n"
            "    A second paragraph.\n")

    def test_notes_in_reading_order_with_their_text(self):
        notes = galley.footnote_notes(self.TEXT)
        self.assertEqual([n["label"] for n in notes], ["2", "1"])   # by where they're referenced
        self.assertEqual(notes[0]["text"], "The second note,\ncontinued.\n\nA second paragraph.")
        self.assertEqual(notes[1]["text"], "The first note.")

    def test_editing_a_note_changes_only_that_note(self):
        start, end, new = galley.note_replacement(self.TEXT, "1", 0, "A better first note.")
        changed = self.TEXT[:start] + new + self.TEXT[end:]
        self.assertIn("[^1]: A better first note.\n[^2]: The second note,", changed)

    def test_new_lines_stay_part_of_the_note(self):
        start, end, new = galley.note_replacement(self.TEXT, "1", 0, "Line one.\nLine two.")
        changed = self.TEXT[:start] + new + self.TEXT[end:]
        self.assertIn("[^1]: Line one.\n    Line two.\n[^2]:", changed)
        self.assertEqual(galley.footnote_notes(changed)[1]["text"], "Line one.\nLine two.")

    def test_an_empty_note_can_be_filled_in(self):
        text = "Text.[^1]\n\n[^1]: \n"
        start, end, new = galley.note_replacement(text, "1", 0, "Now written.")
        self.assertEqual(text[:start] + new + text[end:], "Text.[^1]\n\n[^1]: Now written.\n")

    def test_a_note_that_has_gone_is_left_alone(self):
        self.assertIsNone(galley.note_replacement(self.TEXT, "9", 0, "x"))

    def test_duplicates_are_kept_apart(self):
        text = "A[^1]\n\n[^1]: First.\n[^1]: Second.\n"
        notes = galley.footnote_notes(text)
        self.assertEqual([(n["occurrence"], n["text"]) for n in notes], [(0, "First."), (1, "Second.")])
        start, end, new = galley.note_replacement(text, "1", 1, "Changed.")
        self.assertEqual(text[:start] + new + text[end:], "A[^1]\n\n[^1]: First.\n[^1]: Changed.\n")


class WindowThemes(unittest.TestCase):
    def test_every_theme_is_complete_and_has_its_editor_theme(self):
        import xml.etree.ElementTree as ET
        needed = set(galley.WINDOW_THEMES["al-dark"])
        for theme_id in galley.THEME_CYCLE:
            theme = galley.WINDOW_THEMES[theme_id]
            self.assertEqual(set(theme), needed, theme_id)              # no colour missing
            css = galley.window_theme_css(theme)
            self.assertEqual(css.count("{"), css.count("}"), theme_id)  # well-formed rules
            scheme = ET.fromstring(galley.EDITOR_SCHEMES[theme["scheme"]].encode())
            self.assertEqual(scheme.get("id"), theme["scheme"])         # its partner editor theme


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
