
import cv2
import time
import unicodedata

from depth_press import DepthReading
from modal import ConfirmModal

class VirtualKeyboard:

    BKSP = "BKSP"
    SPACE = "SPACE"
    CLEAR = "CLEAR"
    CAPS = "CAPS"
    MODE = "MODE"
    QUIT = "QUIT"
    NUMPAD = "NUMPAD"
    LANG = "LANG"

    # Text shown on keys whose label differs from their name
    DISPLAY_LABELS = {
        MODE: "MODE (M)",
        QUIT: "X (Q)",
        LANG: "EN/AR (L)",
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
    DEPTH_MODE = "DEPTH"  # Push the fingertip toward the camera to press

    # Order of the modes when pressing MODE (or M)
    MODES = (PINCH_MODE, DWELL_MODE, DEPTH_MODE)

    def __init__(self, position_x=100, position_y=300):
        self.key_width = 60
        self.key_height = 60
        self.gap = 10
        self.typed_text = ""
        self.caps_lock = False  # Lowercase by default
        self.quit_requested = False

        # Confirmation modals (only one can be open at a time)
        self.active_modal = None
        self.quit_modal = ConfirmModal(
            title="Close the app?",
            confirm_text="QUIT",
            on_confirm=self.request_quit
        )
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

        # Dwell settings and state
        self.dwell_time = 0.8  # Hold 800 ms on a key to press it
        self.dwell_key = None
        self.dwell_start_time = None
        self.dwell_fired = False
        self.last_hovered_label = None

        # Depth state: the latest reading, and the key the finger was on
        # before the push started (the push moves the cursor a little)
        self.depth = DepthReading()
        self.depth_was_pressed = False
        self.ready_key = None

        # Active (pressed) effect
        self.press_flash_time = 0.2  # Keep a pressed key filled 200 ms
        self.pressed_key = None
        self.pressed_time = None

        self.POSITION_X = position_x 
        self.POSITION_Y = position_y 

        # Current keyboard language
        self.language = self.ENGLISH
        self.rows = self.ENGLISH_ROWS

        self.numpad_rows = [
            list("789"),
            list("456"),
            list("123"),
        ]

    def get_keys(self, frame_shape):
        height, width, _ = frame_shape

        # While a modal is open, only its buttons exist
        if self.active_modal is not None:
            return self.active_modal.get_keys(width, height)

        start_x = self.POSITION_X
        start_y = height - self.POSITION_Y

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
        special_keys = [
            (self.CAPS, 120),
            (self.SPACE, row_width - 3 * 120 - 3 * self.gap),
            (self.BKSP, 120),
            (self.CLEAR, 120),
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
            keys.extend(self.get_numpad_keys(width, start_y))

        keys.extend(self.get_action_bar_keys(start_x, start_y))
        keys.append(self.get_quit_key(width))
        return keys


    def get_action_bar_keys(self, start_x, start_y):
        """MODE, EN/AR and NUMPAD, centered above the letter rows."""

        bar_keys = [
            (self.MODE, 160),
            (self.LANG, 160),
            (self.NUMPAD, 160),
        ]

        # Center over the widest layout, so the bar doesn't move when
        # switching language (the finger is still on EN/AR)
        longest_row = max(
            len(rows[0]) for rows in (self.ENGLISH_ROWS, self.ARABIC_ROWS)
        )
        keyboard_width = (
            longest_row * (self.key_width + self.gap) - self.gap
        )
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

    def request_quit(self):
        self.quit_requested = True

    def guard_next_press(self):
        """After the layout changes, don't let the same pinch or dwell
        press whatever key is now under the finger."""

        # Pinch / depth: wait until the current press is released
        self.wait_for_release = True
        self.current_key = None
        self.next_repeat_time = None
        self.ready_key = None

        # Dwell: the finger must move to a key first
        self.dwell_key = None
        self.dwell_start_time = time.monotonic()
        self.dwell_fired = True

    def get_numpad_keys(self, width, start_y):
        """Numpad on the right edge, aligned with the letter rows."""

        step = self.key_width + self.gap
        numpad_width = 3 * step - self.gap
        start_x = width - 50 - numpad_width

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

    def update(self, key, is_pinching, depth=None):
        """Press keys using the current activation mode.

        depth is the DepthReading for this frame (used in DEPTH mode).
        """

        self.last_hovered_label = key["label"] if key else None
        self.depth = depth if depth is not None else DepthReading()

        if self.mode == self.DWELL_MODE:
            self.update_dwell(key)
        elif self.mode == self.DEPTH_MODE:
            self.update_depth(key, self.depth)
        else:
            self.update_key_press(key, is_pinching)

    def update_depth(self, key, depth):
        """One key per push: press when the fingertip goes in, then
        wait for it to come back out."""

        # Remember the key under the finger while it isn't pushing, and
        # press that one: pushing moves the cursor, often to the key below
        if depth.resting:
            self.ready_key = key

        just_pressed = depth.pressed and not self.depth_was_pressed
        self.depth_was_pressed = depth.pressed

        if self.wait_for_release:
            if not depth.pressed:
                self.wait_for_release = False
            return

        if just_pressed and self.ready_key is not None:
            self.press(self.ready_key)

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

    def get_press_progress(self):
        """Progress bar for the hovered key, from 0 to 1: the dwell
        timer, or how far the finger is pushed in DEPTH mode."""

        if self.mode == self.DEPTH_MODE:
            if self.depth.pressed or self.wait_for_release:
                return 0.0
            return self.depth.progress

        return self.get_dwell_progress()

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

        # Don't let the same pinch, push or dwell switch the language back
        self.wait_for_release = True
        self.ready_key = None
        self.current_key = None
        self.next_repeat_time = None
        self.dwell_key = self.last_hovered_label
        self.dwell_start_time = time.monotonic()
        self.dwell_fired = True

    def toggle_mode(self):

        next_index = (self.MODES.index(self.mode) + 1) % len(self.MODES)
        self.mode = self.MODES[next_index]

        # Reset pinch / depth state. A finger that is still pinching or
        # pushed in must be released before it can press in the new mode
        self.current_key = None
        self.next_repeat_time = None
        self.wait_for_release = True
        self.ready_key = None

        # The key under the finger (e.g. MODE itself) must be left
        # before it can be pressed in dwell mode
        self.dwell_key = self.last_hovered_label
        self.dwell_start_time = time.monotonic()
        self.dwell_fired = True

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

        if self.mode == self.DEPTH_MODE:
            return self.depth.pressed

        return (
            self.mode == self.PINCH_MODE
            and self.current_key == key["label"]
        )

    def handle_key_action(self, key_label):

        # Modal buttons: close the modal, then run the button's action
        # (closing first lets an action open another modal)
        if self.active_modal is not None:
            if ConfirmModal.is_button(key_label):
                modal = self.active_modal
                self.close_modal()
                modal.handle(key_label)
            return

        match key_label:
            case self.CAPS:
                self.caps_lock = not self.caps_lock

            case self.SPACE:
                self.typed_text += " "

            case self.BKSP:
                self.typed_text = self.typed_text[:-1]

            case self.CLEAR:
                self.typed_text = ""

            case self.MODE:
                self.toggle_mode()

            case self.QUIT:
                self.open_modal(self.quit_modal)

            case self.NUMPAD:
                self.numpad_visible = not self.numpad_visible

            case self.LANG:
                self.toggle_language()

            case _:
                character = (
                    key_label.upper()
                    if self.caps_lock
                    else key_label.lower()
                )
                self.typed_text += character


    def clear_all(self):
        self.typed_text = ""
        self.current_key = None
        self.next_repeat_time = None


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

        for key in self.get_keys(frame.shape):

            x = key["x"]
            y = key["y"]
            width = key["width"]
            height = key["height"]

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
                self.draw_label(frame, key, text, (40, 40, 40))
                continue

            if (
                (key["label"] == self.CAPS and self.caps_lock)
                or (key["label"] == self.NUMPAD and self.numpad_visible)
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
            progress = self.get_press_progress()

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
            self.draw_label(frame, key, text, color)

        if self.active_modal is None:
            mode_right = self.draw_mode(frame)
            self.draw_language(frame, mode_right + self.gap)

        return frame

    def get_display_label(self, label):
        """Letters follow CAPS: 'a' when off, 'A' when on."""

        if len(label) == 1 and label.isalpha():
            return label.upper() if self.caps_lock else label.lower()

        return self.DISPLAY_LABELS.get(label, label)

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

    def draw_status_box(self, frame, text, x):
        """A black label box under the text area; returns its right edge."""

        (text_width, _), _ = cv2.getTextSize(
            text, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2
        )
        right = x + text_width + 20

        cv2.rectangle(frame, (x, 110), (right, 145), (0, 0, 0), cv2.FILLED)
        cv2.putText(
            frame,
            text,
            (x + 10, 135),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.6,
            (255, 255, 255),
            2
        )

        return right

    def draw_mode(self, frame):
        text = f"Mode: {self.mode} (M)"

        # Live values, to help tune the thresholds: how much closer the
        # fingertip just got, and its distance from the camera
        if self.mode == self.DEPTH_MODE:
            if self.depth.distance is None:
                text += "  Push: --  Distance: --"
            else:
                text += (
                    f"  Push: {self.depth.push:.1f} cm"
                    f"  Distance: {self.depth.distance:.0f} cm"
                )

        return self.draw_status_box(frame, text, 50)

    def draw_language(self, frame, x):
        return self.draw_status_box(
            frame, f"Language: {self.language} (L)", x
        )

    def press_key(self, key):

        if key is None:
            return

        self.typed_text += key["label"]
    
    def draw_text_area(self, frame):

        height, width, _ = frame.shape

        text_area_right = self.get_quit_key(width)["x"] - self.gap

        cv2.rectangle(
            frame,
            (50, 30),
            (text_area_right, 100),
            (0, 0, 0),
            2
        )

        # Start from the right when the text starts with an Arabic letter
        padding = 15
        font = cv2.FONT_HERSHEY_SIMPLEX

        if not self.is_right_to_left(self.typed_text):
            cv2.putText(
                frame, self.typed_text, (50 + padding, 75),
                font, 1, (0, 0, 0), 2
            )
            return

        # Right-to-left. OpenCV orders text by its first character, so
        # leading digits/symbols (e.g. "12 مرحبا") would flip the line
        # to left-to-right. Draw them separately at the far right, where
        # they belong in Arabic text, and the rest to their left.
        first_letter = self.first_letter_index(self.typed_text)
        leading = self.typed_text[:first_letter]
        rest = self.typed_text[first_letter:]

        # Mirror the order of the leading words: "12 " -> " 12"
        leading = " ".join(reversed(leading.split(" ")))

        right = text_area_right - padding

        for part in (leading, rest):
            if not part:
                continue

            (part_width, _), _ = cv2.getTextSize(part, font, 1, 2)
            right -= part_width
            cv2.putText(
                frame, part, (right, 75), font, 1, (0, 0, 0), 2
            )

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

