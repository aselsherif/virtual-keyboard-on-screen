#!/bin/bash

set -e

cd "$(dirname "$0")" || exit 1

echo "Starting Virtual Keyboard (web)..."

uv run --extra web streamlit run src/streamlit_app.py
