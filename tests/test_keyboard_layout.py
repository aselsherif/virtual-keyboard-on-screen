import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_keyboard_usability  # noqa: F401  (stubs cv2 when it's missing)

from src.shared.keyboard import VirtualKeyboard

FRAME = (720, 1280, 3)


def overlaps(a, b):
    return not (
        a["x"] + a["width"] <= b["x"] or b["x"] + b["width"] <= a["x"]
        or a["y"] + a["height"] <= b["y"] or b["y"] + b["height"] <= a["y"]
    )


class TestKeyboardLayout(unittest.TestCase):

    def keys(self, numpad=False):
        kb = VirtualKeyboard()
        kb.keyboard_visible = True
        kb.numpad_visible = numpad
        return kb, kb.get_keys(FRAME)

    def test_keyboard_is_horizontally_centered(self):
        kb, _ = self.keys()
        start_x, _ = kb.get_origin(FRAME)
        right = start_x + kb.get_keyboard_width()
        self.assertLessEqual(abs(start_x - (FRAME[1] - right)), 1)

    def test_keys_stay_above_bottom_strip(self):
        for numpad in (False, True):
            kb, keys = self.keys(numpad)
            lowest = max(k["y"] + k["height"] for k in keys)
            self.assertEqual(lowest, FRAME[0] - kb.bottom_reserve)

    def test_bottom_strip_fits_mode_and_two_hints(self):
        # pipeline: 20 px margin, 38 px boxes, 10 px gaps; keyboard panel
        # pads 15 px below the keys
        kb = VirtualKeyboard()
        stack = 20 + 3 * 38 + 2 * 10
        self.assertLessEqual(stack, kb.bottom_reserve - kb.panel_padding)

    def test_no_keys_overlap_with_numpad_open(self):
        _, keys = self.keys(numpad=True)
        for i, a in enumerate(keys):
            for b in keys[i + 1:]:
                self.assertFalse(overlaps(a, b), (a["label"], b["label"]))

    def test_numpad_sits_between_letters_and_icon_column(self):
        kb, keys = self.keys(numpad=True)
        start_x, _ = kb.get_origin(FRAME)
        numpad = kb.get_numpad_keys(start_x, kb.get_origin(FRAME)[1])
        letters_right = start_x + kb.get_keyboard_width()
        self.assertGreater(min(k["x"] for k in numpad), letters_right)
        self.assertLess(
            max(k["x"] + k["width"] for k in numpad), kb.get_side_x(FRAME[1])
        )

    def test_icon_column_order(self):
        kb, keys = self.keys()
        side_x = kb.get_side_x(FRAME[1])
        column = sorted(
            (k for k in keys if k["x"] == side_x and k["label"] != kb.QUIT),
            key=lambda k: k["y"],
        )
        self.assertEqual(
            [k["label"] for k in column],
            [kb.KEYBOARD, kb.COPY, kb.CLEAR, kb.SETTINGS]
        )

    # --- keyboard visibility ---

    def test_keyboard_hidden_by_default(self):
        kb = VirtualKeyboard()
        labels = {k["label"] for k in kb.get_keys(FRAME)}
        self.assertFalse(kb.keyboard_visible)
        self.assertNotIn("Q", labels)
        self.assertNotIn(kb.SPACE, labels)
        self.assertNotIn(kb.LANG, labels)
        # Still reachable: the icon column and the text box
        self.assertTrue(
            {kb.KEYBOARD, kb.COPY, kb.CLEAR, kb.SETTINGS, kb.TEXT_BOX} <= labels
        )

    def test_keyboard_button_toggles_visibility(self):
        kb = VirtualKeyboard()
        kb.handle_key_action(kb.KEYBOARD)
        self.assertTrue(kb.keyboard_visible)
        self.assertIn("Q", {k["label"] for k in kb.get_keys(FRAME)})
        kb.handle_key_action(kb.KEYBOARD)
        self.assertFalse(kb.keyboard_visible)

    def test_pressing_text_box_shows_keyboard(self):
        kb = VirtualKeyboard()
        box = next(k for k in kb.get_keys(FRAME) if k["label"] == kb.TEXT_BOX)
        point = (box["x"] + box["width"] // 2, box["y"] + box["height"] // 2)
        self.assertEqual(kb.get_hovered_key(point, FRAME)["label"], kb.TEXT_BOX)
        kb.press(box)
        self.assertTrue(kb.keyboard_visible)
        self.assertEqual(kb.typed_text, "")

    def test_text_box_is_a_key_while_keyboard_shows(self):
        # Pressing it then just moves the caret
        kb, keys = self.keys()
        self.assertIn(kb.TEXT_BOX, [k["label"] for k in keys])

    def test_showing_keyboard_guards_next_press(self):
        kb = VirtualKeyboard()
        kb.handle_key_action(kb.KEYBOARD)
        self.assertTrue(kb.wait_for_release)

    def test_hidden_keyboard_keeps_numpad_closed_on_screen(self):
        kb = VirtualKeyboard()
        kb.numpad_visible = True
        self.assertNotIn("7", {k["label"] for k in kb.get_keys(FRAME)})

    def test_space_row_still_matches_letter_width(self):
        kb, keys = self.keys()
        space_row_y = max(k["y"] for k in keys)
        row = [k for k in keys if k["y"] == space_row_y]
        left = min(k["x"] for k in row)
        right = max(k["x"] + k["width"] for k in row)
        self.assertNotIn(kb.COPY, [k["label"] for k in row])
        self.assertEqual(right - left, kb.get_keyboard_width())

    def test_numpad_toggle_guards_next_press(self):
        kb = VirtualKeyboard()
        kb.handle_key_action(VirtualKeyboard.NUMPAD)
        self.assertTrue(kb.wait_for_release)


if __name__ == "__main__":
    unittest.main()
