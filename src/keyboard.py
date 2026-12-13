
import cv2
import time

class VirtualKeyboard:

    BKSP = "BKSP"
    SPACE = "SPACE"
    CLEAR = "CLEAR"
    CAPS = "CAPS"
    MODE = "MODE"
    QUIT = "QUIT"
    QUIT_CONFIRM = "QUIT_CONFIRM"
    QUIT_CANCEL = "QUIT_CANCEL"
    NUMPAD = "NUMPAD"

    # Text shown on keys whose label differs from their name
    DISPLAY_LABELS = {
        MODE: "MODE (M)",
        QUIT: "X (Q)",
        QUIT_CONFIRM: "QUIT",
        QUIT_CANCEL: "CANCEL",
    }

    # Activation modes
    PINCH_MODE = "PINCH"  # Point at a key, then pinch to press
    DWELL_MODE = "DWELL"  # Hold the finger on a key to press

    def __init__(self, position_x=100, position_y=300):
        self.key_width = 60
        self.key_height = 60
        self.gap = 10
        self.typed_text = ""
        self.caps_lock = False  # Lowercase by default
        self.quit_requested = False

        # Quit confirmation modal
        self.quit_modal_open = False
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

        self.POSITION_X = position_x 
        self.POSITION_Y = position_y 

        self.rows = [
            list("QWERTYUIOP"),
            list("ASDFGHJKL"),
            list("ZXCVBNM")
        ]

        self.numpad_rows = [
            list("789"),
            list("456"),
            list("123"),
        ]

    def get_keys(self, frame_shape):
        height, width, _ = frame_shape

        # While the quit modal is open, only its buttons exist
        if self.quit_modal_open:
            return self.get_quit_modal_keys(width, height)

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
        """MODE and NUMPAD, centered above the letter rows."""

        bar_keys = [
            (self.MODE, 160),
            (self.NUMPAD, 160),
        ]

        keyboard_width = (
            len(self.rows[0]) * (self.key_width + self.gap) - self.gap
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

    def get_quit_modal_box(self, width, height):
        """The modal's rectangle (x1, y1, x2, y2), centered on screen."""

        box_width, box_height = 560, 260
        x1 = (width - box_width) // 2
        y1 = (height - box_height) // 2

        return x1, y1, x1 + box_width, y1 + box_height

    def get_quit_modal_keys(self, width, height):
        """CANCEL on the left, QUIT on the right, far apart."""

        x1, y1, x2, y2 = self.get_quit_modal_box(width, height)
        button_width, button_height = 180, 70
        button_y = y2 - button_height - 40

        return [
            {
                "label": self.QUIT_CANCEL,
                "x": x1 + 50,
                "y": button_y,
                "width": button_width,
                "height": button_height
            },
            {
                "label": self.QUIT_CONFIRM,
                "x": x2 - 50 - button_width,
                "y": button_y,
                "width": button_width,
                "height": button_height
            },
        ]

    def open_quit_modal(self):
        self.quit_modal_open = True
        self.guard_next_press()

    def close_quit_modal(self):
        self.quit_modal_open = False
        self.guard_next_press()

    def guard_next_press(self):
        """After the layout changes, don't let the same pinch or dwell
        press whatever key is now under the finger."""

        # Pinch: wait until the current pinch is released
        self.wait_for_release = True
        self.current_key = None
        self.next_repeat_time = None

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

    def update(self, key, is_pinching):
        """Press keys using the current activation mode."""

        self.last_hovered_label = key["label"] if key else None

        if self.mode == self.DWELL_MODE:
            self.update_dwell(key)
        else:
            self.update_key_press(key, is_pinching)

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
            self.handle_key_action(key_label)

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

    def toggle_mode(self):

        if self.mode == self.PINCH_MODE:
            self.mode = self.DWELL_MODE
        else:
            self.mode = self.PINCH_MODE

        # Reset pinch state
        self.current_key = None
        self.next_repeat_time = None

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

            self.handle_key_action(key_label)

            self.next_repeat_time = (
                current_time + self.initial_delay
            )

            return

        if current_time >= self.next_repeat_time:

            self.handle_key_action(key_label)

            self.next_repeat_time = (
                current_time + self.repeat_interval
            )


    def handle_key_action(self, key_label):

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
                self.open_quit_modal()

            case self.QUIT_CONFIRM:
                self.quit_requested = True

            case self.QUIT_CANCEL:
                self.close_quit_modal()

            case self.NUMPAD:
                self.numpad_visible = not self.numpad_visible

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

        if self.quit_modal_open:
            self.draw_quit_modal_background(frame)

        for key in self.get_keys(frame.shape):

            x = key["x"]
            y = key["y"]
            width = key["width"]
            height = key["height"]

            if (
                (key["label"] == self.CAPS and self.caps_lock)
                or (key["label"] == self.NUMPAD and self.numpad_visible)
            ):
                color = (0, 255, 0)

            elif hovered_key == key:
                color = (0, 255, 255)

            elif key["label"] in (self.QUIT, self.QUIT_CONFIRM):
                color = (0, 0, 255)

            else:
                color = (255, 255, 255)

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

            self.draw_label(
                frame, key, self.get_display_label(key["label"]), color
            )

        if not self.quit_modal_open:
            self.draw_mode(frame)

        return frame

    def draw_quit_modal_background(self, frame):
        """Dim the screen and draw the modal box and its question."""

        height, width, _ = frame.shape

        # Dim everything behind the modal
        frame[:] = (frame * 0.35).astype(frame.dtype)

        x1, y1, x2, y2 = self.get_quit_modal_box(width, height)
        cv2.rectangle(frame, (x1, y1), (x2, y2), (40, 40, 40), cv2.FILLED)
        cv2.rectangle(frame, (x1, y1), (x2, y2), (255, 255, 255), 2)

        title = "Close the app?"
        font = cv2.FONT_HERSHEY_SIMPLEX
        (text_width, _), _ = cv2.getTextSize(title, font, 1.2, 3)
        cv2.putText(
            frame,
            title,
            ((x1 + x2 - text_width) // 2, y1 + 80),
            font,
            1.2,
            (255, 255, 255),
            3
        )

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

    def draw_mode(self, frame):

        cv2.rectangle(frame, (50, 110), (400, 145), (0, 0, 0), cv2.FILLED)
        cv2.putText(
            frame,
            f"Mode: {self.mode} (M to toggle)",
            (60, 135),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.6,
            (255, 255, 255),
            2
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

        cv2.putText(
            frame,
            self.typed_text,
            (65, 75),
            cv2.FONT_HERSHEY_SIMPLEX,
            1,
            (0, 0, 0),
            2
        )

