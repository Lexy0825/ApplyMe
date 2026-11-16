"""Pytest path setup.

The backend is a src-less layout: tests live in ``backend/tests`` while the
package is ``backend/app``. Adding the backend directory to ``sys.path`` lets
``import app`` work without installing the project.
"""

from __future__ import annotations

import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))
