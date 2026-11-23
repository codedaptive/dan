from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def generated_targets(team: Team, rec: dict) -> list[str]:
    """The repo files outside a request folder's sparse paths it should gain because the request changed an input of
    the manifest's [land] generated table (SPEC v5.5 §18 item 2), in the base's tree order: each generated file past
    the zone's walls that generated_crossing allows for the folder's changed paths alone, unless the orchestrator owns
    it. Changed means differing from the record's base in the working tree, committed or not, inside the sparse paths
    (git sees every file outside them as deleted), or untracked. Nothing without the table, the zone's walls or a
    change."""
    generated = host.generated_key(team.manifest)
    if not generated:
        return []
    walls = host.guard_walls(team, rec["zone"])
    if walls is None:
        return []
    changed = [p for p in _names(rec["tree"], "diff", "--name-only", "-z", rec["base"])
               if host.in_sparse(p, rec["paths"])]
    changed += _names(rec["tree"], "ls-files", "-z", "--others", "--exclude-standard")
    if not changed:
        return []
    candidates = [p for p in _names(team.repo, "ls-tree", "-r", "-z", "--name-only", rec["base"])
                  if not host.in_sparse(p, rec["paths"])]
    # One pass over every candidate keeps the scan cheap, but there an input may match another candidate, so it gives
    # a superset; each survivor is then checked against the changed paths alone.
    superset = set(host.generated_crossing([*changed, *candidates], walls, generated)[0])
    return [c for c in candidates if c in superset and not walls.orchestrator_owned(c)
            and c in host.generated_crossing([*changed, c], walls, generated)[0]]


def _names(cwd, *args: str) -> list[str]:
    """The NUL-separated paths a git command prints in cwd."""
    return [p for p in host.git(cwd, *args).stdout.split("\0") if p]
