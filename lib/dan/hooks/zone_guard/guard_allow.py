"""The team's allow list: paths outside a lane's walls that the orchestrator lets the lane write or run in.

The file is <team root>/team/guard-allow.toml. It is Orc's to edit (team/ is outside every lane's walls); the guard
only reads it, anew on every call, so a change takes effect on the lane's next call. Each top-level table is keyed by
a lane name, or "*" for every lane of the team; each holds `write` (edits and shell writes) and `run` (make, test,
build and package-manager project roots), lists of absolute or `~` paths outside every worktree of this repository.
A listed folder covers what is under it, except the list file itself, which no entry grants, and the folders above
the list file, which no entry grants either, since a remove of the folder reaches the file (Orc #14673). A copy into
such a folder is judged by its landing name (dest/basename(src)), so a listed folder above the list grants a file
copied into it under another name:

    ["*"]
    run = ["~/devlop/shared-fixtures"]

    [hooks]
    write = ["/opt/scratch/hooks-out"]
    run = ["~/devlop/vendor/tool"]

A missing file lists nothing. A file that cannot be read or parsed, or whose lane or "*" table is not a table, or
whose list is not a list of strings, is logged as an error and grants nothing: a broken list never widens the walls.
An entry inside any worktree of this repository (in_repository) is skipped, with a line on stderr naming it: in-repo
walls are the manifest's owns and change only with Bob's go, so the list never widens them (Orc #14213).
"""
import os
import tomllib


from dan.hooks.zone_guard.in_repository import in_repository
from dan.hooks.zone_guard.log import log
from dan.hooks.zone_guard.reaches_allow_file import reaches_allow_file
from dan.hooks.zone_guard.resolve import resolve


def _listed(ctx, kind):
    """The (table, path) pairs of kind listed for this lane and for "*"; empty when the file is missing or broken."""
    file = ctx.TEAM_ROOT / "team" / "guard-allow.toml"
    try:
        data = tomllib.loads(ctx.ports.files.read_text(file))
    except FileNotFoundError:
        return []
    except (OSError, ValueError) as e:   # ValueError covers tomllib.TOMLDecodeError and a non-UTF-8 file
        if getattr(e, "errno", None) == 2:
            return []
        log(ctx, "error", f"guard-allow: {file}: {e}")
        return []
    listed = []
    for name in (ctx.LANE, "*"):
        table = data.get(name, {})
        if not isinstance(table, dict):
            log(ctx, "error", f"guard-allow: {file}: [{name}] is not a table")
            return []
        paths = table.get(kind, [])
        if not isinstance(paths, list) or not all(isinstance(x, str) for x in paths):
            log(ctx, "error", f"guard-allow: {file}: [{name}] {kind} is not a list of strings")
            return []
        listed += [(name, x) for x in paths]
    return listed


def _entries(ctx, kind):
    """The listed paths of kind, resolved as the guard resolves every path (realpath). One that is not absolute after
    ~ is expanded is dropped; one inside any worktree of this repository is dropped with a line on stderr naming it
    (Orc #14213). A NUL byte in an entry makes expanduser or resolve raise ValueError, which decide() refuses
    for the check reaching it (a relative entry is dropped first)."""
    entries = []
    for name, entry in _listed(ctx, kind):
        entry = ctx.expand(entry)
        if not os.path.isabs(entry):
            continue
        entry = resolve(ctx, entry, "/")
        if in_repository(ctx, entry):
            print(f"guard-allow: skipped {entry} ([{name}] {kind}): inside the repository; in-repo walls are the "
                  "manifest's owns (Orc #14213)", file=ctx.stderr)
            continue
        entries.append(entry)
    return entries


def guard_allowed(ctx, p, kind):
    """Whether the allow list lets this lane at the resolved path p for kind ("write" or "run"). A session with no
    lane worktree has no team root and so no list. A path inside any worktree of this repository is never granted,
    even under a listed folder that holds a worktree (the team root, workcrews/<lane>): the list never widens in-repo
    walls (Orc #14213). A path that reaches the list file (reaches_allow_file: the file by identity or case-folded
    path, or a folder above it) is never granted, for either kind, whatever folder above it is listed (Orc #14673);
    the file's siblings under team/ stay grantable."""
    if ctx.TEAM_ROOT is None:
        return False
    entries = _entries(ctx, kind)   # read first, so an in-repo entry's skip line shows on this refusal too
    if in_repository(ctx, p) or reaches_allow_file(ctx, p):
        return False
    for entry in entries:
        if p == entry or p.startswith(entry + "/"):
            # The path this check lifted, not the call's outcome: a later target check can still refuse the call.
            log(ctx, "allow", f"guard-allow lifted lane={ctx.LANE} path={p} kind={kind}")
            return True
    return False
