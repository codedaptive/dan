"""Paths several of the plugin's files use. This file is v2/codeteam2/plugin/constants.py, so v2 is parents[2]."""
from pathlib import Path


V2_DIR = Path(__file__).resolve().parents[2]
CODETEAM2 = V2_DIR / "bin" / "codeteam2"
