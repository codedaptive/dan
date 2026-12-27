import json
import os
from pathlib import Path

from dan.hooks.zone_guard.make_dir_refusal import make_dir_refusal

from dan.hooks.words.config import PKG_ROUTE
from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.check_clean_folder import check_clean_folder
from dan.hooks.zone_guard.guard_allow import guard_allowed
from dan.hooks.zone_guard.in_zone_rel import in_zone_rel
from dan.hooks.zone_guard.lane_copy import lane_copy
from dan.hooks.zone_guard.parse_make_args import parse_make_args
from dan.hooks.zone_guard.protected import protected
from dan.hooks.zone_guard.refuses_run import refuses_run
from dan.hooks.zone_guard.repo_rel import repo_rel
from dan.hooks.zone_guard.resolve import resolve
from dan.hooks.zone_guard.shell_rewrites import shell_rewrites
from dan.hooks.zone_guard.worktree_root import worktree_root

_LANE_TARGETS = {"help", "zone-test", "zone-test-one", "zone-test-status", "warm",
                "test-one", "test-one-no-features", "test-repeat", "build-one",
                "public-docs", "check-public-docs", "pg-status", "list", "clippy-one",
                "test-shape", "test-times", "pg-up", "pg-down", "clean", "zone-clean", "tingclean"}
_SCOPED_TARGETS = {"check-windows": "WINDOWS_PKGS", "zone-check": "DIR"}
_LOCKED_VARS = {"ZONE_TEST", "ZONE_ROOT", "ZONE_TOOL", "CLEAN_DIRS"}
_UNPLAIN_NAME_CHARS = frozenset("$\\(){}")


def _zone_targets(ctx):
    try:
        return set(json.loads(ctx.ports.files.read_text(ctx.CT_HOME / 'zone' / 'zone-targets.json')).get(ctx.ZONE, []))
    except (OSError, ValueError):
        return set()


def _values(assigned: list[tuple[str, str | None]], name: str) -> list[str]:
    return [value for known, value in assigned if known == name and value is not None]


def _check_make_vars(ctx, assigned: list[tuple[str, str | None]]) -> None:
    """Refuse a name make would expand or join, a locked name, a DIR or ZONE set by define, and any ZONE that is not
    the lane's."""
    set_names = {name for name, _ in assigned}
    for name in sorted(set_names):
        if not _UNPLAIN_NAME_CHARS.isdisjoint(name):
            deny(f"{PKG_ROUTE}make with the variable name `{name}` (make expands or joins it, so the guard cannot "
                 "tell what variable it sets); name the variable plainly")
    for k in sorted(_LOCKED_VARS):
        if k in set_names:
            harm = "delete folders the zone did not name" if k == "CLEAN_DIRS" else "run other code"
            deny(f"{PKG_ROUTE}make with {k}= (it would let a zone target {harm}); run make without setting {k}")
    for name in ("DIR", "ZONE"):
        if (name, None) in assigned:
            deny(f"make {name}= set by define (the guard cannot read the value make gives it)")
    for value in _values(assigned, "ZONE"):
        if value.strip().strip("/") != ctx.ZONE:
            deny(f"make ZONE={value}")


def _check_make_dir(ctx, value: str, mdir: str | None, root: str, rel_m: str | None) -> None:
    """Check one DIR value against lane boundaries.

    A DIR containing '$' is not checked here: the folder it names is not known until make
    expands it. The caller's own-Makefile and target checks still apply to it. A relative
    DIR is refused at the first item make_dir_refusal names: the DIR itself, or for a
    comma list of dotted Python names an item whose module file is missing or outside.
    A path the allow list lists for runs (guard_allow) counts as inside, for either form of DIR.
    """
    d = value.strip().rstrip("/") or "."
    if "$" in d:
        return
    if os.path.isabs(ctx.expand(d)):
        p = resolve(ctx, d, root)
        if refuses_run(ctx, p):
            deny(f"make DIR={d}", ask=(p, "run"))
    else:
        _check_relative_dir(ctx, d, mdir, root, rel_m)


