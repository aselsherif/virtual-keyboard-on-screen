
import cv2
import time

class VirtualKeyboard:

    BKSP = "BKSP"
    SPACE = "SPACE"
    CLEAR = "CLEAR"
    CAPS = "CAPS"
    MODE = "MODE"
    SWITCH_LANG = "EN/AR"

    # Activation modes
    DEPTH_MODE = "DEPTH"
    DWELL_MODE = "DWELL"

    ENGLISH = "EN"
    ARABIC = "AR"


    ENGLISH_ROWS = [
    list("QWERTYUIOP[]"),
    list("ASDFGHJKL;'"),
    list("ZXCVBNM,./")
]

    ARABIC_ROWS = [
    list("ضصثقفغعهخحجد"),
    list("شسيبلاتنمكط"),
    ["ئ", "ء", "ؤ", "ر", "لا", "ا", "ى", "ة", "و", "ز", "ظ"]
]
    def __init__(self, position_x=100, position_y=300):
        self.key_width = 60
        self.key_height = 60
        self.gap = 8
        self.typed_text = ""
        self.caps_lock = True

        # Current keyboard language
        self.language = self.ENGLISH
        self.rows = self.ENGLISH_ROWS

        # Key repetition settings
        self.initial_delay = 1.0  # Wait 1 second
        self.repeat_interval = 0.2  # Repeat every 200 ms

        # Current key repetition state
        self.current_key = None
        self.next_repeat_time = None

        # Activation mode
        self.mode = self.DEPTH_MODE

        self.dwell_time = 0.8
        self.dwell_key = None
        self.dwell_start_time = None
        self.dwell_fired = False
        self.last_hovered_label = None

        self.POSITION_X = position_x 
        self.POSITION_Y = position_y 

        #self.rows = [
         #   list("QWERTYUIOP"),
          #  list("ASDFGHJKL"),
           # list("ZXCVBNM")
        #]

    def toggle_language(self):
        if self.language == self.ENGLISH:
            self.language = self.ARABIC
            self.rows = self.ARABIC_ROWS
        else:
            self.language = self.ENGLISH
            self.rows = self.ENGLISH_ROWS

        print(f"Keyboard language: {self.language}")

    def get_keys(self, frame_shape):
        height, width, _ = frame_shape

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

        # Special keys
        special_y = start_y + 3 * (
            self.key_height + self.gap
        )

        keys.extend([
            {
                "label": self.SPACE,
                "x": 210,
                "y": special_y,
                "width": 220,
                "height": self.key_height
            },
            {
                "label": self.BKSP,
                "x": 440,
                "y": special_y,
                "width": 120,
                "height": self.key_height
            },
            {
                "label": self.CLEAR,
                "x": 570,
                "y": special_y,
                "width": 120,
                "height": self.key_height
            },
            {
                "label": self.CAPS,
                "x": 100,
                "y": special_y,
                "width": 100,
                "height": self.key_height
            },
            {
                "label": self.MODE,
                "x": 700,
                "y": special_y,
                "width": 120,
                "height": self.key_height
            },
            {
                "label": self.SWITCH_LANG,
                 "x": 830,
                 "y": special_y,
                 "width": 120,
                 "height": self.key_height
            },

        ])
        return keys


    def update(self, key, is_pressing):
        """Press keys using the current activation mode."""

        self.last_hovered_label = key["label"] if key else None

        if self.mode == self.DWELL_MODE:
            self.update_dwell(key)
        else:
            self.update_key_press(key, is_pressing)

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
        if self.mode == self.DEPTH_MODE:
            self.mode = self.DWELL_MODE
        else:
            self.mode = self.DEPTH_MODE

        # Reset pinch state
        self.current_key = None
        self.next_repeat_time = None

        # The key under the finger (e.g. MODE itself) must be left
        # before it can be pressed in dwell mode
        self.dwell_key = self.last_hovered_label
        self.dwell_start_time = time.monotonic()
        self.dwell_fired = True


    def update_key_press(self, key, is_pressing):

        current_time = time.monotonic()

        if not is_pressing or key is None:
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

            case self.SWITCH_LANG:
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

        for key in self.get_keys(frame.shape):

            x = key["x"]
            y = key["y"]
            width = key["width"]
            height = key["height"]

            if key["label"] == "CAPS" and self.caps_lock:
                color = (0, 255, 0)

            elif hovered_key == key:
                color = (0, 255, 255)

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

            cv2.putText(
                frame,
                key["label"],
                (x + 18, y + 40),
                cv2.FONT_HERSHEY_SIMPLEX,
                1,
                color,
                2
            )

        self.draw_mode(frame)
        self.draw_language(frame)
        return frame

    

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

        return frame

    def draw_language(self, frame):
        cv2.putText(
            frame,
            f"Language: {self.language}",
            (50, 175),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.7,
            (255, 255, 255),
            2
        )
    
    def press_key(self, key):

        if key is None:
            return

        self.typed_text += key["label"]
    
    def draw_text_area(self, frame):

        height, width, _ = frame.shape

        cv2.rectangle(
            frame,
            (50, 30),
            (width - 50, 100),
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

