"""Why the orchestrator may not write a path, or None when it may (D587, Bob's rule R-41,
2026-11-14: the orchestrator holds no code package and runs no coders; it holds only root files,
docs, manifests and scripts, and its guard refuses an edit inside a code package folder and names
the lane that should own it).

zone-guard.py asks it, for the orchestrator's session (ORC_ZONE), before each edit, each shell
write the guard checks (redirects, tee, sed -i, cp, mv, rm, touch, ...), each path git rm, mv,
restore, checkout and stash push name (orc_pathspec.py reads the pathspec) and the repository
top of git clean, reset --hard/--merge/--keep, stash pop/apply/branch, a stash push or save with
no pathspec (so a bare `git stash` in a tree holding a package is refused), and rm, mv,
restore (not --staged alone), checkout or stash push with --pathspec-from-file. Only the team's trees count:
the team root (session_root's: the manifest's worktree_root, else ~/devlop/team-<resolved manifest's stem>)
and the repo checkout (its `repo`). A folder is
refused when a code package folder lies inside it (`rm -rf crates`), and a path with glob
characters in any part is judged by what it matches (`rm -rf crates/*`, `crates/*/src/x.rs`), or
as written when it matches nothing (a new `crates/cli/src/*.zz` is inside crates/cli). A package
is judged against its tree top: the nearest .git at or above it, else by position
<team>/wo/<lane>/<name> or <team>/zwt/<lane>; a marker folder that is its own tree top is no package. Inside the team
root a path with no tree top is still searched, and a package found there has no lane. The lanes
and their areas come from lane_walls, read as the orchestrator's walls (lane "orc", zone "."), so
the owner it names is the lane whose area covers the path; the orc itself is never named.
orchestrator_owns is not read, so an orchestrator_owns path inside a package is refused too and
named for the lane that covers it.

What is checked:
- IN: any write or removal that would change a file inside a code package folder, including
  removing a folder that contains a package. A pathspec file is not read: a git command that
  writes the worktree from --pathspec-from-file is judged by the whole repository top.
- OUT (accepted limits): the guard's existing fail-open forms (`cd $VAR`, the words xargs reads
  from stdin, find's `{}` and similar), interpreter writes (python -c, perl -e, awk), git aliases, git merge (it brings
  reviewed content, and the orchestrator's merges need it; D587), git add (staging writes no
  file), a branch switch (git switch; git checkout <branch>, whose name is judged as a path and
  passes unless it names a package folder), and exclude pathspecs (`:!`, `:^`,
  `:(exclude)`), which are not writes and are skipped. Also, by construction of the
  search: a WALK_SKIP folder is checked for a marker directly inside it but not walked into, so
  a package deeper inside one is not found from above (an edit inside it is still caught).
"""
import os
from pathlib import Path

from dan.model.errors import ManifestError
from dan.paths import walls as lane_walls
from dan.hooks.team_folder import team_folder
from dan.hooks.zone_guard.code_package_folder import PACKAGE_MARKERS, code_package_folder

GLOB_CHARS = frozenset("*?[")
# Folders not walked into when searching for a package below a folder: version control
# folders and build output, which can be huge (the guard runs before every orc write).
WALK_SKIP = frozenset({".git", "target", "cargo-target", ".build", "node_modules", "DerivedData"})
# A tree's top by position below the team root: a work order tree, wo/<lane>/<name> (3 parts),
# and a lane's zone folder, zwt/<lane> (2).
TREE_DEPTH = {"wo": 3, "zwt": 2}


def _under(ctx, real: str, folder: Path) -> bool:
    top = ctx.ports.files.realpath(folder)
    return real == top or real.startswith(top + os.sep)


