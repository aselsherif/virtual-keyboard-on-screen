
import cv2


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
        frame[:] = (frame * 0.35).astype(frame.dtype)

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
