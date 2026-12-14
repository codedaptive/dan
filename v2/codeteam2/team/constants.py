"""Paths and defaults several of the team package's files use. This file is v2/codeteam2/team/constants.py, so v2
is parents[2]."""
from pathlib import Path


V2_DIR = Path(__file__).resolve().parents[2]
CT_HOME = V2_DIR.parent
TEAMS = CT_HOME / "teams"
CODETEAM2 = V2_DIR / "bin" / "codeteam2"
