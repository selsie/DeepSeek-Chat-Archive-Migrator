#!/bin/bash
cd "$(dirname "$0")"

if ! command -v python3 &> /dev/null; then
    echo ""
    echo "[!] Python 3.9+ was not found on this Mac."
    echo "    Please install Python from https://www.python.org/downloads/"
    echo ""
    read -p "Press Enter to exit..."
    exit 1
fi

python3 build_gemini_import.py
