"""The Streamlit page: a title and the keyboard page in a frame.

The keyboard page (web/index.html) is served by this same Streamlit server
(see app.py). Streamlit's frames allow the camera and the clipboard.
"""

import streamlit as st

# The frame starts as this small page, which moves itself to the keyboard
# page next to the Streamlit app. Only the browser knows the app's real
# address: Streamlit Community Cloud serves it under "/~/+/", and
# st.context.url doesn't include that part.
REDIRECT_PAGE = """<!DOCTYPE html>
<script>
  let base = "/";
  try {
    // The Streamlit app's own frame, e.g. https://….streamlit.app/~/+/
    base = window.parent.location.pathname.replace(/[^/]*$/, "");
  } catch (error) {
    console.warn("Could not read the app's address", error);
  }
  location.replace(base + "web/?embedded");
</script>
"""

st.set_page_config(page_title="Virtual Keyboard", page_icon="⌨️", layout="wide")
st.title("Virtual Keyboard")
st.caption(
    "Point at a key with your index finger, then pinch (PINCH), hold still "
    "(DWELL), or move your finger toward the camera (DEPTH) to press it. "
    "The video stays in your browser."
)

# The page sets the frame's height to fit its content once it has loaded
st.iframe(REDIRECT_PAGE, height=1000, alt="Virtual keyboard")
