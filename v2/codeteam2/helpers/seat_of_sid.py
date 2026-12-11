"""seat_of_sid: the team state file, seat and manifest a Claude session id belongs to, now or earlier.

Runtime judges a helper dead when its session's seat has started since under another session id
(SPEC-api-retry-wait-2026-12-02 §4 point 4); this finds that seat from the session id alone, across every team.
"""
import json
import os
import plistlib
import sys
import tomllib
from pathlib import Path
from xml.parsers.expat import ExpatError

if (share := str(Path(__file__).resolve().parents[3] / "share")) not in sys.path:
    sys.path.insert(0, share)
from codeteam_runner_jobs import LABELS


def _manifests(agents: Path) -> list[Path]:
    # Teams run different checkouts of codeteam-land (production and the fork), so every runner job counts,
    # whatever program it runs: one checkout's runner_jobs would miss the other's teams.
    seen = {}
    for plist in sorted(path for label in LABELS for path in agents.glob(f"{label}.*.plist")):
        try:
            args = plistlib.loads(plist.read_bytes()).get("ProgramArguments", [])
        except (OSError, ValueError, ExpatError, AttributeError):
            continue
        if isinstance(args, list) and len(args) == 4:
            seen.setdefault(Path(os.path.expanduser(args[2])), None)
    return list(seen)


def _state_path(manifest: Path) -> Path | None:
    # Read with tomllib, not Team: Team exits on a bad manifest and makes folders.
    try:
        m = tomllib.loads(manifest.read_text())
        root = Path(os.path.expanduser(m["worktree_root"] if "worktree_root" in m else f"~/devlop/{m['product']}-team"))
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return root / "team" / "v2" / "state.json"


def _holds(rec: dict, sid: str) -> bool:
    earlier = rec.get("earlier_sids") or []
    return sid == rec.get("sid") or (
        isinstance(earlier, list) and any(isinstance(e, dict) and e.get("sid") == sid for e in earlier))


def seat_of_sid(sid: str, agents: Path = Path.home() / "Library" / "LaunchAgents") -> tuple[Path, str, Path] | None:
    """(state.json path, seat key, manifest path) of the first seat whose current or earlier sid is sid, in plist
    name order; the manifest path is the one named by the runner job the team was found through, ~ expanded.
    None when no team's seat has held it. Unreadable plists, manifests and states are skipped."""
    for manifest in _manifests(Path(agents)):
        state = _state_path(manifest)
        if state is None:
            continue
        try:
            data = json.loads(state.read_text())
        except (OSError, ValueError):
            continue
        if not isinstance(data, dict):
            continue
        for key, rec in data.items():
            if isinstance(rec, dict) and _holds(rec, sid):
                return state, key, manifest
    return None
