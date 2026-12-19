"""Web app: the virtual keyboard inside Streamlit.

Hand tracking and the keyboard's Python code both run in the user's browser
(see web/app.js), so this server only hands out files. Run it with:

    uv run streamlit run app.py

``streamlit run`` detects the ``app`` object below. ``st.App`` serves extra
routes next to Streamlit's own: the keyboard page, the Python files it runs
in the browser, and the hand model. The Streamlit page itself is
src/streamlit_ui.py.
"""

from pathlib import Path

import streamlit as st
from starlette.routing import Mount
from starlette.staticfiles import StaticFiles

ROOT = Path(__file__).resolve().parent


def file_routes(prefix=""):
    """The files the browser loads, under ``prefix`` (e.g. "/base")."""
    return [
        Mount(prefix + "/web", StaticFiles(directory=ROOT / "web", html=True)),
        Mount(prefix + "/src", StaticFiles(directory=ROOT / "src")),
        Mount(prefix + "/models", StaticFiles(directory=ROOT / "models")),
    ]


def routes_under_base_path():
    """The file routes, also under ``server.baseUrlPath`` when one is set.

    Streamlit moves its own routes under that path but not ours. (Streamlit
    Community Cloud adds its "/~/+/" prefix in its proxy instead, so there
    the plain routes are the ones used.)
    """
    base = (st.config.get_option("server.baseUrlPath") or "").strip("/")
    if not base:
        return file_routes()
    return file_routes(f"/{base}") + file_routes()


app = st.App(ROOT / "src" / "streamlit_ui.py", routes=routes_under_base_path())
