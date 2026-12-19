import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_keyboard_usability  # noqa: F401  (stubs cv2 when it's missing)

from src.shared.keyboard import VirtualKeyboard

FRAME = (720, 1280, 3)


def type_text(kb, text):
    for ch in text:
        if ch == " ":
            kb.handle_key_action(kb.SPACE)
        elif ch == "\n":
            kb.handle_key_action(kb.ENTER)
        else:
            kb.handle_key_action(ch.upper())


class TestCaretEditing(unittest.TestCase):

    def test_caret_follows_typing_by_default(self):
        kb = VirtualKeyboard()
        type_text(kb, "abc")
        self.assertEqual(kb.get_cursor_index(), 3)

    def test_typing_inserts_at_caret(self):
        kb = VirtualKeyboard()
        type_text(kb, "ac")
        kb.cursor = 1
        type_text(kb, "b")
        self.assertEqual(kb.typed_text, "abc")
        self.assertEqual(kb.get_cursor_index(), 2)

    def test_space_and_enter_insert_at_caret(self):
        kb = VirtualKeyboard()
        type_text(kb, "ab")
        kb.cursor = 1
        kb.handle_key_action(kb.SPACE)
        kb.handle_key_action(kb.ENTER)
        self.assertEqual(kb.typed_text, "a \nb")

    def test_backspace_deletes_before_caret(self):
        kb = VirtualKeyboard()
        type_text(kb, "abc")
        kb.cursor = 2
        kb.handle_key_action(kb.BKSP)
        self.assertEqual(kb.typed_text, "ac")
        self.assertEqual(kb.get_cursor_index(), 1)

    def test_backspace_at_start_does_nothing(self):
        kb = VirtualKeyboard()
        type_text(kb, "abc")
        kb.cursor = 0
        kb.handle_key_action(kb.BKSP)
        self.assertEqual(kb.typed_text, "abc")

    def test_clear_resets_caret(self):
        kb = VirtualKeyboard()
        type_text(kb, "abc")
        kb.cursor = 1
        kb.handle_key_action(kb.CLEAR)
        type_text(kb, "x")
        self.assertEqual(kb.typed_text, "x")
        self.assertEqual(kb.get_cursor_index(), 1)


class TestCaretPlacement(unittest.TestCase):

    def setUp(self):
        self.kb = VirtualKeyboard()
        type_text(self.kb, "hello world")
        self.box = next(
            k for k in self.kb.get_keys(FRAME) if k["label"] == self.kb.TEXT_BOX
        )
        self.first_row_y = self.box["y"] + 18

    def x_after(self, chars):
        line = self.kb.typed_text
        return self.kb.text_x(line, chars, self.box["x"], self.box["x"] + self.box["width"])

    def point_at(self, x, y, pointing=True):
        self.kb.get_hovered_key((x, y), FRAME)
        self.kb.follow_finger(pointing)

    def test_caret_follows_the_pointing_finger(self):
        for chars in (2, 7, 4):
            self.point_at(self.x_after(chars), self.first_row_y)
            self.assertEqual(self.kb.get_cursor_index(), chars)

    def test_caret_stays_when_the_hand_opens_or_leaves_the_box(self):
        self.point_at(self.x_after(4), self.first_row_y)
        self.point_at(self.x_after(8), self.first_row_y, pointing=False)
        self.assertEqual(self.kb.get_cursor_index(), 4)
        self.point_at(self.x_after(8), 400)
        self.assertEqual(self.kb.get_cursor_index(), 4)
        self.kb.get_hovered_key(None, FRAME)
        self.kb.follow_finger(True)
        self.assertEqual(self.kb.get_cursor_index(), 4)

    def test_caret_does_not_move_behind_a_modal(self):
        self.kb.open_modal(self.kb.settings_modal)
        self.point_at(self.x_after(4), self.first_row_y)
        self.assertEqual(self.kb.get_cursor_index(), len("hello world"))

    def test_text_does_not_scroll_under_the_finger(self):
        self.kb.typed_text = "one\ntwo\nthree\nfour\nfive"
        self.kb.cursor = 1  # Scrolled up to the first lines
        second_row_y = self.first_row_y + self.kb.text_line_height
        for _ in range(5):
            self.point_at(self.box["x"] + 2, second_row_y)
            self.assertEqual(self.kb.get_cursor_index(), 4)  # Start of "two"

    def test_pointing_places_caret_between_letters(self):
        x = (self.x_after(5) + self.x_after(6)) // 2 - 1  # just left of mid-space
        self.point_at(x, self.first_row_y)
        self.assertEqual(self.kb.get_cursor_index(), 5)
        type_text(self.kb, ",")
        self.assertEqual(self.kb.typed_text, "hello, world")

    def test_pointing_at_left_edge_puts_caret_at_start(self):
        self.point_at(self.box["x"] + 2, self.first_row_y)
        self.assertEqual(self.kb.get_cursor_index(), 0)

    def test_pointing_past_the_end_follows_new_text_again(self):
        self.kb.cursor = 2
        self.point_at(self.box["x"] + self.box["width"] - 5, self.first_row_y)
        self.assertIsNone(self.kb.cursor)
        self.assertEqual(self.kb.get_cursor_index(), len(self.kb.typed_text))

    def test_pressing_text_box_shows_keyboard_but_keeps_caret(self):
        self.assertFalse(self.kb.keyboard_visible)
        self.kb.cursor = 7
        self.kb.get_hovered_key((self.box["x"] + 5, self.first_row_y), FRAME)
        self.kb.press(self.box)
        self.assertTrue(self.kb.keyboard_visible)
        self.assertEqual(self.kb.get_cursor_index(), 7)


class TestTextLayoutIndices(unittest.TestCase):

    def test_layout_starts_match_text(self):
        kb = VirtualKeyboard()
        kb.typed_text = "first line\n\nthird " + "word " * 40
        for line, start in kb.get_text_layout(max_width=300):
            self.assertEqual(kb.typed_text[start:start + len(line)], line)

    def test_view_scrolls_up_to_caret(self):
        kb = VirtualKeyboard()
        kb.typed_text = "one\ntwo\nthree\nfour"
        _, _, first, max_lines = kb.get_text_view(FRAME[1])
        self.assertEqual(first, 4 - max_lines)  # Latest lines by default
        kb.cursor = 1  # Inside "one"
        _, _, first, _ = kb.get_text_view(FRAME[1])
        self.assertEqual(first, 0)


if __name__ == "__main__":
    unittest.main()
