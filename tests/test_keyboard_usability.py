import sys
import types
import unittest
from pathlib import Path

# Stub cv2 for environments where OpenCV isn't installed for unit tests.
try:
    import cv2  # noqa: F401
except Exception:
    cv2_stub = types.ModuleType("cv2")
    cv2_stub.FONT_HERSHEY_SIMPLEX = 0
    cv2_stub.FILLED = -1
    cv2_stub.LINE_AA = 16
    def _noop(*args, **kwargs):
        return None
    def _text_size(text, font, scale, thickness):
        # Rough deterministic size for layout/wrapping tests.
        return ((max(0, len(str(text))) * 10 * scale, 20 * scale), None)
    cv2_stub.rectangle = _noop
    cv2_stub.putText = _noop
    cv2_stub.getTextSize = _text_size
    cv2_stub.cvtColor = lambda frame, code: frame
    cv2_stub.COLOR_BGR2GRAY = 0
    sys.modules["cv2"] = cv2_stub

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.shared.keyboard import VirtualKeyboard
from src.shared.modal import ConfirmModal


class TestKeyboardUsability(unittest.TestCase):
    def make_keyboard(self):
        return VirtualKeyboard(show_quit_key=True)

    def press(self, kb, label):
        kb.handle_key_action(label)

    def test_enter_inserts_newline_and_preserves_text(self):
        kb = self.make_keyboard()
        for ch in "hi":
            self.press(kb, ch)
        self.press(kb, VirtualKeyboard.ENTER)
        for ch in "there":
            self.press(kb, ch)
        self.assertEqual(kb.typed_text, "hi\nthere")

    def test_backspace_and_clear_still_work_with_multiline(self):
        kb = self.make_keyboard()
        kb.typed_text = "hello\nworld"
        self.press(kb, VirtualKeyboard.BKSP)
        self.assertEqual(kb.typed_text, "hello\nworl")
        self.press(kb, VirtualKeyboard.CLEAR)
        self.assertEqual(kb.typed_text, "")

    def test_shift_capitalizes_next_english_letter_then_resets(self):
        kb = self.make_keyboard()
        self.press(kb, VirtualKeyboard.SHIFT)
        self.assertTrue(kb.shift_active)
        self.press(kb, "a")
        self.assertEqual(kb.typed_text, "A")
        self.assertFalse(kb.shift_active)
        self.press(kb, "b")
        self.assertEqual(kb.typed_text, "Ab")

    def test_shift_does_not_consume_on_special_keys(self):
        kb = self.make_keyboard()
        self.press(kb, VirtualKeyboard.SHIFT)
        self.press(kb, VirtualKeyboard.ENTER)
        self.assertTrue(kb.shift_active)
        self.assertEqual(kb.typed_text, "\n")
        self.press(kb, "c")
        self.assertEqual(kb.typed_text, "\nC")
        self.assertFalse(kb.shift_active)

    def test_shift_with_caps_interaction(self):
        kb = self.make_keyboard()
        kb.caps_lock = True
        self.press(kb, VirtualKeyboard.SHIFT)
        self.press(kb, "a")  # CAPS on + SHIFT => lowercase (XOR)
        self.press(kb, "b")
        self.assertEqual(kb.typed_text, "aB")

    def test_shift_does_not_affect_arabic_or_symbols(self):
        kb = self.make_keyboard()
        self.press(kb, VirtualKeyboard.SHIFT)
        self.assertTrue(kb.shift_active)
        self.press(kb, "ش")
        self.assertEqual(kb.typed_text, "ش")
        # SHIFT should remain active because Arabic letter is not applicable.
        self.assertTrue(kb.shift_active)
        self.press(kb, ".")
        self.assertEqual(kb.typed_text, "ش.")
        self.assertTrue(kb.shift_active)
        self.press(kb, "a")
        self.assertEqual(kb.typed_text, "ش.A")

    def test_copy_copies_full_buffer_and_keeps_text(self):
        kb = self.make_keyboard()
        kb.typed_text = "Hello\nمرحبا"
        captured = {}
        def fake_copy(text):
            captured["text"] = text
            return None
        # Patch the clipboard.copy_text used by keyboard module.
        from src.shared import keyboard as keyboard_module
        original = keyboard_module.copy_text
        keyboard_module.copy_text = fake_copy
        try:
            ok = kb.copy_typed_text()
        finally:
            keyboard_module.copy_text = original
        self.assertTrue(ok)
        self.assertEqual(captured["text"], "Hello\nمرحبا")
        self.assertEqual(kb.typed_text, "Hello\nمرحبا")
        self.assertEqual(kb.copy_feedback, "Copied!")

    def test_copy_failure_is_handled(self):
        kb = self.make_keyboard()
        kb.typed_text = "keep me"
        from src.shared import keyboard as keyboard_module
        from src.shared.clipboard import ClipboardError
        original = keyboard_module.copy_text
        def fail(_text):
            raise ClipboardError("no clipboard")
        keyboard_module.copy_text = fail
        try:
            ok = kb.copy_typed_text()
        finally:
            keyboard_module.copy_text = original
        self.assertFalse(ok)
        self.assertEqual(kb.typed_text, "keep me")
        self.assertEqual(kb.copy_feedback, "Copy failed")

    def test_non_repeatable_special_keys_do_not_repeat(self):
        kb = self.make_keyboard()
        # Simulate held pinch on SHIFT: first press toggles on.
        kb.update_key_press({"label": VirtualKeyboard.SHIFT}, True)
        first = kb.shift_active
        # Time passes beyond repeat interval but key should not repeat.
        kb.next_repeat_time = 0
        kb.update_key_press({"label": VirtualKeyboard.SHIFT}, True)
        self.assertEqual(kb.shift_active, first)

    def test_get_text_lines_preserves_newlines(self):
        kb = self.make_keyboard()
        kb.typed_text = "line1\nline2\n\nline4"
        self.assertEqual(kb.get_text_lines(), ["line1", "line2", "", "line4"])


if __name__ == "__main__":
    unittest.main()
