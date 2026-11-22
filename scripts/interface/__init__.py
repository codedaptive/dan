"""Helpers of scripts/interface_extract.py and scripts/interface_check.py, one public function per module."""
import sys
from pathlib import Path

# owner_of imports the walls' path rule from share/lane_path_matches.py; callers put only scripts/ on sys.path.
# Appended, so a share module never shadows one of scripts/.
sys.path.append(str(Path(__file__).resolve().parents[2] / "share"))
