from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("INSIGHTIQ_DATA_DIR", "/tmp/insightiq")

BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from main import app  # noqa: E402, F401
