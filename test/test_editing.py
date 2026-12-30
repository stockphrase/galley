"""Automated tests for Galley's editing commands (bold, headings, lists, tables,
footnotes, smart Enter and Tab).

These work on a text buffer, which needs no window, so they run anywhere and
open nothing on screen. A small stand-in for the window supplies just what the
commands use: the text buffer, the status-bar messages, and so on.

Run from the top of the repository:

    python3 -m unittest discover test

To test another version of the program, such as the GTK 4 port, name it:

    GALLEY_FILE=galley-gtk3 python3 -m unittest discover test

These tests need the GTK 4 version (galley4), whose buffers they use; they are
skipped when testing the GTK 3 version.
"""
import importlib.machinery
import importlib.util
import os
import unittest
from pathlib import Path

GALLEY = Path(__file__).resolve().parent.parent / os.environ.get("GALLEY_FILE", "galley")
_loader = importlib.machinery.SourceFileLoader("galley_editing", str(GALLEY))
_spec = importlib.util.spec_from_loader("galley_editing", _loader)
galley = importlib.util.module_from_spec(_spec)
_loader.exec_module(galley)

IS_GTK4 = hasattr(galley.Window, "iter_at_line")


class _Adjustment:
    """Stands in for a scroll bar: the commands only read and set its value."""
    def get_value(self):
        return 0

    def set_value(self, _value):
        pass


class _Editor:
    """Stands in for the editor widget: scrolling does nothing here."""
    def scroll_mark_onscreen(self, _mark):
        pass

    def grab_focus(self):
        pass


class FakeWindow:
    """Just enough of Window for the editing commands to run on a bare buffer."""
    keep_footnotes_in_order = True

    def __init__(self, text="", keep_in_order=True):
        self.buffer = galley.GtkSource.Buffer()
        self.buffer.set_text(text)
        self.nowrap_tag = self.buffer.create_tag("galley-nowrap")
        self.editor = _Editor()
        self.doc = self
        self.nowrap_blocks = None
        self.scroller = self
        self.messages = []
        self.errors = []
        self.keep_footnotes_in_order = keep_in_order

    # Things the commands ask the window for.
    def get_vadjustment(self):
        return _Adjustment()

    def text(self):
        return self.buffer.get_text(self.buffer.get_start_iter(), self.buffer.get_end_iter(), True)

    def _flash(self, message, seconds=5):
        self.messages.append(message)

    def error(self, title, detail):
        self.errors.append(title)

    def scroll_editor_to(self, *_args, **_kwargs):
        pass

    def notes_showing(self):
        return False

    # Test helpers.
    def select(self, start, end):
        self.buffer.select_range(self.buffer.get_iter_at_offset(start),
                                 self.buffer.get_iter_at_offset(end))

    def cursor_at(self, offset):
        self.buffer.place_cursor(self.buffer.get_iter_at_offset(offset))

    def cursor(self):
        return self.buffer.get_iter_at_mark(self.buffer.get_insert()).get_offset()


# Give FakeWindow the real commands. Everything is copied from the Window class
# as it is written (static and class methods included), except the few things
# FakeWindow provides itself.
if IS_GTK4:
    for _name, _value in vars(galley.Window).items():
        if not _name.startswith("__") and _name not in vars(FakeWindow) and _name not in (
                "doc", "buffer", "editor", "search_ctx", "md_path"):
            setattr(FakeWindow, _name, _value)


@unittest.skipUnless(IS_GTK4, "these tests are for the GTK 4 version")
class Formatting(unittest.TestCase):
    def test_bold_wraps_and_unwraps_the_selection(self):
        w = FakeWindow("say hello now")
        w.select(4, 9)
        w.toggle_wrap("**")
        self.assertEqual(w.text(), "say **hello** now")
        w.toggle_wrap("**")
        self.assertEqual(w.text(), "say hello now")

    def test_bold_with_no_selection_uses_the_word_at_the_cursor(self):
        w = FakeWindow("say hello now")
        w.cursor_at(6)
        w.toggle_wrap("**")
        self.assertEqual(w.text(), "say **hello** now")

    def test_italic_inside_bold_makes_both(self):
        w = FakeWindow("**hello**")
        w.select(2, 7)
        w.toggle_wrap("*")
        self.assertEqual(w.text(), "***hello***")

    def test_empty_bold_leaves_the_cursor_between_the_markers(self):
        w = FakeWindow("")
        w.toggle_wrap("**")
        self.assertEqual(w.text(), "****")
        self.assertEqual(w.cursor(), 2)

    def test_headings(self):
        w = FakeWindow("A title\nnext line")
        w.cursor_at(2)
        w.set_heading(2)
        self.assertEqual(w.text(), "## A title\nnext line")
        w.set_heading(1)
        self.assertEqual(w.text(), "# A title\nnext line")
        w.set_heading(0)
        self.assertEqual(w.text(), "A title\nnext line")

    def test_lists_toggle_on_every_selected_line(self):
        w = FakeWindow("one\ntwo\nthree")
        w.select(0, 13)
        w.toggle_list("bullet")
        self.assertEqual(w.text(), "- one\n- two\n- three")
        w.toggle_list("bullet")
        self.assertEqual(w.text(), "one\ntwo\nthree")
        w.select(0, 13)
        w.toggle_list("number")
        self.assertEqual(w.text(), "1. one\n2. two\n3. three")

    def test_block_quote(self):
        w = FakeWindow("one\ntwo")
        w.select(0, 7)
        w.toggle_quote()
        self.assertEqual(w.text(), "> one\n> two")
        w.toggle_quote()
        self.assertEqual(w.text(), "one\ntwo")

    def test_link_from_a_selected_word_and_from_a_selected_address(self):
        w = FakeWindow("see this")
        w.select(4, 8)
        w.insert_link()
        self.assertEqual(w.text(), "see [this](url)")
        w = FakeWindow("https://example.com")
        w.select(0, 19)
        w.insert_link()
        self.assertEqual(w.text(), "[](https://example.com)")


