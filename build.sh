#!/usr/bin/env bash
# Builds the Linux executable: dist/PdfReader
# Run this ON Linux (or WSL) -- PyInstaller cannot cross-compile.
set -e
python3 -m venv venv --upgrade-deps 2>/dev/null || true
./venv/bin/pip install -q -r requirements.txt pyinstaller
./venv/bin/pyinstaller --noconfirm pdfreader.spec
