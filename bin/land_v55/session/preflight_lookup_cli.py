from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in this folder's __init__.py before this file runs


def preflight_lookup_cli(worktree: str, files: list[str]) -> int:
    """`codeteam preflight-lookup`: print the codegraph lookup of a planned file set in worktree (resolved against
    the current directory) and return an exit code. A non-empty file set is first recorded in the tree's plan record
    for G1's plan-check, whatever the lookup then returns. With the plan recorded, a lookup that gave no codegraph
    result (3) is followed by one NOTE line and returns 0; with no plan recorded, a lookup's 0 becomes 1; any other
    case returns the lookup's code. A tree with .codegraph/codegraph.db is looked up as indexed, without reading the
    seed switch; a tree without one is looked up with the seed tool when the team's [land] seed_index switch (read
    from CODETEAM_MANIFEST) is on, and with no seed when it is off."""
    resolved = str(host.Path(worktree).resolve())
    recorded = host.record_plan(resolved, files) if files else False
    if host.Path(resolved, ".codegraph", "codegraph.db").exists():
        rc, text = host.preflight_lookup(resolved, files, host.codegraph_run, True, host.seed_index)
    else:
        seed = host.seed_index if host.seed_index_enabled(host.os.environ.get("CODETEAM_MANIFEST")) else None
        rc, text = host.preflight_lookup(resolved, files, host.codegraph_run, False, seed)
    print(text, end="")
    if recorded and rc == 3:
        print(f"NOTE codegraph: {resolved} gave no codegraph result; plan recorded; check the radius with the rg fallback above")
        return 0
    if not recorded:
        return rc or 1
    return rc
