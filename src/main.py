import cv2
import time

from depth_press import DepthPressDetector
from hand_tracker import HandTracker
from keyboard import VirtualKeyboard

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
    keyboard = VirtualKeyboard(position_x=100, position_y=500)
    depth_detector = DepthPressDetector()

    try: 
        # Main loop
        while True:
            # Read a frame from the webcam
            success, frame = cap.read()
            if not success:
                print("Error: Could not read frame")
                break
            
            # Flip the frame horizontally (mirror effect)
            frame = cv2.flip(frame, 1)
            
             # Generate monotonically increasing timestamp
            timestamp_ms = time.monotonic_ns() // 1_000_000

            # Detect hands
            results = tracker.detect(
                frame,
                timestamp_ms
            )

            # Get index fingertip position
            finger_position = tracker.get_index_finger_position(
                results,
                frame.shape
            )

            hovered_key = keyboard.get_hovered_key(
                finger_position,
                frame.shape
            )

            is_pinching = tracker.is_pinching(
                results,
                frame.shape
            )

            # Run every frame, even in other modes, so DEPTH is ready
            # as soon as it's switched on
            depth = depth_detector.update(
                tracker.get_fingertip_distance(results, frame.shape)
            )

            keyboard.update(
                hovered_key,
                is_pinching,
                depth
            )

            # Text area first, so a modal can dim it
            keyboard.draw_text_area(frame)
            keyboard.draw(frame, hovered_key)

            # Draw the hand (and the thumb dot) and the cursor last,
            # so they stay visible over the keyboard and any modal
            tracker.draw_landmarks(
                frame,
                results
            )

            if finger_position:

                x, y = finger_position

                cv2.circle(
                    frame,
                    (x, y),
                    15,
                    (255, 0, 0),
                    cv2.FILLED
                )

                cv2.putText(
                    frame,
                    f"X: {x}, Y: {y}",
                    (x + 20, y),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.6,
                    (255, 255, 255),
                    2
                )

            # Display the video feed
            cv2.imshow("Virtual Keyboard - Webcam", frame)

            # Exit with 'q' or the X (Q) key on the virtual keyboard
            key = cv2.waitKey(1) & 0xFF

            if key == ord("q") or keyboard.quit_requested:
                break

            # Cycle PINCH -> DWELL -> DEPTH from the laptop keyboard
            if key in (ord("m"), ord("M")):
                keyboard.toggle_mode()

            # Toggle English / Arabic from the laptop keyboard
            if key in (ord("l"), ord("L")):
                keyboard.toggle_language()

    finally:
        tracker.close()
        # Release webcam resources
        cap.release()
        cv2.destroyAllWindows()

if __name__ == "__main__":
    main()