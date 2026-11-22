"""Puts the repo's share/ on sys.path once, so the pytest files here import share modules by name.

No fixtures and no hooks: this folder also holds other lanes' tests. The hyphenated scripts here run as
`python3 FILE`, never load this file, and set up their own imports.
"""
import sys
from pathlib import Path

SHARE = str(Path(__file__).resolve().parents[3] / "share")
if SHARE not in sys.path:
    sys.path.insert(0, SHARE)
