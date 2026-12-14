"""codeteam v2: codeteam's runtime on herdr (2026-10-24)."""

# Entry scripts and standalone consumers put only v2/ on sys.path.
import sys
from pathlib import Path

_root = Path(__file__).resolve().parents[2]
for _folder in ("lib", "share"):
    _path = str(_root / _folder)
    if _path not in sys.path:
        sys.path.insert(0, _path)
