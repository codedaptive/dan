"""Why the orc zone may not write a path, or None when it may (R-41: "The orc zone's walls hold
only root files, docs, manifests and scripts. Its guard refuses an edit inside a code package
folder and names the lane that should own it.").

zone-guard.py asks it, for the orchestrator's session, before each edit, each shell write the
guard checks (redirects, tee, sed -i, cp, mv, rm, touch, ...) and each path of git rm and git mv
(`.` judged as git's working folder, `:/` as the repository top). Only the team's trees count:
the team root (the manifest's worktree_root) and the repo checkout (its `repo`). A folder is
refused when a code package folder lies inside it (`rm -rf crates`), and a path with glob
characters in any part is judged by what it matches (`rm -rf crates/*`, `crates/*/src/x.rs`),
or as written when it matches nothing (a new `crates/cli/src/*.zz` is inside crates/cli). The
lanes and their areas come from lane_walls, read as the orc's walls (lane "orc", zone "."), so
the owner it names is the one push-up and the lanes' guards would name; the orc itself is never
named.

The orc check refuses what it recognises; shell forms not listed are accepted limits, as for
the guard's other checks. Accepted limits: folders above any repository (no .git or .jj at or
above, e.g. <team>/wo) are not searched; a package under a WALK_SKIP folder name is not found by
the downward search (an edit inside it is still caught, upward); git pathspecs with other
`:(magic)` forms, and `-A`; and the guard's existing fail-open forms (`cd $VAR`, `-C "$S"`,
xargs, find -exec, eval'd variables, interpreter writes such as python -c).
"""
import glob
import os
import tomllib
from pathlib import Path

import lane_walls
from code_package_folder import PACKAGE_MARKERS, code_package_folder

GLOB_CHARS = frozenset("*?[")
# Not searched for a package below a folder: version control and build output, which hold no
# package of their own and can be huge (the guard runs before every orc write).
WALK_SKIP = frozenset({".git", ".jj", "target", "cargo-target", ".build", "node_modules", "DerivedData"})


def _under(real: str, folder: Path) -> bool:
    top = os.path.realpath(folder)
    return real == top or real.startswith(top + os.sep)


def _repo_root(real: str) -> Path | None:
    """The nearest folder at or above real holding .git or .jj (a git worktree or a jj workspace)."""
    p = Path(real)
    return next((a for a in [p, *p.parents] if (a / ".git").exists() or (a / ".jj").exists()), None)


def _package_below(folder: str, root: Path) -> Path | None:
    """The first code package folder inside folder, strictly below root, walking in sorted order
    and skipping WALK_SKIP folders; a package's own subfolders are not searched."""
    for dirpath, dirs, files in os.walk(folder):
        if Path(dirpath) != root and any(m in files for m in PACKAGE_MARKERS):
            return Path(dirpath)
        dirs[:] = sorted(d for d in dirs if d not in WALK_SKIP)
    return None


def _owner(walls: lane_walls.Walls, rels: tuple[str, str]) -> str | None:
    """The lane that owns the path or else its package; ORCHESTRATOR is what refused_by says for
    a path no lane holds, so it is no owner here, nor is the orc's own lane. Failing both, a
    whole-repo lane (path ".") covers it, never the orc itself (load_walls' fallback when
    team.json cannot be read)."""
    for rel in rels:
        who = lane_walls.refused_by(rel, walls)
        if who not in (None, lane_walls.ORCHESTRATOR, walls.lane):
            return who
    return next((n for n, r in walls.lanes.items() if n != walls.lane
                 and isinstance(r, dict) and str(r.get("path", "")).strip("/") == "."), None)


def _refusal(real: str, m: dict, manifest: str | Path, codeteam_home: str | Path) -> str | None:
    """orc_package_refusal for one real path, the manifest already read as m."""
    team_root = Path(m.get("worktree_root") or f"~/devlop/{m.get('product', '')}-team").expanduser()
    if not (_under(real, team_root) or (m.get("repo") and _under(real, Path(str(m["repo"])).expanduser()))):
        return None
    root = _repo_root(real)
    if root is None:
        return None
    pkg = code_package_folder(real, root) or (_package_below(real, root) if os.path.isdir(real) else None)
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


def orc_package_refusal(path: str | Path, manifest: str | Path, codeteam_home: str | Path) -> str | None:
    """The refusal for an orc write to path, naming the package and its lane, or None when the
    path is outside the team's trees, outside any repository, neither in nor holding a code
    package folder, or one the manifest's orchestrator_owns names (path or package). A missing,
    unreadable or bad-TOML manifest gives None, as lane_walls.load_walls takes it. A path with
    glob characters anywhere is judged by each match in sorted order, the first refusal returned,
    or as written when it matches nothing."""
    try:
        with open(manifest, "rb") as f:
            m = tomllib.load(f)
    except (OSError, tomllib.TOMLDecodeError):
        return None
    paths = (sorted(glob.glob(str(path))) or [path]) if GLOB_CHARS & set(str(path)) else [path]
    return next(filter(None, (_refusal(os.path.realpath(p), m, manifest, codeteam_home) for p in paths)), None)
