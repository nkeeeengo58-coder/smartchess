#!/usr/bin/env bash
set -euo pipefail
# Build helper for Raspberry Pi: creates venv, installs deps, runs PyInstaller

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$HERE"

# Create venv
VENV_DIR=".venv"
python3 -m venv "$VENV_DIR"
source "$VENV_DIR/bin/activate"

pip install --upgrade pip
pip install -r requirements.txt
pip install pyinstaller

# Build single-file executable
pyinstaller --noconfirm --onefile --name smartchecker-runner runner.py

echo "Build complete: $HERE/dist/smartchecker-runner"
