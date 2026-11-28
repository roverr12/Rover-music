"""Rover Launcher."""

import sys
from pathlib import Path

# Ensure backend package is in python path
ROOT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT_DIR / "backend"))

from musicku.app import run

if __name__ == "__main__":
    port = None
    if len(sys.argv) > 1 and sys.argv[1].isdigit():
        port = int(sys.argv[1])
    run(port=port)
