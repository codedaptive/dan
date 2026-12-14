"""Paths relative to the installation containing this package."""
from pathlib import Path

CT_HOME = Path(__file__).resolve().parents[3]
V2_DIR = CT_HOME / "v2"
TEAMS = CT_HOME / "teams"
CODETEAM2 = V2_DIR / "bin" / "codeteam2"
