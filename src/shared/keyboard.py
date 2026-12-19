
import cv2
import math
import time
import unicodedata

from src.shared import drawing
from src.shared.modal import ConfirmModal, SettingsModal
from src.shared.clipboard import ClipboardError, copy_text

class VirtualKeyboard:

    BKSP = "BKSP"
    SPACE = "SPACE"
    CLEAR = "CLEAR"
    CAPS = "CAPS"
    SHIFT = "SHIFT"
    ENTER = "ENTER"
    MODE = "MODE"
    QUIT = "QUIT"
    NUMPAD = "NUMPAD"
    LANG = "LANG"
    COPY = "COPY"
    SETTINGS = "SETTINGS"
    KEYBOARD = "KEYBOARD"  # Show/hide the keyboard
    TEXT_BOX = "TEXT_BOX"  # The text area: pressing it shows the keyboard

    # Text shown on keys whose label differs from their name
    DISPLAY_LABELS = {
        MODE: "MODE (M)",
        QUIT: "X (Q)",
        LANG: "EN/AR (L)",
        ENTER: "ENTER",
        SHIFT: "SHIFT",
        COPY: "COPY",
    }

    # Keyboard languages
    ENGLISH = "EN"
    ARABIC = "AR"

    ENGLISH_ROWS = [
        list("QWERTYUIOP[]"),
        list("ASDFGHJKL;'"),
        list("ZXCVBNM,./"),
    ]

    ARABIC_ROWS = [
        list("ضصثقفغعهخحجد"),
        list("شسيبلاتنمكط"),
        ["ئ", "ء", "ؤ", "ر", "لا", "ا", "ى", "ة", "و", "ز", "ظ"],
    ]

    # Activation modes
    PINCH_MODE = "PINCH"  # Point at a key, then pinch to press
    DWELL_MODE = "DWELL"  # Hold the finger on a key to press
    DEPTH_MODE = "DEPTH"  # Move index finger toward camera to press

    def __init__(self, show_quit_key=True):
        self.key_width = 60
        self.key_height = 60
        self.gap = 10
        # Hidden until the KEYBOARD button or the text box is pressed
        self.keyboard_visible = False
        # Icon buttons (KEYBOARD, COPY, CLEAR, SETTINGS) on the right edge
        self.side_key_size = 50
        # Translucent gray panel behind the keys (BGR, 0..1 opacity)
        self.panel_color = (128, 128, 128)
        self.panel_opacity = 0.4
        self.panel_padding = 15
        self.typed_text = ""
        # Caret (where typing goes) as an index into typed_text;
        # None means "at the end", so it follows newly typed text
        self.cursor = None
        # Last finger position and frame size seen by get_hovered_key,
        # used to move the caret to the finger
        self.last_finger_position = None
        self.last_frame_shape = None
        # While the caret follows the finger: the first visible text line,
        # kept still so the text doesn't scroll under the finger
        self.follow_first_line = None
        # Text box look (shared by drawing and caret placement)
        self.text_font = cv2.FONT_HERSHEY_SIMPLEX
        self.text_scale = 0.8
        self.text_thickness = 2
        self.text_padding = 10
        self.text_line_height = 28
        self.caps_lock = False  # Lowercase by default
        # One-shot SHIFT: capitalizes next applicable English letter only.
        self.shift_active = False
        # Brief on-screen feedback after COPY.
        self.copy_feedback = ""
        self.copy_feedback_until = 0.0
        self.copy_feedback_duration = 1.5
        self.quit_requested = False
        # Settings (changed from the settings modal)
        self.show_metrics = True
        # Two open palms show the keyboard; a thumb up confirms a
        # modal or hides the keyboard
        self.gestures_enabled = True
        # The web app has no window to close, so it hides X (Q)
        self.show_quit_key = show_quit_key

        # Confirmation modals (only one can be open at a time)
        self.active_modal = None
        self.quit_modal = ConfirmModal(
            title="Close the app?",
            confirm_text="QUIT",
            on_confirm=self.request_quit
        )
        self.settings_modal = SettingsModal(self)
        self.wait_for_release = False  # Pinch must be released first
        self.numpad_visible = False

        # Key repetition settings
        self.initial_delay = 1.0  # Wait 1 second
        self.repeat_interval = 0.2  # Repeat every 200 ms

        # Current key repetition state
        self.current_key = None
        self.next_repeat_time = None

        # Activation mode
        self.mode = self.PINCH_MODE
        # Depth mode state (press event handled in update()).
        self.depth_press_active = False
        self.depth_pressed_key = None

        # Dwell settings and state
        self.dwell_time = 0.8  # Hold 800 ms on a key to press it
        self.dwell_key = None
        self.dwell_start_time = None
        self.dwell_fired = False
        self.last_hovered_label = None

        # Active (pressed) effect
        self.press_flash_time = 0.2  # Keep a pressed key filled 200 ms
        self.pressed_key = None
        self.pressed_time = None

        # Layout: the keyboard sits bottom-center, above a strip kept free
        # for the metrics bar (bottom-left) and the mode/hint stack
        # (bottom-right: up to 3 boxes of 38 px + gaps + 20 px margin)
        self.bottom_reserve = 180
        self.side_margin = 20
        self.numpad_gap = 40  # Between the letters and the numpad

        # Current keyboard language
        self.language = self.ENGLISH
        self.rows = self.ENGLISH_ROWS

        self.numpad_rows = [
            list("789"),
            list("456"),
            list("123"),
        ]

    def get_keyboard_width(self):
        """Width of the letter rows, using the widest language so the
        layout doesn't move when switching language."""

        longest_row = max(
            len(rows[0]) for rows in (self.ENGLISH_ROWS, self.ARABIC_ROWS)
        )
        return longest_row * (self.key_width + self.gap) - self.gap

    def get_numpad_width(self):
        return 3 * (self.key_width + self.gap) - self.gap

    def get_origin(self, frame_shape):
        """Top-left (x, y) of the letter rows.

        Bottom: the SPACE row ends just above the reserved bottom strip.
        Horizontal: centered on screen. With the numpad open, the letters
        and numpad are moved together so the numpad stays left of the
        icon column.
        """

        height, width, _ = frame_shape
        step = self.key_height + self.gap
        block_height = 3 * step + self.key_height  # 3 letter rows + SPACE row
        start_y = height - self.bottom_reserve - block_height

        group_width = self.get_keyboard_width()
        if self.numpad_visible:
            group_width += self.numpad_gap + self.get_numpad_width()

        start_x = (width - group_width) // 2
        right_limit = self.get_side_x(width) - self.gap
        start_x = min(start_x, right_limit - group_width)
        start_x = max(start_x, self.side_margin)

        return start_x, start_y

    def get_keys(self, frame_shape):
        height, width, _ = frame_shape

        # While a modal is open, only its buttons exist
        if self.active_modal is not None:
            return self.active_modal.get_keys(width, height)

        start_x, start_y = self.get_origin(frame_shape)

        # The text box is pressable: it shows a hidden keyboard
        keys = [self.get_text_box_key(width)]
        if self.keyboard_visible:
            keys.extend(self.get_layout_keys(start_x, start_y))

        keys.extend(self.get_side_keys(width, start_y))
        if self.show_quit_key:
            keys.append(self.get_quit_key(width))
        return keys


    def get_layout_keys(self, start_x, start_y):
        """Letter rows, SPACE row, numpad and the EN/AR / NUMPAD bar."""

        keys = []

        for row_index, row in enumerate(self.rows):

            row_x = start_x + (row_index * 2) * 25
            y = start_y + row_index * (
                self.key_height + self.gap
            )

            for col_index, label in enumerate(row):

                x = row_x + col_index * (
                    self.key_width + self.gap
                )

                keys.append({
                    "label": label,
                    "x": x,
                    "y": y,
                    "width": self.key_width,
                    "height": self.key_height
                })

        # Special keys row, under the letters and as wide as the top row
        special_y = start_y + 3 * (
            self.key_height + self.gap
        )
        row_width = (
            len(self.rows[0]) * (self.key_width + self.gap) - self.gap
        )
        # Keep total width aligned with the letter rows.
        fixed = 90
        special_keys = [
            (self.SHIFT, fixed),
            (self.CAPS, fixed),
            (self.SPACE, row_width - 4 * fixed - 4 * self.gap),
            (self.ENTER, fixed),
            (self.BKSP, fixed),
        ]

        x = start_x
        for label, key_width in special_keys:
            keys.append({
                "label": label,
                "x": x,
                "y": special_y,
                "width": key_width,
                "height": self.key_height
            })
            x += key_width + self.gap

        if self.numpad_visible:
            keys.extend(self.get_numpad_keys(start_x, start_y))

        keys.extend(self.get_action_bar_keys(start_x, start_y))
        return keys

    def get_text_area_rect(self, width):
        """(x1, y1, x2, y2) of the text box at the top."""
        return 50, 30, self.get_quit_key(width)["x"] - self.gap, 100

    def get_text_box_key(self, width):
        x1, y1, x2, y2 = self.get_text_area_rect(width)
        return {
            "label": self.TEXT_BOX,
            "x": x1,
            "y": y1,
            "width": x2 - x1,
            "height": y2 - y1
        }

    def get_side_x(self, width):
        """Left x of the right-edge icon column (right-aligned with X (Q))."""
        return width - 50 - self.side_key_size

    def get_side_keys(self, width, start_y):
        """KEYBOARD, COPY, CLEAR and SETTINGS icon buttons, stacked on the
        right edge from the action bar's row down. Always shown, so the
        keyboard can be brought back."""

        size = self.side_key_size
        x = self.get_side_x(width)
        y = start_y - self.key_height - self.gap

        keys = []
        for label in (self.KEYBOARD, self.COPY, self.CLEAR, self.SETTINGS):
            keys.append({
                "label": label,
                "x": x,
                "y": y,
                "width": size,
                "height": size
            })
            y += size + self.gap
        return keys

    def get_action_bar_keys(self, start_x, start_y):
        """EN/AR and NUMPAD, centered above the letter rows."""

        bar_keys = [
            (self.LANG, 160),
            (self.NUMPAD, 160),
        ]

        # Center over the widest layout, so the bar doesn't move when
        # switching language (the finger is still on EN/AR)
        keyboard_width = self.get_keyboard_width()
        bar_width = (
            sum(key_width for _, key_width in bar_keys)
            + self.gap * (len(bar_keys) - 1)
        )
        x = start_x + (keyboard_width - bar_width) // 2
        y = start_y - self.key_height - self.gap

        keys = []
        for label, key_width in bar_keys:
            keys.append({
                "label": label,
                "x": x,
                "y": y,
                "width": key_width,
                "height": self.key_height
            })
            x += key_width + self.gap

        return keys

    def get_quit_key(self, width):
        """X (Q) in the top-right corner, next to the text area."""

        return {
            "label": self.QUIT,
            "x": width - 50 - 120,
            "y": 30,
            "width": 120,
            "height": 70
        }

    def open_modal(self, modal):
        self.active_modal = modal
        self.guard_next_press()

    def close_modal(self):
        self.active_modal = None
        self.guard_next_press()

    def close_settings(self):
        """Press DONE on the settings modal, if it's open (Enter shortcut)."""

        if self.active_modal is self.settings_modal:
            self.handle_key_action(SettingsModal.DONE)

    def confirm_or_hide(self):
        """Thumb up: press the open modal's main button (DONE, QUIT).

        With no modal open, hide the keyboard instead.
        """

        if self.active_modal is not None:
            self.handle_key_action(self.active_modal.DEFAULT)
        else:
            self.set_keyboard_visible(False)

    def set_keyboard_visible(self, visible):
        if visible == self.keyboard_visible:
            return
        self.keyboard_visible = visible
        # Keys appear/disappear under the finger: don't let the same
        # pinch/dwell press one of them
        self.guard_next_press()

    def request_quit(self):
        self.quit_requested = True

    def guard_next_press(self):
        """After the layout changes, don't let the same pinch/dwell/depth
        press whatever key is now under the finger."""

        # Pinch/depth: wait until the current gesture is released.
        self.wait_for_release = True
        self.current_key = None
        self.next_repeat_time = None
        self.depth_press_active = False
        self.depth_pressed_key = None

        # Dwell: the finger must move to a key first
        self.dwell_key = None
        self.dwell_start_time = time.monotonic()
        self.dwell_fired = True

    def get_numpad_keys(self, keyboard_x, start_y):
        """Numpad just right of the letter rows, aligned with them."""

        step = self.key_width + self.gap
        start_x = keyboard_x + self.get_keyboard_width() + self.numpad_gap

        keys = []
        for row_index, row in enumerate(self.numpad_rows):
            for col_index, label in enumerate(row):
                keys.append({
                    "label": label,
                    "x": start_x + col_index * step,
                    "y": start_y + row_index * step,
                    "width": self.key_width,
                    "height": self.key_height
                })

        # Bottom row: wide 0 and a dot
        bottom_y = start_y + 3 * step
        keys.append({
            "label": "0",
            "x": start_x,
            "y": bottom_y,
            "width": 2 * step - self.gap,
            "height": self.key_height
        })
        keys.append({
            "label": ".",
            "x": start_x + 2 * step,
            "y": bottom_y,
            "width": self.key_width,
            "height": self.key_height
        })

        return keys

    def update(self, key, is_pinching=False, is_depth_press=False):
        """Press keys using the current activation mode.

        is_depth_press is a one-frame press event (not continuous hold).
        """

        self.last_hovered_label = key["label"] if key else None

        if self.mode == self.DWELL_MODE:
            self.update_dwell(key)
        elif self.mode == self.DEPTH_MODE:
            self.update_depth_press(key, is_depth_press)
        else:
            self.update_key_press(key, is_pinching)

    def is_repeatable_key(self, label):
        """Keys that should repeat while a pinch is held.

        Control/layout keys are not repeatable to avoid accidental toggles
        (e.g. SHIFT flipping while held). Depth mode uses press events and does
        not repeat while held.
        """
        return label not in {
            self.CAPS,
            self.SHIFT,
            self.MODE,
            self.LANG,
            self.NUMPAD,
            self.QUIT,
            self.ENTER,
            self.COPY,
            self.CLEAR,
            self.SETTINGS,
            self.KEYBOARD,
            self.TEXT_BOX,
            # Holding a pinch on -/+ in settings repeats; toggles must not.
            *(SettingsModal.mode_label(mode) for mode in SettingsModal.MODES),
            SettingsModal.METRICS,
            SettingsModal.GESTURES,
            SettingsModal.DONE,
        }

    def update_dwell(self, key):

        current_time = time.monotonic()
        key_label = key["label"] if key else None

        # Moved to another key (or off the keyboard): restart the timer
        if key_label != self.dwell_key:
            self.dwell_key = key_label
            self.dwell_start_time = current_time
            self.dwell_fired = False
            return

        # Each key fires once; move off it to press it again
        if key_label is None or self.dwell_fired:
            return

        if current_time - self.dwell_start_time >= self.dwell_time:
            self.dwell_fired = True
            self.press(key)

    def get_dwell_progress(self):
        """Dwell progress for the hovered key, from 0 to 1."""

        if (
            self.mode != self.DWELL_MODE
            or self.dwell_key is None
            or self.dwell_fired
        ):
            return 0.0

        elapsed = time.monotonic() - self.dwell_start_time
        return min(1.0, elapsed / self.dwell_time)

    def toggle_language(self):

        if self.language == self.ENGLISH:
            self.language = self.ARABIC
            self.rows = self.ARABIC_ROWS
        else:
            self.language = self.ENGLISH
            self.rows = self.ENGLISH_ROWS

        print(f"Keyboard language: {self.language}")

        # Don't let the same pinch/dwell/depth switch the language back.
        self.wait_for_release = True
        self.current_key = None
        self.next_repeat_time = None
        self.depth_press_active = False
        self.depth_pressed_key = None
        self.dwell_key = self.last_hovered_label
        self.dwell_start_time = time.monotonic()
        self.dwell_fired = True

    def toggle_mode(self):
        """Cycle PINCH -> DWELL -> DEPTH (the M shortcut)."""

        if self.mode == self.PINCH_MODE:
            self.set_mode(self.DWELL_MODE)
        elif self.mode == self.DWELL_MODE:
            self.set_mode(self.DEPTH_MODE)
        else:
            self.set_mode(self.PINCH_MODE)

    def set_mode(self, mode):
        """Switch to the given activation mode (no-op if already active)."""

        if mode == self.mode:
            return
        self.mode = mode

        # Reset transient activation state across all modes.
        self.wait_for_release = True
        self.current_key = None
        self.next_repeat_time = None
        self.depth_press_active = False
        self.depth_pressed_key = None

        # The key under the finger (e.g. a settings mode button) must be left
        # before it can be pressed in dwell mode
        self.dwell_key = self.last_hovered_label
        self.dwell_start_time = time.monotonic()
        self.dwell_fired = True

    def update_depth_press(self, key, is_depth_press):
        """Depth mode: one key per press event, then wait for release.

        is_depth_press is emitted by HandTracker only on a released->pressed
        transition. This prevents repeats while the finger stays forward.
        """
        if not is_depth_press:
            return
        if self.wait_for_release:
            return
        if key is None:
            return
        # Press the key currently hovered at press-event time.
        self.press(key)
        self.depth_press_active = True
        self.depth_pressed_key = key

    def sync_depth_release(self, is_pressed):
        """Sync keyboard guard state with tracker depth release state."""
        if self.mode != self.DEPTH_MODE:
            return
        if self.wait_for_release and not is_pressed:
            self.wait_for_release = False
        if not is_pressed:
            self.depth_press_active = False
            self.depth_pressed_key = None
            # Keep PINCH-style state clean if mode was switched mid-press.
            self.current_key = None
            self.next_repeat_time = None

    def update_key_press(self, key, is_pinching):

        current_time = time.monotonic()

        if self.wait_for_release:
            if not is_pinching:
                self.wait_for_release = False
            return

        if not is_pinching or key is None:
            self.current_key = None
            self.next_repeat_time = None
            return

        key_label = key["label"]

        if key_label != self.current_key:

            self.current_key = key_label

            self.press(key)

            self.next_repeat_time = (
                current_time + self.initial_delay
            )

            return

        if not self.is_repeatable_key(key_label):
            return

        if current_time >= self.next_repeat_time:

            self.press(key)

            self.next_repeat_time = (
                current_time + self.repeat_interval
            )


    def press(self, key):
        """Press a key: remember it for the active effect, then act."""

        self.pressed_key = key
        self.pressed_time = time.monotonic()
        self.handle_key_action(key["label"])

    def is_key_active(self, key):
        """Pressed just now, or still held with a pinch."""

        if self.pressed_key is None or key != self.pressed_key:
            return False

        if time.monotonic() - self.pressed_time < self.press_flash_time:
            return True

        return (
            self.mode == self.PINCH_MODE
            and self.current_key == key["label"]
        )

    def is_english_letter(self, label):
        return len(label) == 1 and label.isascii() and label.isalpha()

    def should_uppercase_letter(self, label):
        """SHIFT is one-shot and applies only to applicable English letters.

        Interaction with CAPS uses XOR: CAPS makes letters uppercase by default;
        an active SHIFT inverts that for the next English letter only. This
        matches common keyboard behavior and keeps the two states explicit.
        """
        if not self.is_english_letter(label):
            return False
        return self.caps_lock ^ self.shift_active

    def consume_shift(self):
        self.shift_active = False

    def set_copy_feedback(self, message):
        self.copy_feedback = message
        self.copy_feedback_until = time.monotonic() + self.copy_feedback_duration

    def copy_typed_text(self):
        # Copy the full underlying buffer (including newlines/Arabic).
        try:
            copy_text(self.typed_text)
        except (ClipboardError, OSError, RuntimeError) as exc:
            self.set_copy_feedback("Copy failed")
            print(f"Clipboard copy failed: {exc}")
            return False
        self.set_copy_feedback("Copied!")
        return True

    def handle_key_action(self, key_label):

        # Modal buttons: a closing button closes the modal first, then runs
        # its action (closing first lets an action open another modal)
        if self.active_modal is not None:
            modal = self.active_modal
            if modal.is_button(key_label):
                if modal.closes_on(key_label):
                    self.close_modal()
                modal.handle(key_label)
            return

        match key_label:
            case self.SHIFT:
                # One-shot toggle; does not type and does not consume itself.
                self.shift_active = not self.shift_active

            case self.CAPS:
                self.caps_lock = not self.caps_lock

            case self.SPACE:
                self.insert_text(" ")

            case self.ENTER:
                self.insert_text("\n")

            case self.BKSP:
                self.delete_before_cursor()

            case self.CLEAR:
                self.typed_text = ""
                self.cursor = None

            case self.COPY:
                self.copy_typed_text()

            case self.MODE:
                self.toggle_mode()

            case self.QUIT:
                self.open_modal(self.quit_modal)

            case self.SETTINGS:
                self.open_modal(self.settings_modal)

            case self.KEYBOARD:
                self.set_keyboard_visible(not self.keyboard_visible)

            case self.TEXT_BOX:
                self.set_keyboard_visible(True)

            case self.NUMPAD:
                self.numpad_visible = not self.numpad_visible
                # The keyboard shifts to make room, so don't let the same
                # pinch/dwell press whatever key slid under the finger
                self.guard_next_press()

            case self.LANG:
                self.toggle_language()

            case _:
                # SHIFT only affects the next applicable English alphabetic
                # character. Special keys above intentionally do not consume it.
                if self.is_english_letter(key_label):
                    character = (
                        key_label.upper()
                        if self.should_uppercase_letter(key_label)
                        else key_label.lower()
                    )
                    self.consume_shift()
                else:
                    # Arabic letters, digits, punctuation: preserve as-is.
                    # (Arabic has no case; SHIFT is not consumed.)
                    if len(key_label) == 1 and key_label.isalpha():
                        character = key_label
                    else:
                        character = key_label
                self.insert_text(character)


    # --- Caret ---

    def get_cursor_index(self):
        """The caret as an index into typed_text (0..len)."""
        if self.cursor is None:
            return len(self.typed_text)
        return max(0, min(self.cursor, len(self.typed_text)))

    def insert_text(self, text):
        index = self.get_cursor_index()
        self.typed_text = self.typed_text[:index] + text + self.typed_text[index:]
        if self.cursor is not None:
            self.cursor = index + len(text)

    def delete_before_cursor(self):
        index = self.get_cursor_index()
        if index == 0:
            return
        self.typed_text = self.typed_text[:index - 1] + self.typed_text[index:]
        if self.cursor is not None:
            self.cursor = index - 1

    def follow_finger(self, pointing):
        """Move the caret to the finger while it points at the text box.

        Called every frame. ``pointing`` means only the index finger is open
        (HandTracker.update_pointing). Otherwise the caret stays put.
        """
        index = None
        if (
            pointing
            and self.active_modal is None
            and self.last_finger_position is not None
        ):
            index = self.cursor_index_at(
                self.last_finger_position, self.last_frame_shape[1]
            )

        if index is None:
            self.follow_first_line = None
            return

        if self.follow_first_line is None:
            self.follow_first_line = self.get_text_view(self.last_frame_shape[1])[2]
        # At the very end: follow new text again
        self.cursor = None if index >= len(self.typed_text) else index

    def clear_all(self):
        self.typed_text = ""
        self.cursor = None
        self.current_key = None
        self.next_repeat_time = None
        self.shift_active = False


    def draw_clear_button(self, frame):

        height, width, _ = frame.shape

        x1 = width - 170
        y1 = 30
        x2 = width - 50
        y2 = 100

        cv2.rectangle(
            frame,
            (x1, y1),
            (x2, y2),
            (0, 0, 255),
            2
        )

        cv2.putText(
            frame,
            "CLEAR",
            (x1 + 15, y1 + 43),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.7,
            (0, 0, 255),
            2
        )

        return (x1, y1, x2, y2)

    def get_hovered_key(self, finger_position, frame_shape):

        self.last_finger_position = finger_position
        self.last_frame_shape = frame_shape

        if finger_position is None:
            return None

        finger_x, finger_y = finger_position

        for key in self.get_keys(frame_shape):

            inside_x = (
                key["x"] <= finger_x <=
                key["x"] + key["width"]
            )

            inside_y = (
                key["y"] <= finger_y <=
                key["y"] + key["height"]
            )

            if inside_x and inside_y:
                return key

        return None

    def draw(self, frame, hovered_key=None):

        if self.active_modal is not None:
            self.active_modal.draw_background(frame)
        else:
            self.draw_keyboard_background(frame)

        for key in self.get_keys(frame.shape):

            x = key["x"]
            y = key["y"]
            width = key["width"]
            height = key["height"]

            # The text box draws itself; only show that it's pressable
            if key["label"] == self.TEXT_BOX:
                if hovered_key == key:
                    self.draw_text_box_hover(frame, key)
                continue

            # Active (pressed) effect: filled key, slightly pushed in
            if self.is_key_active(key):
                inset = 4
                cv2.rectangle(
                    frame,
                    (x + inset, y + inset),
                    (x + width - inset, y + height - inset),
                    (0, 255, 255),
                    cv2.FILLED
                )
                text = (
                    key.get("text")
                    or self.get_display_label(key["label"])
                )
                self.draw_key_content(frame, key, text, (40, 40, 40))
                continue

            if (
                (key["label"] == self.CAPS and self.caps_lock)
                or (key["label"] == self.SHIFT and self.shift_active)
                or (key["label"] == self.NUMPAD and self.numpad_visible)
                or (key["label"] == self.KEYBOARD and self.keyboard_visible)
            ):
                color = (0, 255, 0)

            elif hovered_key == key:
                color = (0, 255, 255)

            elif key["label"] == self.QUIT:
                color = (0, 0, 255)

            else:
                # Keys may bring their own color (e.g. modal buttons)
                color = key.get("color", (255, 255, 255))

            # Dwell progress: bar filling the hovered key
            progress = self.get_dwell_progress()

            if hovered_key == key and progress > 0:
                cv2.rectangle(
                    frame,
                    (x, y + height - 10),
                    (x + int(width * progress), y + height),
                    (0, 255, 255),
                    cv2.FILLED
                )

            cv2.rectangle(
                frame,
                (x, y),
                (x + width, y + height),
                color,
                2
            )

            text = key.get("text") or self.get_display_label(key["label"])
            self.draw_key_content(frame, key, text, color)

        if self.active_modal is None:
            # Mode is shown at the bottom-right (pipeline); language and
            # SHIFT/CAPS show on the keys themselves
            self.draw_copy_feedback(frame, 50)

        return frame

    def draw_text_box_hover(self, frame, key):
        """Yellow outline (and dwell bar) on the hovered text box."""

        x1, y1 = key["x"], key["y"]
        x2, y2 = x1 + key["width"], y1 + key["height"]
        cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 255), 3)
        progress = self.get_dwell_progress()
        if progress > 0:
            cv2.rectangle(
                frame,
                (x1, y2 - 8),
                (x1 + int(key["width"] * progress), y2),
                (0, 255, 255),
                cv2.FILLED
            )

    def draw_keyboard_background(self, frame):
        """Translucent gray panel behind the keyboard (and the numpad)."""

        height, width, _ = frame.shape
        start_x, start_y = self.get_origin(frame.shape)

        numpad = (
            self.get_numpad_keys(start_x, start_y)
            if self.numpad_visible and self.keyboard_visible else []
        )
        side = self.get_side_keys(width, start_y)
        own_panel = {(key["x"], key["y"]) for key in numpad + side}
        main = [
            key for key in self.get_keys(frame.shape)
            if key["label"] not in (self.QUIT, self.TEXT_BOX)
            and (key["x"], key["y"]) not in own_panel
        ]

        # Numpad sits right next to the icon column: one shared panel, so the
        # translucent panels don't overlap into a darker strip
        for group in (main, numpad + side):
            if group:
                self.blend_panel(frame, group)

    def blend_panel(self, frame, keys):
        height, width, _ = frame.shape
        pad = self.panel_padding

        x1 = max(min(key["x"] for key in keys) - pad, 0)
        y1 = max(min(key["y"] for key in keys) - pad, 0)
        x2 = min(max(key["x"] + key["width"] for key in keys) + pad, width)
        y2 = min(max(key["y"] + key["height"] for key in keys) + pad, height)
        if x2 <= x1 or y2 <= y1:
            return

        drawing.blend_rect(
            frame, x1, y1, x2, y2, self.panel_color, self.panel_opacity
        )

    def get_display_label(self, label):
        """Letters follow current case state (CAPS XOR one-shot SHIFT)."""

        if self.is_english_letter(label):
            return label.upper() if self.should_uppercase_letter(label) else label.lower()
        if len(label) == 1 and label.isalpha():
            # Arabic/other script letters have no case.
            return label

        return self.DISPLAY_LABELS.get(label, label)

    def draw_key_content(self, frame, key, text, color):
        """Icon keys (settings, copy, clear) show an icon; others text."""

        if key["label"] == self.SETTINGS:
            self.draw_gear(frame, key, color)
        elif key["label"] == self.KEYBOARD:
            self.draw_keyboard_icon(frame, key, color)
        elif key["label"] == self.COPY:
            self.draw_copy_icon(frame, key, color)
        elif key["label"] == self.CLEAR:
            self.draw_trash_icon(frame, key, color)
        else:
            self.draw_label(frame, key, text, color)

    @staticmethod
    def key_center(key):
        return key["x"] + key["width"] // 2, key["y"] + key["height"] // 2

    def draw_keyboard_icon(self, frame, key, color):
        """A small keyboard: outline, two rows of keys, a space bar."""

        cx, cy = self.key_center(key)
        w, h = 30, 20  # At 50 px
        x1, y1 = cx - w // 2, cy - h // 2
        cv2.rectangle(frame, (x1, y1), (x1 + w, y1 + h), color, 2)
        for row in range(2):
            y = y1 + 6 + row * 5
            for col in range(4):
                x = x1 + 6 + col * 6
                cv2.rectangle(frame, (x, y), (x + 1, y + 1), color, cv2.FILLED)
        cv2.line(frame, (cx - 6, y1 + h - 5), (cx + 6, y1 + h - 5), color, 2)

    def draw_copy_icon(self, frame, key, color):
        """Two overlapping pages: copies the typed text."""

        cx, cy = self.key_center(key)
        w, h, shift = 16, 20, 6  # Page size and offset at 50 px
        # Back page (top-left), drawn as two edges so the front page
        # doesn't look crossed out
        bx, by = cx - w // 2 - shift // 2, cy - h // 2 - shift // 2
        cv2.line(frame, (bx, by), (bx + w, by), color, 2)
        cv2.line(frame, (bx, by), (bx, by + h), color, 2)
        # Front page (bottom-right)
        fx, fy = bx + shift, by + shift
        cv2.rectangle(frame, (fx, fy), (fx + w, fy + h), color, 2)

    def draw_trash_icon(self, frame, key, color):
        """A trash can: clears all the typed text."""

        cx, cy = self.key_center(key)
        half = min(key["width"], key["height"]) // 4  # ~12 px at 50 px

        lid_y = cy - half + 2
        cv2.line(frame, (cx - half - 2, lid_y), (cx + half + 2, lid_y), color, 2)
        cv2.rectangle(frame, (cx - 4, lid_y - 4), (cx + 4, lid_y), color, 2)
        cv2.rectangle(frame, (cx - half + 2, lid_y + 3), (cx + half - 2, cy + half + 2), color, 2)
        for dx in (-4, 4):
            cv2.line(frame, (cx + dx, lid_y + 8), (cx + dx, cy + half - 3), color, 1)

    def draw_gear(self, frame, key, color):
        center = self.key_center(key)
        radius = min(key["width"], key["height"]) // 4 - 1
        teeth = 8
        for i in range(teeth):
            angle = 2 * math.pi * i / teeth
            inner = (
                int(center[0] + radius * math.cos(angle)),
                int(center[1] + radius * math.sin(angle)),
            )
            outer = (
                int(center[0] + (radius + 6) * math.cos(angle)),
                int(center[1] + (radius + 6) * math.sin(angle)),
            )
            cv2.line(frame, inner, outer, color, 4)
        cv2.circle(frame, center, radius, color, 3)
        cv2.circle(frame, center, radius // 3, color, 2)

    def draw_label(self, frame, key, text, color):
        """Draw text centered in the key, shrinking it if it is too wide."""

        font = cv2.FONT_HERSHEY_SIMPLEX
        thickness = 2
        padding = 12
        scale = 1.0 if len(text) == 1 else 0.9

        while True:
            (text_width, text_height), _ = cv2.getTextSize(
                text, font, scale, thickness
            )
            if text_width <= key["width"] - 2 * padding or scale <= 0.4:
                break
            scale -= 0.05

        text_x = key["x"] + (key["width"] - text_width) // 2
        text_y = key["y"] + (key["height"] + text_height) // 2

        cv2.putText(
            frame, text, (text_x, text_y), font, scale, color, thickness
        )

    def draw_status_box(self, frame, text, x, y=110):
        """A black label box; returns its right edge."""

        (text_width, _), _ = cv2.getTextSize(
            text, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2
        )
        right = x + text_width + 20
        bottom = y + 35

        cv2.rectangle(frame, (x, y), (right, bottom), (0, 0, 0), cv2.FILLED)
        cv2.putText(
            frame,
            text,
            (x + 10, y + 25),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.6,
            (255, 255, 255),
            2
        )

        return right

    def format_depth_debug(self, depth_state):
        if not depth_state:
            return "Depth: --"
        if not depth_state.get("available"):
            return "Depth: no hand"
        z = depth_state.get("z")
        baseline = depth_state.get("baseline_z")
        delta = depth_state.get("delta")
        state = depth_state.get("state", "released")
        return f"Depth z:{z:+.3f} base:{baseline:+.3f} d:{delta:+.3f} {state}"

    def draw_copy_feedback(self, frame, x):
        if not self.copy_feedback:
            return x
        if time.monotonic() > self.copy_feedback_until:
            self.copy_feedback = ""
            return x
        return self.draw_status_box(frame, self.copy_feedback, x)

    def press_key(self, key):

        if key is None:
            return

        self.insert_text(key["label"])
    
    def get_text_layout(self, max_width=None, font=cv2.FONT_HERSHEY_SIMPLEX,
                        scale=0.8, thickness=2):
        """Split typed_text into display lines, each with the index in
        typed_text where it starts: [(line, start), ...].

        Newlines from ENTER are preserved. When max_width is provided, long
        lines are wrapped on whitespace when possible (the space at a wrap
        is not shown).
        """
        text = self.typed_text or ""
        layout = []
        raw_start = 0
        for raw in text.split("\n"):
            if max_width is None or raw == "":
                layout.append((raw, raw_start))
                raw_start += len(raw) + 1
                continue

            current = ""
            current_start = raw_start
            for ch in raw:
                candidate = current + ch
                (candidate_w, _), _ = cv2.getTextSize(candidate, font, scale, thickness)
                if current and candidate_w > max_width:
                    # Prefer wrapping at the last space.
                    if " " in current:
                        break_at = current.rfind(" ")
                        layout.append((current[:break_at], current_start))
                        current = current[break_at + 1:] + ch
                        current_start += break_at + 1
                    else:
                        layout.append((current, current_start))
                        current_start += len(current)
                        current = ch
                else:
                    current = candidate
            # Also wrap the remainder itself if still too wide (single long token).
            while current:
                (cw, _), _ = cv2.getTextSize(current, font, scale, thickness)
                if cw <= max_width or len(current) <= 1:
                    layout.append((current, current_start))
                    break
                # Hard split a too-wide token.
                split_at = len(current) - 1
                while split_at > 1:
                    (pw, _), _ = cv2.getTextSize(current[:split_at], font, scale, thickness)
                    if pw <= max_width:
                        break
                    split_at -= 1
                layout.append((current[:split_at], current_start))
                current = current[split_at:]
                current_start += split_at
            raw_start += len(raw) + 1
        return layout or [("", 0)]

    def get_text_lines(self, max_width=None, font=cv2.FONT_HERSHEY_SIMPLEX,
                        scale=0.8, thickness=2):
        """Display lines for the text area (see get_text_layout)."""
        return [
            line for line, _ in
            self.get_text_layout(max_width, font, scale, thickness)
        ]

    def get_text_view(self, width):
        """What the text box shows: its rect, the wrapped layout, the index
        of the first visible line and how many lines fit.

        Shows the latest lines, but scrolls up if the caret is above them.
        """
        rect = self.get_text_area_rect(width)
        left, top, right, bottom = rect
        max_width = (right - left) - 2 * self.text_padding
        layout = self.get_text_layout(
            max_width=max_width, font=self.text_font,
            scale=self.text_scale, thickness=self.text_thickness
        )
        max_lines = max(1, (bottom - top - 10) // self.text_line_height)
        first = max(0, len(layout) - max_lines)
        if self.follow_first_line is not None:
            first = min(self.follow_first_line, len(layout) - 1)
        else:
            first = min(first, self.line_of_index(layout, self.get_cursor_index()))
        return rect, layout, first, max_lines

    @staticmethod
    def line_of_index(layout, index):
        """Layout line a text index belongs to: the last line starting at
        or before it (so a caret at a wrap or newline stays on its line)."""
        line_number = 0
        for number, (_, start) in enumerate(layout):
            if start <= index:
                line_number = number
        return line_number

    def text_x(self, line, chars, left, right):
        """Screen x after the first `chars` characters of a drawn line."""
        (w, _), _ = cv2.getTextSize(
            line[:chars], self.text_font, self.text_scale, self.text_thickness
        )
        if self.is_right_to_left(line):
            # Approximate: RTL lines are right-aligned and grow leftwards
            return int(right - self.text_padding - w)
        return int(left + self.text_padding + w)

    def cursor_index_at(self, point, width):
        """Text index closest to a point in the text box (None if outside)."""
        (left, top, right, bottom), layout, first, max_lines = \
            self.get_text_view(width)
        x, y = point
        if not (left <= x <= right and top <= y <= bottom):
            return None

        visible = layout[first:first + max_lines]
        row = int((y - top - 4) // self.text_line_height)
        row = max(0, min(row, len(visible) - 1))
        line, start = visible[row]
        chars = min(
            range(len(line) + 1),
            key=lambda k: abs(self.text_x(line, k, left, right) - x),
        )
        return start + chars

    def _draw_text_line(self, frame, line, left, right, y, font, scale, thickness):
        padding = 10
        if not self.is_right_to_left(line):
            cv2.putText(frame, line, (left + padding, y), font, scale, (0, 0, 0), thickness)
            return

        # Right-to-left. OpenCV orders text by its first character, so leading
        # digits/symbols would flip the line. Draw them separately at the far
        # right, and the rest to their left.
        first_letter = self.first_letter_index(line)
        leading = line[:first_letter]
        rest = line[first_letter:]
        leading = " ".join(reversed(leading.split(" ")))

        x = right - padding
        for part in (leading, rest):
            if not part:
                continue
            (part_width, _), _ = cv2.getTextSize(part, font, scale, thickness)
            x -= part_width
            cv2.putText(frame, part, (x, y), font, scale, (0, 0, 0), thickness)

    def draw_text_area(self, frame):

        height, width, _ = frame.shape
        (left, top, right, bottom), layout, first, max_lines = \
            self.get_text_view(width)

        cv2.rectangle(frame, (left, top), (right, bottom), (0, 0, 0), 2)

        font, scale, thickness = self.text_font, self.text_scale, self.text_thickness
        visible = layout[first:first + max_lines]
        y = top + 25
        for line, _ in visible:
            self._draw_text_line(frame, line, left, right, y, font, scale, thickness)
            y += self.text_line_height

        if self.active_modal is not None:
            return

        # The caret, with a small pin below it. It blinks, except while it
        # follows the finger.
        following = self.follow_first_line is not None
        if following or int(time.monotonic() * 2) % 2 == 0:
            self.draw_caret(frame, self.get_cursor_index(), layout, first,
                            max_lines, (left, top, right), (255, 0, 0))

    def draw_caret(self, frame, index, layout, first, max_lines, box, color):
        left, top, right = box
        line_number = self.line_of_index(layout, index)
        row = line_number - first
        if not 0 <= row < max_lines:
            return
        line, start = layout[line_number]
        x = self.text_x(line, min(index - start, len(line)), left, right)
        line_top = top + 6 + row * self.text_line_height
        line_bottom = line_top + self.text_line_height - 4
        cv2.line(frame, (x, line_top), (x, line_bottom), color, 2)
        cv2.circle(frame, (x, line_bottom + 3), 4, color, cv2.FILLED)

    @staticmethod
    def first_letter_index(text):
        """Index of the first letter, skipping spaces, digits and
        punctuation (len(text) if there is none)."""

        for index, character in enumerate(text):
            if unicodedata.bidirectional(character) in ("L", "R", "AL"):
                return index

        return len(text)

    @classmethod
    def is_right_to_left(cls, text):
        """True if the first letter is a right-to-left one, like Arabic."""

        index = cls.first_letter_index(text)

        if index == len(text):
            return False

        return unicodedata.bidirectional(text[index]) in ("R", "AL")

