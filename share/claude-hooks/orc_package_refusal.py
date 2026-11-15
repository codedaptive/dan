"""Why the orc zone may not write a path, or None when it may (R-41: "The orc zone's walls hold
only root files, docs, manifests and scripts. Its guard refuses an edit inside a code package
folder and names the lane that should own it.").

zone-guard.py asks it before every write the orchestrator's session makes. Only the team's
trees count: the team root (the manifest's worktree_root) and the repo checkout (its `repo`).
The lanes and their areas come from lane_walls, read as the orc's walls (lane "orc", zone "."),
so the owner it names is the one push-up and the lanes' guards would name.
"""
import os
import tomllib
from pathlib import Path

import lane_walls
from code_package_folder import code_package_folder


def _under(real: str, folder: Path) -> bool:
    top = os.path.realpath(folder)
    return real == top or real.startswith(top + os.sep)


def _repo_root(real: str) -> Path | None:
    """The nearest folder at or above real holding .git or .jj (a git worktree or a jj workspace)."""
    p = Path(real)
    return next((a for a in [p, *p.parents] if (a / ".git").exists() or (a / ".jj").exists()), None)


def _owner(walls: lane_walls.Walls, rels: tuple[str, str]) -> str | None:
    """The lane that owns the file or else its package; ORCHESTRATOR is what refused_by says for
    a path no lane holds, so it is no owner here. Failing both, a whole-repo lane (path ".")
    covers it."""
    for rel in rels:
        who = lane_walls.refused_by(rel, walls)
        if who not in (None, lane_walls.ORCHESTRATOR):
            return who
    return next((n for n, r in walls.lanes.items()
                 if isinstance(r, dict) and str(r.get("path", "")).strip("/") == "."), None)


def orc_package_refusal(path: str | Path, manifest: str | Path, codeteam_home: str | Path) -> str | None:
    """The refusal for an orc write to path, naming the package and its lane, or None when the
    path is outside the team's trees, outside any repository, not in a code package folder, or
    one the manifest's orchestrator_owns names (file or package)."""
    with open(manifest, "rb") as f:
        m = tomllib.load(f)
    team_root = Path(m.get("worktree_root") or f"~/devlop/{m.get('product', '')}-team").expanduser()
    repo = Path(str(m.get("repo", ""))).expanduser()
    real = os.path.realpath(path)
    if not (_under(real, team_root) or (m.get("repo") and _under(real, repo))):
        return None
    root = _repo_root(real)
    pkg = code_package_folder(real, root) if root else None
    if pkg is None:
        return None
    rel = os.path.relpath(real, root)
    pkg_rel = os.path.relpath(pkg, root)
    walls = lane_walls.load_walls(lane="orc", zone=".", owns=(), team_json=team_root / "team" / "team.json",
                                  codeteam_home=codeteam_home, manifest=manifest)
    if walls.orchestrator_owned(rel) or walls.orchestrator_owned(pkg_rel):
        return None
    lane = _owner(walls, (rel, pkg_rel))
    if lane is None:
        return f"`{pkg_rel}` has no lane; its code would fall to the orc zone (R-41)"
    return (f"`{pkg_rel}` is a code package folder, lane {lane}'s (R-41): the orc zone holds only "
            f"root files, docs, manifests and scripts; send the change to lane {lane}")
