
import cv2
import time

class VirtualKeyboard:

    BKSP = "BKSP"
    SPACE = "SPACE"
    CLEAR = "CLEAR"
    CAPS = "CAPS"
    
    def __init__(self, position_x=100, position_y=300):
        self.key_width = 60
        self.key_height = 60
        self.gap = 8
        self.typed_text = ""
        self.caps_lock = True

        # Key repetition settings
        self.initial_delay = 1.0  # Wait 1 second
        self.repeat_interval = 0.2  # Repeat every 200 ms

        # Current key repetition state
        self.current_key = None
        self.next_repeat_time = None

        self.POSITION_X = position_x 
        self.POSITION_Y = position_y 

        self.rows = [
            list("QWERTYUIOP"),
            list("ASDFGHJKL"),
            list("ZXCVBNM")
        ]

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
                "x": 250,
                "y": special_y,
                "width": 220,
                "height": self.key_height
            },
            {
                "label": self.BKSP,
                "x": 480,
                "y": special_y,
                "width": 2 * self.key_height,
                "height": self.key_height
            },
            {
                "label": self.CLEAR,
                "x": 650,
                "y": special_y,
                "width": 120,
                "height": self.key_height
            },
            {
                "label": self.CAPS,
                "x": 50,
                "y": special_y,
                "width": 100,
                "height": self.key_height
            },
        ])
        return keys


    def update_key_press(self, key, is_pinching):

        current_time = time.monotonic()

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

        return frame
    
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