def _tree_top(ctx, real: Path, team: Path | None) -> Path | None:
    """The nearest folder at or above real holding .git, else by position the
    wo/<lane>/<name> or zwt/<lane> folder of the (real) team root that real lies in, else None."""
    repo = next((a for a in [real, *real.parents] if ctx.ports.files.exists(a / '.git')), None)
    if repo is not None or team is None or team not in real.parents:
        return repo
    parts = real.relative_to(team).parts
    n = TREE_DEPTH.get(parts[0], 0)
    return team.joinpath(*parts[:n]) if n and len(parts) >= n else None


def _package_below(ctx, folder: str, team: Path | None) -> tuple[Path, Path | None] | None:
    """The first code package folder inside folder and its tree top, walking in sorted order; a
    package's own subfolders are not searched, a tree top's are. A WALK_SKIP folder is not walked
    into, but counts when a marker lies directly inside it."""
    for dirpath, dirs, files in ctx.ports.files.walk(folder):
        here = Path(dirpath)
        found = [here] if any(m in files for m in PACKAGE_MARKERS) else []
        found += [here / d for d in sorted(dirs)
                  if d in WALK_SKIP and any(ctx.isfile(here / d / m) for m in PACKAGE_MARKERS)]
        for pkg in found:
            top = _tree_top(ctx, pkg, team)
            if pkg != top:
                return pkg, top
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


def _refusal(ctx, real: str, m: dict, team_root: Path | None, codeteam_home: str | Path) -> str | None:
    """orc_package_refusal for one real path, the manifest already read as m and its team root expanded, or
    None when it has none: then only the repo checkout counts."""
    team = Path(ctx.ports.files.realpath(team_root)) if team_root else None
    in_team = team_root is not None and _under(ctx, real, team_root)
    if not (in_team or (m.get("repo") and _under(ctx, real, ctx.expanded(Path(str(m['repo'])))))):
        return None
    top = _tree_top(ctx, Path(real), team)
    if top is None and not in_team:
        return None
    pkg = code_package_folder(ctx.ports.files, real, top or team)
    found = (pkg, top) if pkg else (_package_below(ctx, real, team) if ctx.isdir(real) else None)
    if found is None:
        return None
    pkg, top = found
    if top is None:
        return f"`{os.path.relpath(pkg, team)}` has no lane; its code would fall to the orc zone (R-41)"
    pkg_rel = os.path.relpath(pkg, top)
    rel = os.path.relpath(real, top) if _under(ctx, real, top) else pkg_rel
    walls = ctx.load_walls(lane="orc", zone=".", owns=(),
                           team_json=team_root / "team" / "team.json" if team_root else None,
                           codeteam_home=codeteam_home)
    lane = _owner(walls, (rel, pkg_rel))
    if lane is None:
        return f"`{pkg_rel}` has no lane; its code would fall to the orc zone (R-41)"
    return (f"`{pkg_rel}` is a code package folder, lane {lane}'s (R-41): the orc zone holds only "
            f"root files, docs, manifests and scripts; send the change to lane {lane}")


def orc_package_refusal(ctx, path: str | Path, manifest: str | Path, codeteam_home: str | Path) -> str | None:
    """The refusal for an orc write to path, naming the package and its lane, or None when the
    path is outside the team root and the repo checkout, or in no tree and outside the team root,
    or neither in nor holding a code package folder. The team root is session_root's: the
    manifest's worktree_root, else ~/devlop/team-<resolved manifest's stem>. An empty or
    relative worktree_root means no team root, and only the repo checkout is guarded. A missing, unreadable or
    bad-TOML manifest gives None. A path with glob characters anywhere is judged by each match in sorted order, the
    first refusal returned, or as written when it matches nothing."""
    try:
        m = ctx.ports.files.read_manifest(manifest, binary=True)
    except (OSError, ManifestError):
        return None
    team_root = team_folder(ctx, m, manifest)
    paths = (sorted(ctx.ports.files.glob(str(path))) or [path]) if GLOB_CHARS & set(str(path)) else [path]
    return next(filter(None, (_refusal(ctx, ctx.ports.files.realpath(p), m, team_root, codeteam_home)
                             for p in paths)), None)
