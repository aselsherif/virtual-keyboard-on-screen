"""Web version of the virtual keyboard.

The browser streams the webcam to this app with WebRTC, every frame goes
through the same pipeline as the desktop app, and the drawn frame is
streamed back. Run it with:

    uv run streamlit run src/streamlit_app.py
"""

import threading

import av
import cv2
import streamlit as st
from streamlit_webrtc import VideoProcessorBase, WebRtcMode, webrtc_streamer

from hand_tracker import HandTracker
from keyboard import VirtualKeyboard
from performance import PerformanceTracker
from pipeline import FrameStatusTracker, process_frame

# The keyboard is laid out in pixels for a 1280 px wide frame
FRAME_WIDTH = 1280

# A public STUN server is enough on localhost. A deployed app also needs a
# TURN server: put its details in .streamlit/secrets.toml as ice_servers.
DEFAULT_ICE_SERVERS = [{"urls": ["stun:stun.l.google.com:19302"]}]


class KeyboardProcessor(VideoProcessorBase):

    def __init__(self):
        self.tracker = HandTracker(mark_pinch=True)
        self.keyboard = VirtualKeyboard(
            position_x=100,
            position_y=500,
            show_quit_key=False
        )
        self.status_tracker = FrameStatusTracker()
        self.metrics = PerformanceTracker()
        # recv() runs on a worker thread, the buttons on Streamlit's thread
        self.lock = threading.Lock()

    def recv(self, frame: av.VideoFrame) -> av.VideoFrame:
        image = frame.to_ndarray(format="bgr24")

        # Browsers often send a smaller frame than asked for; scale it to
        # the width the keyboard was laid out for, keeping the aspect ratio
        height, width, _ = image.shape
        if width != FRAME_WIDTH:
            new_height = round(height * FRAME_WIDTH / width)
            image = cv2.resize(image, (FRAME_WIDTH, new_height))

        with self.lock:
            image = process_frame(
                image,
                self.tracker,
                self.keyboard,
                status_tracker=self.status_tracker,
                metrics=self.metrics,
            )

        return av.VideoFrame.from_ndarray(image, format="bgr24")

    def on_ended(self):
        self.tracker.close()


def get_ice_servers():
    # Missing secrets raise different errors across Streamlit versions
    try:
        servers = st.secrets["ice_servers"]
    except Exception:
        return DEFAULT_ICE_SERVERS

    return [dict(server) for server in servers]


st.set_page_config(page_title="Virtual Keyboard", page_icon="⌨️", layout="wide")
st.title("Virtual Keyboard")
st.caption(
    "Point at a key with your index finger, then pinch (PINCH), hold still (DWELL), "
    "or move your finger toward the camera (DEPTH) to press it."
)

context = webrtc_streamer(
    key="virtual-keyboard",
    mode=WebRtcMode.SENDRECV,
    video_processor_factory=KeyboardProcessor,
    rtc_configuration={"iceServers": get_ice_servers()},
    media_stream_constraints={
        "video": {
            "width": {"ideal": 1280},
            "height": {"ideal": 720},
        },
        "audio": False,
    },
    async_processing=True,
)

processor = context.video_processor

# Replace the laptop shortcuts (M, L) of the desktop app
with st.sidebar:
    st.header("Controls")

    if processor is None:
        st.info("Press START to turn on the camera.")
    else:
        if st.button("Toggle PINCH / DWELL / DEPTH (M)", use_container_width=True):
            with processor.lock:
                processor.keyboard.toggle_mode()

        if st.button("Toggle EN / AR (L)", use_container_width=True):
            with processor.lock:
                processor.keyboard.toggle_language()

        if st.button("Copy text", use_container_width=True):
            with processor.lock:
                processor.keyboard.copy_typed_text()

        if st.button("Clear text", use_container_width=True):
            with processor.lock:
                processor.keyboard.clear_all()


# Streamlit only reruns on user input, so poll the typed text
@st.fragment(run_every=0.5)
def show_typed_text():
    current = context.video_processor
    if current is None:
        return

    with current.lock:
        text = current.keyboard.typed_text
        mode = current.keyboard.mode
        language = current.keyboard.language

        copy_feedback = current.keyboard.copy_feedback
        shift_active = current.keyboard.shift_active
        caps_lock = current.keyboard.caps_lock

    st.markdown(
        f"**Mode:** {mode} · **Language:** {language} · "
        f"**Shift:** {'ON' if shift_active else 'off'} · "
        f"**Caps:** {'ON' if caps_lock else 'off'}"
    )
    st.code(text or " ", language=None)
    if copy_feedback:
        st.caption(copy_feedback)
    st.caption(
        "Copy uses the system clipboard on the machine running the app. "
        "The code block above also has a built-in copy button."
    )


show_typed_text()
