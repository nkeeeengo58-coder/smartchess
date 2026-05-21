#!/usr/bin/env bash
# setup_andbuild.sh - RPi起動時に自動でリポジトリを最新化し、必要ならビルド/依存を更新する
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$HERE"

VENV_DIR=".venv"
REQUIREMENTS="requirements.txt"
BINARY_NAME="smartchecker-runner"
DIST_DIR="dist"

echo "[SmartChecker] Setup starting at $(date)"

# If this directory is a git repo, try to update it
if [ -d "$HERE/.git" ]; then
    echo "[SmartChecker] Detected git repository, fetching updates..."
    set +e
    OLD_HEAD=$(git rev-parse --short HEAD 2>/dev/null || true)
    git fetch --all --prune --quiet
    git pull --rebase --quiet || git reset --hard "origin/$(git rev-parse --abbrev-ref HEAD)" >/dev/null 2>&1 || true
    NEW_HEAD=$(git rev-parse --short HEAD 2>/dev/null || true)
    set -e
    if [ "$OLD_HEAD" != "$NEW_HEAD" ]; then
        echo "[SmartChecker] Repository updated: $OLD_HEAD -> $NEW_HEAD"
        REPO_CHANGED=1
    else
        REPO_CHANGED=0
    fi
else
    echo "[SmartChecker] Not a git repository; skipping git pull"
    REPO_CHANGED=0
fi

# If build helper exists and either repo changed or binary missing, run build
if [ -x "$HERE/build_exe.sh" ] || [ -f "$HERE/build_exe.sh" ]; then
    BIN_PATH="$HERE/$DIST_DIR/$BINARY_NAME"
    if [ "$REPO_CHANGED" -eq 1 ] || [ ! -f "$BIN_PATH" ]; then
        echo "[SmartChecker] Building/updating binary because repo changed or binary missing"
        # run build script (it creates/uses its own venv)
        /bin/bash "$HERE/build_exe.sh"
    else
        echo "[SmartChecker] Binary up-to-date; skipping build"
    fi
fi

# Ensure python dependencies for the service are installed (venv)
if [ ! -d "$VENV_DIR" ]; then
    echo "[SmartChecker] Creating virtual environment..."
    python3 -m venv "$VENV_DIR"
fi

echo "[SmartChecker] Activating venv and installing Python dependencies"
source "$VENV_DIR/bin/activate"
pip install --upgrade pip -q
if [ -f "$REQUIREMENTS" ]; then
    pip install -r "$REQUIREMENTS" -q
else
    echo "[SmartChecker] Warning: $REQUIREMENTS not found, skipping pip install"
fi

echo "[SmartChecker] Setup complete at $(date)"
