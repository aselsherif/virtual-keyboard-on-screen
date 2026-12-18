import asyncio
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

try:
    from starlette.websockets import WebSocketDisconnect

    import web_server
except ImportError:  # the web extra isn't installed
    web_server = None

from test_browser_runtime import browser_hand


class FakeSocket:
    """Plays a list of browser messages, records what the server sends."""

    def __init__(self, messages):
        self.incoming = [json.dumps(m) for m in messages]
        self.sent = []
        self.closed_with = None

    async def accept(self):
        pass

    async def receive_text(self):
        if not self.incoming:
            raise WebSocketDisconnect()
        return self.incoming.pop(0)

    async def send_text(self, text):
        self.sent.append(json.loads(text))

    async def close(self, code=1000):
        self.closed_with = code


def frame(hands, height=720, **extra):
    return {"type": "frame", "id": 1, "width": 1280, "height": height,
            "brightness": 120.0, "hands": hands, **extra}


@unittest.skipIf(web_server is None, "web extra (starlette) not installed")
class KeyboardSocketTest(unittest.TestCase):

    def run_socket(self, messages):
        socket = FakeSocket(messages)
        asyncio.run(web_server.keyboard_socket(socket))
        return socket

    def test_frame_returns_draw_commands_and_state(self):
        socket = self.run_socket([
            {"type": "action", "name": "toggle_keyboard"},
            frame([browser_hand()]),
        ])
        state_reply, frame_reply = socket.sent
        self.assertEqual(state_reply["type"], "state")
        self.assertEqual(frame_reply["type"], "frame")
        self.assertEqual(frame_reply["id"], 1)
        self.assertTrue(any(op[0] == "rect" for op in frame_reply["ops"]))
        self.assertIn("text", frame_reply["state"])
        self.assertIsNone(socket.closed_with)

    def test_bad_landmarks_close_the_connection(self):
        hand = browser_hand()
        hand["landmarks"] = hand["landmarks"][:5]
        socket = self.run_socket([frame([hand])])
        self.assertEqual(socket.closed_with, 1003)
        self.assertEqual(socket.sent, [])

    def test_too_many_hands_or_bad_size_are_rejected(self):
        for message in (frame([browser_hand()] * 3), frame([], height=10_000)):
            socket = self.run_socket([message])
            self.assertEqual(socket.closed_with, 1003)

    def test_unknown_action_is_rejected(self):
        socket = self.run_socket([{"type": "action", "name": "quit"}])
        self.assertEqual(socket.closed_with, 1003)


if __name__ == "__main__":
    unittest.main()
