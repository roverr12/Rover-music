"""Rover Server (Backward-compatible entry point).

Run with ``python server.py`` or ``python run.py``.
"""

import sys
from pathlib import Path

# Add backend directory to path
ROOT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT_DIR / "backend"))

from musicku.app import ThreadingServer, run
from musicku.db import initialize_database
from musicku.handler import Handler

if __name__ == "__main__":
    port = None
    if len(sys.argv) > 1 and sys.argv[1].isdigit():
        port = int(sys.argv[1])
    run(port=port)
