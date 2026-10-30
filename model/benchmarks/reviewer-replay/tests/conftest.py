"""Puts reviewer-replay/ on sys.path so the tests import the runner library as `rr`."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
