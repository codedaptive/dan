"""The paths a lane owns besides its zone folder, read fresh on every hook process.

team.json follows the manifest: codeteam refreshes it when a promote changes the manifest, so a lane's
walls move without a restart (Bob's ruling Q-live-walls, D492). CODETEAM_OWNS is the copy taken at
launch; it is the fallback when team.json says nothing usable about the lane. An "owns" of null or []
is an answer (the lane owns nothing more), not a reason to fall back.
"""
import os
from pathlib import Path


from functools import partial
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
from dan.hooks.zone_guard.ownership import lane_own_owns as _owns


def _read(path):
    return Path(os.path.expanduser(path)).read_text(encoding="utf-8")


lane_own_owns = partial(_owns, _read)