@unittest.skipUnless(IS_GTK4, "these tests are for the GTK 4 version")
class SmartEnterAndTab(unittest.TestCase):
    def test_enter_continues_a_bulleted_list(self):
        w = FakeWindow("- one")
        w.cursor_at(5)
        self.assertTrue(w._continue_list())
        self.assertEqual(w.text(), "- one\n- ")

    def test_enter_numbers_the_next_item(self):
        w = FakeWindow("1. one")
        w.cursor_at(6)
        w._continue_list()
        self.assertEqual(w.text(), "1. one\n2. ")

    def test_enter_on_an_empty_item_ends_the_list(self):
        w = FakeWindow("- one\n- ")
        w.cursor_at(8)
        w._continue_list()
        self.assertEqual(w.text(), "- one\n")

    def test_enter_continues_a_quote_and_a_task(self):
        w = FakeWindow("> quoted")
        w.cursor_at(8)
        w._continue_list()
        self.assertEqual(w.text(), "> quoted\n> ")
        w = FakeWindow("- [x] done")
        w.cursor_at(10)
        w._continue_list()
        self.assertEqual(w.text(), "- [x] done\n- [ ] ")

    def test_enter_in_plain_text_is_left_to_the_editor(self):
        w = FakeWindow("just text")
        w.cursor_at(9)
        self.assertFalse(w._continue_list())

    def test_tab_indents_and_shift_tab_outdents_a_list_item(self):
        w = FakeWindow("- one")
        w.cursor_at(3)
        self.assertTrue(w._tab(forward=True))
        self.assertEqual(w.text(), "    - one")
        w._tab(forward=False)
        self.assertEqual(w.text(), "- one")

    def test_tab_in_plain_text_is_left_to_the_editor(self):
        w = FakeWindow("just text")
        w.cursor_at(2)
        self.assertFalse(w._tab(forward=True))

    def test_tab_moves_between_table_cells_and_skips_the_rule_row(self):
        text = "| a | b |\n|---|---|\n| 1 | 2 |"
        w = FakeWindow(text)
        w.cursor_at(2)                       # in cell "a"
        w._tab(forward=True)
        self.assertEqual(w.cursor(), 6)      # start of cell "b"
        w._tab(forward=True)
        self.assertEqual(w.cursor(), 22)     # start of "1", on the row below the rule


@unittest.skipUnless(IS_GTK4, "these tests are for the GTK 4 version")
class Tables(unittest.TestCase):
    def test_tidy_table_lines_up_the_cursors_table_only(self):
        text = "|a|b|\n|-|-|\n|long cell|x|\n\n|c|d|\n|-|-|"
        w = FakeWindow(text)
        w.cursor_at(2)
        w.tidy_table()
        self.assertEqual(w.text().split("\n\n")[0],
                         "| a         | b   |\n| --------- | --- |\n| long cell | x   |")
        self.assertEqual(w.text().split("\n\n")[1], "|c|d|\n|-|-|")   # the other table untouched

    def test_tidy_table_outside_a_table_says_so(self):
        w = FakeWindow("no table here")
        w.tidy_table()
        self.assertEqual(w.text(), "no table here")
        self.assertTrue(w.messages)

    def test_tidy_all_tables(self):
        w = FakeWindow("|a|b|\n|-|-|\n\ntext\n\n|c|d|\n|-|-|")
        w.tidy_all_tables()
        self.assertEqual(w.text(), "| a   | b   |\n| --- | --- |\n\ntext\n\n| c   | d   |\n| --- | --- |")
        self.assertEqual(w.messages[-1], "Tidied 2 tables")


