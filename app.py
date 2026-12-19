"""The virtual keyboard's entry point, for both the desktop and the web app.

    uv run app.py                  # desktop app: webcam in a window
    uv run streamlit run app.py    # web app: in the browser

Desktop: Python runs this file directly, which starts src/desktop/webcam.py.

Web: ``streamlit run`` imports this file and serves the ``app`` object below.
Hand tracking and the keyboard's Python code both run in the user's browser
(see src/streamlit/web/app.js), so this server only hands out files. ``st.App`` serves them
next to Streamlit's own routes: the keyboard page, the Python files it runs in
the browser, and the hand model. The Streamlit page is src/streamlit/ui.py.
"""

from pathlib import Path

import streamlit as st
from starlette.routing import Mount
from starlette.staticfiles import StaticFiles

ROOT = Path(__file__).resolve().parent


def file_routes(prefix=""):
    """The files the browser loads, under ``prefix`` (e.g. "/base")."""
    return [
        Mount(prefix + "/web", StaticFiles(directory=ROOT / "src" / "streamlit" / "web", html=True)),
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


if __name__ == "__main__":
    from src.desktop.webcam import main

    main()
else:
    app = st.App(ROOT / "src" / "streamlit" / "ui.py", routes=routes_under_base_path())
