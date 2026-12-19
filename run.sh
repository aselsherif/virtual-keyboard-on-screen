
#!/bin/bash

set -e

cd "$(dirname "$0")" || exit 1

echo "Starting Virtual Keyboard..."

uv run app.py