@unittest.skipUnless(IS_GTK4, "these tests are for the GTK 4 version")
class Footnotes(unittest.TestCase):
    def test_insert_footnote_adds_the_reference_and_its_note(self):
        w = FakeWindow("A claim.")
        w.cursor_at(8)
        w.insert_footnote()
        self.assertEqual(w.text(), "A claim.[^1]\n\n[^1]: ")

    def test_inserting_between_footnotes_renumbers_the_later_ones(self):
        w = FakeWindow("One.[^1] Two.[^2]\n\n[^1]: First.\n\n[^2]: Second.")
        w.cursor_at(4)
        w.insert_footnote()
        text = w.text()
        self.assertTrue(text.startswith("One.[^1][^2] Two.[^3]"), text)
        self.assertIn("[^3]: Second.", text)

    def test_with_keep_in_order_off_the_new_number_is_the_next_free_one(self):
        w = FakeWindow("One.[^1] Two.[^2]\n\n[^1]: First.\n\n[^2]: Second.", keep_in_order=False)
        w.cursor_at(4)
        w.insert_footnote()
        self.assertIn("One.[^3]", w.text())

    def test_renumber_puts_footnotes_in_reading_order(self):
        w = FakeWindow("A.[^2] B.[^1]\n\n[^1]: Second.\n\n[^2]: First.")
        w.renumber_footnotes()
        self.assertEqual(w.text(), "A.[^1] B.[^2]\n\n[^1]: First.\n[^2]: Second.")
        self.assertIn("Renumbered 2 footnotes", w.messages[-1])

    def test_renumber_refuses_when_a_number_is_repeated(self):
        text = "A.[^1] B.[^1]\n\n[^1]: One.\n\n[^1]: Two."
        w = FakeWindow(text)
        w.renumber_footnotes()
        self.assertEqual(w.text(), text)
        self.assertEqual(w.errors, ["Footnotes can’t be renumbered yet"])

    def test_a_repeated_number_can_be_split_into_a_new_footnote(self):
        w = FakeWindow("A.[^1] B.[^1]\n\n[^1]: One.")
        w.split_repeat("1")
        self.assertIn("B.[^2]", w.text())
        self.assertIn("[^2]: ", w.text())

    def test_problems_are_counted_for_the_status_bar(self):
        class Button:
            label, visible = "", False
            def set_label(self, label): self.label = label
            def set_visible(self, on): self.visible = on
        w = FakeWindow("A.[^1] B.[^3]\n\n[^1]: One.\n\n[^3]: Three.")
        w.footnote_btn = Button()
        w.update_footnote_problems()
        self.assertTrue(w.footnote_btn.visible)
        self.assertIn("footnote issue", w.footnote_btn.label)


if __name__ == "__main__":
    unittest.main()


@unittest.skipUnless(IS_GTK4, "these tests are for the GTK 4 version")
class FootnoteMessageTests(unittest.TestCase):
    """The footnote warnings say which footnote is wrong, in plain words."""

    def test_order_message_is_short(self):
        self.assertIsNotNone(galley.footnote_order_problem("A[^1] B[^2] C[^7] D[^3]"))
        self.assertEqual(galley.footnote_problem_text("order", "7", 3),
                         "Footnotes are out of order. Renumber?")

    def test_in_order_gives_none(self):
        self.assertIsNone(galley.footnote_order_problem("A[^1] B[^2] C[^2]"))


@unittest.skipUnless(IS_GTK4, "these tests are for the GTK 4 version")
class MissingNoteTests(unittest.TestCase):
    """A reference typed by hand gets an empty note with the others."""

    def test_missing_note_is_added_with_the_others(self):
        text = "A[^1] B[^2] C[^3]\n\n[^1]: one\n\n[^2]: two\n"
        new, added = galley.add_missing_notes(text)
        self.assertEqual(added, ["3"])
        self.assertIn("[^2]: two\n[^3]: \n", new)
        self.assertEqual(galley.footnote_problems(new), [])

    def test_nothing_added_when_all_have_notes(self):
        text = "A[^1]\n\n[^1]: one\n"
        self.assertEqual(galley.add_missing_notes(text), (text, []))

    def test_code_is_left_alone(self):
        text = "Use `[^9]` to cite.\n"
        self.assertEqual(galley.add_missing_notes(text), (text, []))

    def test_renumber_makes_the_missing_note(self):
        text = "A[^1] B[^2] C[^7] D[^3]\n\n[^1]: a\n\n[^2]: b\n\n[^3]: c"
        new = galley.renumbered_footnotes(text)
        self.assertIn("[^3]: \n", new)
        self.assertIn("[^4]: c", new)
        self.assertEqual(galley.footnote_problems(new), [])
