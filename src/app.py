"""Both browser prototypes inside Streamlit, on one port.

Streamlit 1.68 runs on Starlette, and ``st.App`` mounts extra routes next
to Streamlit's own. Here they are the routes from web_server.py: the static
pages, the Python files option 1 loads, the model, and option 2's WebSocket.
``streamlit run`` detects the ``app`` object below and serves it:

    uv run --extra web streamlit run src/app.py

The Streamlit page itself is streamlit_browser_ui.py.
"""

from pathlib import Path

import streamlit as st
from web_server import make_routes


def routes_under_base_path():
    """Our routes, also under ``server.baseUrlPath`` when one is set.

    Streamlit moves its own routes under that path but not ours. (Streamlit
    Community Cloud adds its "/~/+/" prefix in its proxy instead, so there
    the plain routes are the ones used.)
    """
    base = (st.config.get_option("server.baseUrlPath") or "").strip("/")
    if not base:
        return make_routes()
    return make_routes(f"/{base}") + make_routes()


app = st.App(
    Path(__file__).with_name("streamlit_browser_ui.py"),
    routes=routes_under_base_path(),
)
