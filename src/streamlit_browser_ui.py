"""Streamlit page that embeds the two browser prototypes.

Each option runs in an iframe served by this same Streamlit server (see
app.py). Streamlit's iframes allow the camera and the
clipboard, so both work as they do on their own.
"""

from urllib.parse import urlparse

import streamlit as st

OPTIONS = {
    "Option 1: Python in the browser (Pyodide)": "web/option1-pyodide/?embedded",
    "Option 2: landmarks to this server (WebSocket)": "web/option2-websocket/?embedded",
}


def app_base_path():
    """The path the app is served under, ending in "/".

    Locally that's "/". Streamlit Community Cloud serves the app under a
    prefix ("/~/+/"), and a link to "/web/..." would leave the app.
    """
    url = st.context.url
    path = urlparse(url).path if url else "/"
    return path if path.endswith("/") else path + "/"

st.set_page_config(page_title="Virtual Keyboard (browser)", page_icon="⌨️", layout="wide")
st.title("Virtual Keyboard")
st.caption(
    "Hand tracking runs in your browser with MediaPipe JS. Pick where the "
    "keyboard's Python code runs."
)

choice = st.radio("Where Python runs", list(OPTIONS), horizontal=True)
st.iframe(app_base_path() + OPTIONS[choice], height=1000, alt=choice)