def _check_relative_dir(ctx, d: str, mdir: str, root: str, rel_m: str | None) -> None:
    """Refuse the relative DIR d at the first item make_dir_refusal names (_check_make_dir says which)."""
    # mdir outside the lane's copies got here only by being on the allow list: DIR is read from it
    base = mdir if (not lane_copy(ctx, mdir) or (rel_m and in_zone_rel(ctx, rel_m))) else root
    item = make_dir_refusal(ctx, d, base, root, lambda rel: _relative_inside(ctx, root, rel))
    if item is not None:
        # only a DIR that is itself a path gets the ask, never a dotted module name
        path_item = item == d and ("/" in d or ctx.ports.files.exists(os.path.join(base, d)))
        deny(f"make DIR={item}", ask=(resolve(ctx, item, base), "run") if path_item else None)


def _relative_inside(ctx, root: str, rel: str) -> bool:
    """Whether a relative DIR item (rel, from make_dir_refusal: relpath(realpath(f), root), so root joined with it is
    the real path) is in the lane's zone in one of its own copies, or on the allow list for runs. root can be another
    worktree when a listed make folder sits in one, so the zone test also asks that the path is a lane copy."""
    real = os.path.normpath(os.path.join(root, rel))
    return (lane_copy(ctx, real) and in_zone_rel(ctx, rel)) or guard_allowed(ctx, real, "run")


def _check_make_folder(ctx, folder: str, what: str) -> None:
    if protected(ctx, folder) and not lane_copy(ctx, folder) and not guard_allowed(ctx, folder, "run"):
        deny(f"{what} (not one of this lane's worktrees)", ask=(folder, "run"))


def _zone_makefile(ctx, path: str) -> bool:
    """Whether the makefile path is in the lane's zone in one of its own copies; one the shell may rewrite is not."""
    rel = repo_rel(ctx, path)
    return not shell_rewrites(path) and lane_copy(ctx, path) and bool(rel) and in_zone_rel(ctx, rel)


def check_make(ctx, args: list[str], cwd: str | None, envs: dict[str, str]) -> None:
    mdir, assigned, targets, makefiles, given = parse_make_args(ctx, args, cwd, envs)
    if not any(protected(ctx, p) for p in (mdir, *makefiles)):
        return
    _check_make_folder(ctx, mdir, f"make in `{mdir}`")
    for path in makefiles:
        folder = os.path.dirname(path)
        _check_make_folder(ctx, folder, f"make -f `{path}` from `{folder}`")
    _check_make_vars(ctx, assigned)
    check_clean_folder(ctx, targets, mdir)
    root = str(worktree_root(ctx, mdir) or mdir)
    rel_m = repo_rel(ctx, mdir)
    for value in _values(assigned, "DIR"):
        _check_make_dir(ctx, value, mdir, root, rel_m)
    if (rel_m and in_zone_rel(ctx, rel_m) and ctx.ports.files.exists(Path(mdir) / 'Makefile')
            and all(_zone_makefile(ctx, path) for path in makefiles)):
        return
    _check_make_targets(ctx, targets, given)


def _check_make_targets(ctx, targets: list[str], given: set[str]) -> None:
    """Refuse targets make would expand, unscoped targets and whole-product targets unavailable to the lane."""
    for tgt in targets or ["help"]:
        if tgt.startswith("$"):
            deny(f"make target `{tgt}` (make expands it, so the guard cannot tell which target runs; name the target "
                 "plainly)")
        if tgt in _SCOPED_TARGETS:
            var = _SCOPED_TARGETS[tgt]
            if var not in given:
                deny(f"make {tgt} without {var}= (it would reach the whole product; give {var}=<a path in your zone>)")
            continue
        if tgt in _zone_targets(ctx):
            continue
        if tgt not in _LANE_TARGETS:
            deny(f"make target `{tgt}` (a whole-product target; lanes run make zone-test, "
                 "zone-test-one, zone-test-status, zone-check DIR=<zone>, warm)")
