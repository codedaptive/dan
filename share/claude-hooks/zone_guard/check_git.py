import os

from orc_git_refusal import orc_git_refusal
from zone_guard.config import CT_HOME, ORC_ZONE, PKG_ROUTE, SWT
from zone_guard.deny import deny
from zone_guard.docs_files_refusal import docs_files_refusal
from zone_guard.git_write_paths import git_write_paths
from zone_guard.holds_zone import holds_zone
from zone_guard.in_lane_scratch import in_lane_scratch
from zone_guard.lane_session import lane_session
from zone_guard.manifest import manifest
from zone_guard.option_aliases import option_aliases
from zone_guard.orc_only import orc_only
from zone_guard.r1_others import r1_others
from zone_guard.refuse_scratch_commit import refuse_scratch_commit
from zone_guard.refuses_write import refuses_write
from zone_guard.resolve import resolve
from zone_guard.scratch_folders import scratch_folders
from zone_guard.shell_rewrites import shell_rewrites
from zone_guard.workshop_refusal import workshop_refusal
from zone_guard.zone_ref_move import zone_ref_move


def _options(args, cwd, envs):
    gcwd, i, c_values = cwd, 0, []
    others = [v for k, v in (envs or {}).items() if k in ("GIT_DIR", "GIT_WORK_TREE")]
    while i < len(args) and args[i].startswith("-"):
        a = args[i]
        if a == "-C" and i + 1 < len(args):
            c_values.append(args[i + 1])
            gcwd = None if "$" in args[i + 1] else resolve(args[i + 1], gcwd or SWT); i += 2; continue
        if a in ("--git-dir", "--work-tree") and i + 1 < len(args):
            others.append(args[i + 1]); i += 2; continue
        if a.startswith("--git-dir=") or a.startswith("--work-tree="):
            others.append(a.split("=", 1)[1]); i += 1; continue
        if a in ("-c", "--namespace", "--exec-path", "--config-env", "--attr-source"):
            i += 2; continue
        i += 1
    return gcwd, i, c_values, others


def check_git(args: list[str], cwd: str | None, envs=None, *, workshop_only: bool = False) -> None:
    gcwd, i, c_values, others = _options(args, cwd, envs)
    if i >= len(args):
        return
    sub, rest = args[i], args[i + 1:]
    if workshop_only or ORC_ZONE:
        _workshop_paths(sub, rest, gcwd)
        if workshop_only:
            return
    where = [gcwd or SWT] + [resolve(o, gcwd or SWT) for o in others if "$" not in o]
    if ORC_ZONE:
        why = orc_git_refusal(sub, rest, gcwd, where, manifest(), str(CT_HOME))
        if why:
            deny(why)
        return
    aliases = option_aliases(args[:i], envs or {})[0]
    if lane_session():
        zone_ref_move(args, where[0], aliases, envs or {})
    if not orc_only():
        r1 = r1_others(others, envs or {})
        runs_in, folders, blind = scratch_folders(cwd, c_values, r1, SWT)
        scratch = any(in_lane_scratch(w) for w in folders)
        if blind or scratch:
            readable = not any(shell_rewrites(w) for w in c_values + r1)
            refuse_scratch_commit(args, i, runs_in, aliases, envs or {}, readable)
        if scratch:
            return
    _workshop_paths(sub, rest, gcwd)
    _lane_paths(sub, rest, gcwd)


def _lane_paths(sub, rest, gcwd):
    if sub not in ("add", "rm", "mv"):
        return
    for a, p, _ in git_write_paths(sub, rest, gcwd, workshop=False):
        if not os.path.isfile(p) and holds_zone(p):
            continue
        if refuses_write(p):
            deny(f"git {sub} on `{a}`")


def _workshop_paths(sub, rest, gcwd):
    for _, p, destructive in git_write_paths(sub, rest, gcwd, workshop=True):
        why = workshop_refusal(p, destructive) or docs_files_refusal(p, destructive)
        if why:
            deny(f"{PKG_ROUTE}git {sub} on {why}")
