
#!/bin/bash

set -e

cd "$(dirname "$0")" || exit 1

echo "Setting up Virtual Keyboard..."

# Check uv installation
if ! command -v uv &> /dev/null; then
    echo "Error: uv is not installed."
    exit 1
fi

# Install project dependencies
uv sync

echo "Setup completed successfully!"
