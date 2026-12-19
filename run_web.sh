#!/bin/bash

set -e

cd "$(dirname "$0")" || exit 1

echo "Starting Virtual Keyboard (web)..."

uv run streamlit run app.py
