"""Streamlit page that embeds the two browser prototypes.

Each option runs in an iframe served by this same Streamlit server (see
app.py). Streamlit's iframes allow the camera and the
clipboard, so both work as they do on their own.
"""

import json

import streamlit as st

OPTIONS = {
    "Option 1: Python in the browser (Pyodide)": "web/option1-pyodide/?embedded",
    "Option 2: landmarks to this server (WebSocket)": "web/option2-websocket/?embedded",
}

# The frame starts as this small page, which moves itself to the option's
# page next to the Streamlit app. Only the browser knows the app's real
# address: Streamlit Community Cloud serves it under "/~/+/", and
# st.context.url doesn't include that part.
REDIRECT_PAGE = """<!DOCTYPE html>
<script>
  let base = "/";
  try {{
    // The Streamlit app's own frame, e.g. https://….streamlit.app/~/+/
    base = window.parent.location.pathname.replace(/[^/]*$/, "");
  }} catch (error) {{
    console.warn("Could not read the app's address", error);
  }}
  location.replace(base + {target});
</script>
"""


st.set_page_config(page_title="Virtual Keyboard (browser)", page_icon="⌨️", layout="wide")
st.title("Virtual Keyboard")
st.caption(
    "Hand tracking runs in your browser with MediaPipe JS. Pick where the "
    "keyboard's Python code runs."
)

choice = st.radio("Where Python runs", list(OPTIONS), horizontal=True)
st.iframe(
    REDIRECT_PAGE.format(target=json.dumps(OPTIONS[choice])),
    height=1000,
    alt=choice,
)
