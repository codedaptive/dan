import json
import os
from pathlib import Path

from make_dir_refusal import make_dir_refusal                    # the item of a relative DIR refused (D577)
from zone_guard.config import CT_HOME, ZONE
from zone_guard.deny import deny
from zone_guard.guard_allow import guard_allowed
from zone_guard.in_zone_rel import in_zone_rel
from zone_guard.lane_copy import lane_copy
from zone_guard.parse_make_args import parse_make_args
from zone_guard.protected import protected
from zone_guard.refuses_run import refuses_run
from zone_guard.repo_rel import repo_rel
from zone_guard.resolve import resolve
from zone_guard.worktree_root import worktree_root

# Unconditionally listed lane targets at the repo root; scoped targets and the
# zone's configured targets are checked separately before other targets are refused.
_LANE_TARGETS = {"help", "zone-test", "zone-test-one", "zone-test-status", "warm",
                "test-one", "test-one-no-features", "test-repeat", "build-one",
                "public-docs", "check-public-docs", "pg-status", "list", "clippy-one",
                "test-shape", "test-times", "pg-up", "pg-down"}
# These targets require the named variable; DIR is also checked against the zone.
# zone-tool check defaults DIR to "." and passes it through the environment;
# a check command may ignore DIR, so naming a path does not guarantee its scope.
_SCOPED_TARGETS = {"check-windows": "WINDOWS_PKGS", "zone-check": "DIR"}
_LOCKED_VARS = {"ZONE_TEST", "ZONE_ROOT", "ZONE_TOOL"}   # would let a zone target run anything


def _zone_targets():
    try:
        return set(json.loads((CT_HOME / "zone" / "zone-targets.json").read_text()).get(ZONE, []))
    except (OSError, ValueError):
        return set()


def _check_make_vars(vars_: dict[str, str]) -> None:
    for k in _LOCKED_VARS:
        if k in vars_:
            deny(f"make with {k}= (it would let a zone target run other code)")
    if "ZONE" in vars_ and vars_["ZONE"].strip().strip("/") != ZONE:
        deny(f"make ZONE={vars_['ZONE']}")


def _check_make_dir(vars_: dict[str, str], mdir: str | None, root: str, rel_m: str | None) -> bool:
    """Check DIR against lane boundaries; return True for a DIR containing '$'.

    True makes the caller skip the own-Makefile and target checks as well. A relative
    DIR is refused at the first item make_dir_refusal names: the DIR itself, or for a
    comma list of dotted Python names an item whose module file is missing or outside.
    A path the allow list lists for runs (guard_allow) counts as inside, for either form of DIR.
    """
    if "DIR" in vars_:
        d = vars_["DIR"].strip().rstrip("/") or "."
        if "$" in d:
            return True
        if os.path.isabs(os.path.expanduser(d)):
            p = resolve(d, root)
            if refuses_run(p):
                deny(f"make DIR={d}", ask=(p, "run"))
        else:
            _check_relative_dir(d, mdir, root, rel_m)
    return False


def _check_relative_dir(d: str, mdir: str, root: str, rel_m: str | None) -> None:
    """Refuse the relative DIR d at the first item make_dir_refusal names (_check_make_dir says which)."""
    # mdir outside the lane's copies got here only by being on the allow list: DIR is read from it
    base = mdir if (not lane_copy(mdir) or (rel_m and in_zone_rel(rel_m))) else root
    item = make_dir_refusal(d, base, root, lambda rel: _relative_inside(root, rel))
    if item is not None:
        # only a DIR that is itself a path gets the ask, never a dotted module name
        path_item = item == d and ("/" in d or os.path.exists(os.path.join(base, d)))
        deny(f"make DIR={item}", ask=(resolve(item, base), "run") if path_item else None)


def _relative_inside(root: str, rel: str) -> bool:
    """Whether a relative DIR item (rel, from make_dir_refusal: relpath(realpath(f), root), so root joined with it is
    the real path) is in the lane's zone in one of its own copies, or on the allow list for runs. root can be another
    worktree when a listed make folder sits in one, so the zone test also asks that the path is a lane copy."""
    real = os.path.normpath(os.path.join(root, rel))
    return (lane_copy(real) and in_zone_rel(rel)) or guard_allowed(real, "run")


def check_make(args: list[str], cwd: str | None, envs: dict[str, str]) -> None:
    parsed = parse_make_args(args, cwd, envs)
    if parsed is None:
        return
    mdir, vars_, targets = parsed
    if not protected(mdir):
        return
    if not lane_copy(mdir) and not guard_allowed(mdir, "run"):   # a listed folder goes on through the checks below
        deny(f"make in `{mdir}` (not one of this lane's worktrees)", ask=(mdir, "run"))
    _check_make_vars(vars_)
    root = str(worktree_root(mdir) or mdir)
    rel_m = repo_rel(mdir)
    if _check_make_dir(vars_, mdir, root, rel_m):
        return
    if rel_m and in_zone_rel(rel_m) and (Path(mdir) / "Makefile").exists():
        return   # the zone's own Makefile
    _check_make_targets(targets, vars_)


def _check_make_targets(targets: list[str], vars_: dict[str, str]) -> None:
    """Refuse unscoped targets and whole-product targets unavailable to the lane."""
    for tgt in targets or ["help"]:
        if tgt.startswith("$"):
            continue
        if tgt in _SCOPED_TARGETS:
            var = _SCOPED_TARGETS[tgt]
            if var not in vars_:
                deny(f"make {tgt} without {var}= (it would reach the whole product; give {var}=<a path in your zone>)")
            continue
        if tgt in _zone_targets():
            continue
        if tgt not in _LANE_TARGETS:
            deny(f"make target `{tgt}` (a whole-product target; lanes run make zone-test, "
                 "zone-test-one, zone-test-status, zone-check DIR=<zone>, warm, test-one DIR=<zone>)")
