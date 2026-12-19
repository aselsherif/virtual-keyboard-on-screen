
import cv2

from src.shared import drawing


class ConfirmModal:
    """A reusable "are you sure?" dialog with two buttons.

    While a modal is open, the keyboard shows only the modal's buttons:
    the screen is dimmed, a box with the question is drawn in the
    middle, and pressing a button runs its action and closes the modal.
    ```python
    Example:
        quit_modal = ConfirmModal(
            title="Close the app?",
            confirm_text="QUIT",
            on_confirm=request_quit,
        )
    ```
    """

    # Button labels (shared by every modal; only one is open at a time)
    CANCEL = "MODAL_CANCEL"
    CONFIRM = "MODAL_CONFIRM"
    # The button that the thumb-up gesture presses
    DEFAULT = CONFIRM

    def __init__(
        self,
        title,
        confirm_text="OK",
        cancel_text="CANCEL",
        on_confirm=None,
        on_cancel=None,
        confirm_color=(0, 0, 255),   # Red: the action button
        cancel_color=(255, 255, 255),
        width=560,
        height=260
    ):
        self.title = title
        self.confirm_text = confirm_text
        self.cancel_text = cancel_text
        self.on_confirm = on_confirm
        self.on_cancel = on_cancel
        self.confirm_color = confirm_color
        self.cancel_color = cancel_color
        self.width = width
        self.height = height

        self.button_width = 180
        self.button_height = 70

    @classmethod
    def is_button(cls, label):
        return label in (cls.CANCEL, cls.CONFIRM)

    def closes_on(self, label):
        """Both buttons close the dialog."""
        return True

    def get_box(self, frame_width, frame_height):
        """The modal's rectangle (x1, y1, x2, y2), centered on screen."""

        x1 = (frame_width - self.width) // 2
        y1 = (frame_height - self.height) // 2

        return x1, y1, x1 + self.width, y1 + self.height

    def get_keys(self, frame_width, frame_height):
        """Cancel on the left, confirm on the right, far apart.

        Besides the usual key fields, each button carries the "text"
        and "color" to draw it with.
        """

        x1, y1, x2, y2 = self.get_box(frame_width, frame_height)
        button_y = y2 - self.button_height - 40

        return [
            {
                "label": self.CANCEL,
                "text": self.cancel_text,
                "color": self.cancel_color,
                "x": x1 + 50,
                "y": button_y,
                "width": self.button_width,
                "height": self.button_height
            },
            {
                "label": self.CONFIRM,
                "text": self.confirm_text,
                "color": self.confirm_color,
                "x": x2 - 50 - self.button_width,
                "y": button_y,
                "width": self.button_width,
                "height": self.button_height
            },
        ]

    def handle(self, label):
        """Run the action of the pressed button."""

        action = (
            self.on_confirm if label == self.CONFIRM else self.on_cancel
        )

        if action is not None:
            action()

    def draw_background(self, frame):
        """Dim the screen and draw the modal box and its question.

        The buttons are drawn by the keyboard, like any other key.
        """

        frame_height, frame_width, _ = frame.shape

        # Dim everything behind the modal
        drawing.dim(frame, 0.35)

        x1, y1, x2, y2 = self.get_box(frame_width, frame_height)
        cv2.rectangle(frame, (x1, y1), (x2, y2), (40, 40, 40), cv2.FILLED)
        cv2.rectangle(frame, (x1, y1), (x2, y2), (255, 255, 255), 2)

        font = cv2.FONT_HERSHEY_SIMPLEX
        (text_width, _), _ = cv2.getTextSize(self.title, font, 1.2, 3)
        cv2.putText(
            frame,
            self.title,
            ((x1 + x2 - text_width) // 2, y1 + 80),
            font,
            1.2,
            (255, 255, 255),
            3
        )


class SettingsModal:
    """Settings dialog: activation mode, dwell timing, whether the metrics
    bar shows, and whether hand gestures are on.

    Works like ConfirmModal (the keyboard draws its buttons as keys), but
    only DONE closes it, so the values can be changed several times.
    ``settings`` is the keyboard: it holds ``mode``, ``dwell_time``,
    ``show_metrics`` and ``gestures_enabled``, and switches mode with
    ``set_mode()``.
    """

    # One toggle button per activation mode; the active one is lit
    MODES = ("PINCH", "DWELL", "DEPTH")
    MODE_PREFIX = "SETTINGS_MODE_"
    DWELL_DOWN = "SETTINGS_DWELL_DOWN"
    DWELL_UP = "SETTINGS_DWELL_UP"
    METRICS = "SETTINGS_METRICS"
    GESTURES = "SETTINGS_GESTURES"
    DONE = "SETTINGS_DONE"
    DEFAULT = DONE  # Pressed by the thumb-up gesture

    DWELL_MIN = 0.3   # seconds
    DWELL_MAX = 2.0
    DWELL_STEP = 0.1

    ROWS = ("Mode (M)", "Dwell time", "Show metrics", "Hand gestures")

    def __init__(self, settings, width=640, height=545):
        self.settings = settings
        self.width = width
        self.height = height
        self.button_size = 70

    @classmethod
    def mode_label(cls, mode):
        return cls.MODE_PREFIX + mode

    @classmethod
    def is_mode_button(cls, label):
        return label in {cls.mode_label(mode) for mode in cls.MODES}

    @classmethod
    def is_button(cls, label):
        return cls.is_mode_button(label) or label in (
            cls.DWELL_DOWN, cls.DWELL_UP, cls.METRICS, cls.GESTURES, cls.DONE
        )

    def closes_on(self, label):
        return label == self.DONE

    def get_box(self, frame_width, frame_height):
        x1 = (frame_width - self.width) // 2
        y1 = (frame_height - self.height) // 2
        return x1, y1, x1 + self.width, y1 + self.height

    def _row_y(self, y1, row):
        return y1 + 90 + row * 85

    def get_keys(self, frame_width, frame_height):
        x1, y1, x2, y2 = self.get_box(frame_width, frame_height)
        size = self.button_size
        right = x2 - 50
        mode_y = self._row_y(y1, 0)
        dwell_y = self._row_y(y1, 1)
        metrics_y = self._row_y(y1, 2)
        gestures_y = self._row_y(y1, 3)
        metrics_on = self.settings.show_metrics
        gestures_on = self.settings.gestures_enabled
        wide = 3 * size + 20  # Same span as - value +

        # PINCH | DWELL | DEPTH, right-aligned; the active mode is green
        mode_width, gap = 110, 10
        mode_x = right - len(self.MODES) * (mode_width + gap) + gap
        keys = []
        for index, mode in enumerate(self.MODES):
            active = mode == self.settings.mode
            keys.append({
                "label": self.mode_label(mode), "text": mode,
                "color": (0, 255, 0) if active else (160, 160, 160),
                "x": mode_x + index * (mode_width + gap), "y": mode_y,
                "width": mode_width, "height": size,
            })

        return keys + [
            {
                "label": self.DWELL_DOWN, "text": "-",
                "color": (255, 255, 255),
                "x": right - 3 * size - 20, "y": dwell_y,
                "width": size, "height": size,
            },
            {
                "label": self.DWELL_UP, "text": "+",
                "color": (255, 255, 255),
                "x": right - size, "y": dwell_y,
                "width": size, "height": size,
            },
            {
                "label": self.METRICS,
                "text": "ON" if metrics_on else "OFF",
                "color": (0, 255, 0) if metrics_on else (160, 160, 160),
                "x": right - wide, "y": metrics_y,
                "width": wide, "height": size,
            },
            {
                # Two open palms show the keyboard; a thumb up
                # confirms a modal or hides the keyboard
                "label": self.GESTURES,
                "text": "ON" if gestures_on else "OFF",
                "color": (0, 255, 0) if gestures_on else (160, 160, 160),
                "x": right - wide, "y": gestures_y,
                "width": wide, "height": size,
            },
            {
                "label": self.DONE, "text": "DONE",
                "color": (255, 255, 255),
                "x": (x1 + x2 - 180) // 2, "y": y2 - size - 30,
                "width": 180, "height": size,
            },
        ]

    def change_dwell(self, step):
        value = round(self.settings.dwell_time + step, 2)
        self.settings.dwell_time = min(self.DWELL_MAX, max(self.DWELL_MIN, value))

    def handle(self, label):
        if self.is_mode_button(label):
            self.settings.set_mode(label[len(self.MODE_PREFIX):])
        elif label == self.DWELL_DOWN:
            self.change_dwell(-self.DWELL_STEP)
        elif label == self.DWELL_UP:
            self.change_dwell(self.DWELL_STEP)
        elif label == self.METRICS:
            self.settings.show_metrics = not self.settings.show_metrics
        elif label == self.GESTURES:
            self.settings.gestures_enabled = not self.settings.gestures_enabled

    def draw_background(self, frame):
        """Dim the screen; draw the box, title, row labels and dwell value."""

        frame_height, frame_width, _ = frame.shape
        drawing.dim(frame, 0.35)

        x1, y1, x2, y2 = self.get_box(frame_width, frame_height)
        cv2.rectangle(frame, (x1, y1), (x2, y2), (40, 40, 40), cv2.FILLED)
        cv2.rectangle(frame, (x1, y1), (x2, y2), (255, 255, 255), 2)

        font = cv2.FONT_HERSHEY_SIMPLEX
        white = (255, 255, 255)
        (title_w, _), _ = cv2.getTextSize("Settings", font, 1.2, 3)
        cv2.putText(frame, "Settings", ((x1 + x2 - title_w) // 2, y1 + 60),
                    font, 1.2, white, 3)

        size = self.button_size
        for row, text in enumerate(self.ROWS):
            y = self._row_y(y1, row)
            cv2.putText(frame, text, (x1 + 40, y + 45), font, 0.8, white, 2)

        # Dwell value between the - and + buttons
        value = f"{self.settings.dwell_time:.1f} s"
        (value_w, _), _ = cv2.getTextSize(value, font, 0.8, 2)
        minus_right = x2 - 50 - 2 * size - 20
        plus_left = x2 - 50 - size
        cv2.putText(frame, value,
                    ((minus_right + plus_left - value_w) // 2, self._row_y(y1, 1) + 45),
                    font, 0.8, (0, 255, 255), 2)
