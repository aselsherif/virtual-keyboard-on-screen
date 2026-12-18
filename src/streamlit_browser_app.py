"""Both browser prototypes inside Streamlit, on one port.

Streamlit 1.68 runs on Starlette, and ``st.App`` mounts extra routes next
to Streamlit's own. Here they are the routes from web_server.py: the static
pages, the Python files option 1 loads, the model, and option 2's WebSocket.
``streamlit run`` detects the ``app`` object below and serves it:

    uv run streamlit run src/streamlit_browser_app.py

The Streamlit page itself is streamlit_browser_ui.py.
"""

from pathlib import Path

import streamlit as st

from web_server import routes

app = st.App(Path(__file__).with_name("streamlit_browser_ui.py"), routes=routes)
