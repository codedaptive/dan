"""codeteam v2: codeteam's runtime on herdr (2026-10-24)."""

# Entry scripts and standalone consumers put only v2/ on sys.path.
import sys
from pathlib import Path

_lib = str(Path(__file__).resolve().parents[2] / "lib")
if _lib not in sys.path:
    sys.path.insert(0, _lib)
