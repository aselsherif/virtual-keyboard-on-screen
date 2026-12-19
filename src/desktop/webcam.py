"""Desktop app: the webcam loop and its window. Started by app.py."""

import cv2

from src.shared.hand_tracker import HandTracker
from src.shared.keyboard import VirtualKeyboard
from src.shared.performance import PerformanceTracker
from src.shared.pipeline import FrameStatusTracker, process_frame

def main():

    # Initialize the webcam
    cap = cv2.VideoCapture(0)

    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)

    width = cap.get(cv2.CAP_PROP_FRAME_WIDTH)
    height = cap.get(cv2.CAP_PROP_FRAME_HEIGHT)

    print(f"Resolution: {width}x{height}")

    cv2.namedWindow("MacBook Camera", cv2.WINDOW_NORMAL)
    cv2.resizeWindow("MacBook Camera", 800, 700)

    # Check if the webcam was opened successfully
    if not cap.isOpened():
        raise RuntimeError("Could not access webcam")
    
    tracker = HandTracker(mark_pinch=True)
    keyboard = VirtualKeyboard()
    status_tracker = FrameStatusTracker()
    metrics = PerformanceTracker()

    try: 
        # Main loop
        while True:
            # Read a frame from the webcam
            success, frame = cap.read()
            if not success:
                print("Error: Could not read frame")
                break
            
            frame = process_frame(
                frame,
                tracker,
                keyboard,
                status_tracker=status_tracker,
                metrics=metrics,
            )

            # Display the video feed
            cv2.imshow("Virtual Keyboard - Webcam", frame)

            # Exit with 'q' or the X (Q) key on the virtual keyboard
            key = cv2.waitKey(1) & 0xFF

            if key == ord("q") or keyboard.quit_requested:
                break

            # Toggle PINCH / DWELL from the laptop keyboard
            if key in (ord("m"), ord("M")):
                keyboard.toggle_mode()

            # Open the settings modal from the laptop keyboard
            if key in (ord("s"), ord("S")) and keyboard.active_modal is None:
                keyboard.open_modal(keyboard.settings_modal)

            # Enter presses DONE on the settings modal
            if key in (10, 13):
                keyboard.close_settings()

            # Toggle English / Arabic from the laptop keyboard
            if key in (ord("l"), ord("L")):
                keyboard.toggle_language()

    finally:
        tracker.close()
        # Release webcam resources
        cap.release()
        cv2.destroyAllWindows()
