"""Puts the repo's share/ on sys.path once, so the pytest files here import share modules by name.

The hyphenated scripts here run as `python3 FILE`, never load this file, and keep their own path line.
"""
import sys
from pathlib import Path

SHARE = str(Path(__file__).resolve().parents[2] / "share")
if SHARE not in sys.path:
    sys.path.insert(0, SHARE)
