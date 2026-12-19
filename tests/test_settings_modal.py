import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_keyboard_usability  # noqa: F401  (stubs cv2 when it's missing)

from src.shared.keyboard import VirtualKeyboard
from src.shared.modal import SettingsModal


class TestSettingsModal(unittest.TestCase):

    def open_settings(self):
        kb = VirtualKeyboard()
        kb.handle_key_action(VirtualKeyboard.SETTINGS)
        return kb

    def test_settings_key_opens_the_modal(self):
        kb = self.open_settings()
        self.assertIs(kb.active_modal, kb.settings_modal)

    def test_dwell_buttons_change_dwell_time_and_keep_modal_open(self):
        kb = self.open_settings()
        start = kb.dwell_time
        kb.handle_key_action(SettingsModal.DWELL_UP)
        self.assertAlmostEqual(kb.dwell_time, start + 0.1)
        kb.handle_key_action(SettingsModal.DWELL_DOWN)
        kb.handle_key_action(SettingsModal.DWELL_DOWN)
        self.assertAlmostEqual(kb.dwell_time, start - 0.1)
        self.assertIs(kb.active_modal, kb.settings_modal)

    def test_dwell_time_is_clamped(self):
        kb = self.open_settings()
        for _ in range(50):
            kb.handle_key_action(SettingsModal.DWELL_UP)
        self.assertAlmostEqual(kb.dwell_time, SettingsModal.DWELL_MAX)
        for _ in range(50):
            kb.handle_key_action(SettingsModal.DWELL_DOWN)
        self.assertAlmostEqual(kb.dwell_time, SettingsModal.DWELL_MIN)

    def test_metrics_toggle_and_done_closes(self):
        kb = self.open_settings()
        self.assertTrue(kb.show_metrics)
        kb.handle_key_action(SettingsModal.METRICS)
        self.assertFalse(kb.show_metrics)
        kb.handle_key_action(SettingsModal.DONE)
        self.assertIsNone(kb.active_modal)
        self.assertFalse(kb.show_metrics)

    def test_gestures_toggle(self):
        kb = self.open_settings()
        self.assertTrue(kb.gestures_enabled)
        kb.handle_key_action(SettingsModal.GESTURES)
        self.assertFalse(kb.gestures_enabled)
        keys = kb.get_keys((720, 1280, 3))
        button = next(k for k in keys if k["label"] == SettingsModal.GESTURES)
        self.assertEqual(button["text"], "OFF")
        self.assertIs(kb.active_modal, kb.settings_modal)
        self.assertFalse(kb.is_repeatable_key(SettingsModal.GESTURES))

    def test_settings_buttons_fit_in_frame_and_dont_overlap(self):
        kb = self.open_settings()
        keys = kb.get_keys((720, 1280, 3))
        for k in keys:
            self.assertGreaterEqual(k["y"], 0)
            self.assertLessEqual(k["y"] + k["height"], 720)
        for i, a in enumerate(keys):
            for b in keys[i + 1:]:
                apart = (
                    a["x"] + a["width"] <= b["x"] or b["x"] + b["width"] <= a["x"]
                    or a["y"] + a["height"] <= b["y"] or b["y"] + b["height"] <= a["y"]
                )
                self.assertTrue(apart, (a["label"], b["label"]))

    def test_enter_shortcut_presses_done(self):
        kb = self.open_settings()
        kb.close_settings()
        self.assertIsNone(kb.active_modal)

    def test_enter_shortcut_leaves_other_modals_alone(self):
        kb = VirtualKeyboard()
        kb.handle_key_action(VirtualKeyboard.QUIT)
        kb.close_settings()
        self.assertIs(kb.active_modal, kb.quit_modal)
        self.assertFalse(kb.quit_requested)

    def test_settings_key_is_in_the_layout(self):
        kb = VirtualKeyboard()
        labels = [k["label"] for k in kb.get_keys((720, 1280, 3))]
        self.assertIn(VirtualKeyboard.SETTINGS, labels)

    def test_mode_buttons_select_that_mode_and_keep_modal_open(self):
        kb = self.open_settings()
        for mode in (VirtualKeyboard.DEPTH_MODE, VirtualKeyboard.DWELL_MODE,
                     VirtualKeyboard.PINCH_MODE):
            kb.handle_key_action(SettingsModal.mode_label(mode))
            self.assertEqual(kb.mode, mode)
        self.assertIs(kb.active_modal, kb.settings_modal)

    def test_pressing_active_mode_keeps_it(self):
        kb = self.open_settings()
        kb.handle_key_action(SettingsModal.mode_label(VirtualKeyboard.PINCH_MODE))
        self.assertEqual(kb.mode, VirtualKeyboard.PINCH_MODE)

    def test_only_active_mode_button_is_lit(self):
        kb = self.open_settings()
        kb.handle_key_action(SettingsModal.mode_label(VirtualKeyboard.DWELL_MODE))
        keys = kb.get_keys((720, 1280, 3))
        lit = [k["text"] for k in keys
               if SettingsModal.is_mode_button(k["label"]) and k["color"] == (0, 255, 0)]
        self.assertEqual(lit, [VirtualKeyboard.DWELL_MODE])

    def test_m_shortcut_still_cycles(self):
        kb = VirtualKeyboard()
        kb.toggle_mode()
        self.assertEqual(kb.mode, VirtualKeyboard.DWELL_MODE)
        kb.toggle_mode()
        self.assertEqual(kb.mode, VirtualKeyboard.DEPTH_MODE)
        kb.toggle_mode()
        self.assertEqual(kb.mode, VirtualKeyboard.PINCH_MODE)

    def test_mode_is_not_a_keyboard_key_anymore(self):
        kb = VirtualKeyboard()
        labels = [k["label"] for k in kb.get_keys((720, 1280, 3))]
        self.assertNotIn(VirtualKeyboard.MODE, labels)

    def test_toggle_and_settings_key_do_not_repeat(self):
        kb = VirtualKeyboard()
        self.assertFalse(kb.is_repeatable_key(SettingsModal.METRICS))
        for mode in SettingsModal.MODES:
            self.assertFalse(kb.is_repeatable_key(SettingsModal.mode_label(mode)))
        self.assertFalse(kb.is_repeatable_key(VirtualKeyboard.SETTINGS))
        self.assertTrue(kb.is_repeatable_key(SettingsModal.DWELL_UP))


if __name__ == "__main__":
    unittest.main()
