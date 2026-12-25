import json
import os
from collections import ChainMap
from collections.abc import Mapping
from pathlib import Path

from dan.hooks.zone_guard.make_dir_refusal import make_dir_refusal
from dan.hooks.zone_guard.make_dir_value import make_dir_value

from dan.hooks.words.config import RUN_ROUTE
from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.guard_allow import guard_allowed
from dan.hooks.zone_guard.in_zone_rel import in_zone_rel
from dan.hooks.zone_guard.lane_copy import lane_copy
from dan.hooks.zone_guard.lane_session import lane_session
from dan.hooks.zone_guard.parse_make_args import MAKE_VAR_RE, parse_make_args
from dan.hooks.zone_guard.protected import protected
from dan.hooks.zone_guard.refuses_run import refuses_run
from dan.hooks.zone_guard.repo_rel import repo_rel
from dan.hooks.zone_guard.resolve import resolve
from dan.hooks.zone_guard.worktree_root import worktree_root

_LANE_TARGETS = {"help", "zone-test", "zone-test-one", "zone-test-status", "warm",
                "test-one", "test-one-no-features", "test-repeat", "build-one",
                "public-docs", "check-public-docs", "pg-status", "list", "clippy-one",
                "test-shape", "test-times", "pg-up", "pg-down"}
_SCOPED_TARGETS = {"check-windows": "WINDOWS_PKGS", "zone-check": "DIR"}
_LOCKED_VARS = {"ZONE_TEST", "ZONE_TOOL"}


def _zone_targets(ctx):
    try:
        return set(json.loads(ctx.ports.files.read_text(ctx.CT_HOME / 'zone' / 'zone-targets.json')).get(ctx.ZONE, []))
    except (OSError, ValueError):
        return set()


def _check_make_vars(ctx, args: list[str], line_vars: dict[str, str]) -> None:
    """Check the variables on make's own command line `args`, which override the makefile's."""
    for k in _LOCKED_VARS:
        if k in line_vars:
            deny(f"make with {k}= (it would let a zone target run other code); run the target without `{k}=`")
    if "ZONE" in line_vars and _other_zone(ctx, line_vars["ZONE"]):
        deny(f"{RUN_ROUTE}make ZONE={line_vars['ZONE']}")
    if lane_session(ctx) and any(m[1] == "DIR" and m[2] == "!" for m in map(MAKE_VAR_RE.match, args) if m):
        deny("make with DIR!= (a `!=` value is a command whose output the guard cannot read); write the value out as "
             "DIR=<path>")


def _check_make_env(ctx, envs: dict[str, str], line_vars: dict[str, str], mdir: str) -> None:
    """Check the VAR= prefix make inherits: a ZONE_TEST value is judged as the command line it is, run from the make
    folder, and a ZONE that make's command line does not override must be the lane's own."""
    if "ZONE_TEST" in envs:
        ctx.check_command(ctx, envs["ZONE_TEST"], mdir)
    if "ZONE" in envs and "ZONE" not in line_vars and _other_zone(ctx, envs["ZONE"]):
        deny(f"{RUN_ROUTE}ZONE={envs['ZONE']} before make (it would write another zone's test records; drop ZONE=, make takes "
             "the zone from CODETEAM_ZONE)")


def _other_zone(ctx, zone: str) -> bool:
    return zone.strip().strip("/") != ctx.ZONE


def _check_make_dir(ctx, vars_: dict[str, str], variables: Mapping[str, str], mdir: str, root: str,
                    rel_m: str | None) -> None:
    """Check DIR against lane boundaries.

    In a lane session DIR is judged as the folder make_dir_value reads from it and `variables`; a command
    substitution whose output the guard cannot read is refused there. A DIR naming a variable the guard does
    not know, or holding any '$' outside a lane session, is not checked here: the folder it names is not known until
    make expands it. The caller's own-Makefile and target checks still apply to it. A relative
    DIR is refused at the first item make_dir_refusal names: the DIR itself, or for a
    comma list of dotted Python names an item whose module file is missing or outside.
    A path the allow list lists for runs (guard_allow) counts as inside, for either form of DIR.
    """
    if "DIR" not in vars_:
        return
    value = make_dir_value(ctx, vars_["DIR"].strip(), variables) if lane_session(ctx) else vars_["DIR"]
    if value is None or "$" in value:
        return
    d = value.strip().rstrip("/") or "."
    if os.path.isabs(ctx.expand(d)):
        p = resolve(ctx, d, root)
        if refuses_run(ctx, p):
            deny(f"{RUN_ROUTE}make DIR={d}", ask=(p, "run"))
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
        deny(f"{RUN_ROUTE}make DIR={item}", ask=(resolve(ctx, item, base), "run") if path_item else None)


def _relative_inside(ctx, root: str, rel: str) -> bool:
    """Whether a relative DIR item (rel, from make_dir_refusal: relpath(realpath(f), root), so root joined with it is
    the real path) is in the lane's zone in one of its own copies, or on the allow list for runs. root can be another
    worktree when a listed make folder sits in one, so the zone test also asks that the path is a lane copy."""
    real = os.path.normpath(os.path.join(root, rel))
    return (lane_copy(ctx, real) and in_zone_rel(ctx, rel)) or guard_allowed(ctx, real, "run")


def check_make(ctx, args: list[str], cwd: str | None, envs: dict[str, str]) -> None:
    parsed = parse_make_args(ctx, args, cwd)
    if parsed is None:
        return
    mdir, line_vars, targets = parsed
    if mdir is None:
        deny(f"{RUN_ROUTE}make -C in a folder the guard cannot know (after a cd it cannot read); write the folder out")
    if not protected(ctx, mdir):
        return
    if not lane_copy(ctx, mdir) and not guard_allowed(ctx, mdir, "run"):
        deny(f"{RUN_ROUTE}make in `{mdir}` (not one of this lane's worktrees)", ask=(mdir, "run"))
    _check_make_vars(ctx, args, line_vars)
    _check_make_env(ctx, envs, line_vars, mdir)
    vars_ = {**envs, **line_vars}
    root = str(worktree_root(ctx, mdir) or mdir)
    rel_m = repo_rel(ctx, mdir)
    _check_make_dir(ctx, vars_, ChainMap(envs, {"PWD": cwd or ctx.SWT}, ctx.env), mdir, root, rel_m)
    if rel_m and in_zone_rel(ctx, rel_m) and ctx.ports.files.exists(Path(mdir) / 'Makefile'):
        return
    _check_make_targets(ctx, targets, vars_)


def _check_make_targets(ctx, targets: list[str], vars_: dict[str, str]) -> None:
    """Refuse unscoped targets and whole-product targets unavailable to the lane."""
    for tgt in targets or ["help"]:
        if tgt.startswith("$"):
            continue
        if tgt in _SCOPED_TARGETS:
            var = _SCOPED_TARGETS[tgt]
            if var not in vars_:
                deny(f"make {tgt} without {var}= (it would reach the whole product; give {var}=<a path in your zone>)")
            continue
        if tgt in _zone_targets(ctx):
            continue
        if tgt not in _LANE_TARGETS:
            deny(f"make target `{tgt}` (a whole-product target; lanes run make zone-test, "
                 "zone-test-one, zone-test-status, zone-check DIR=<zone>, warm)")
