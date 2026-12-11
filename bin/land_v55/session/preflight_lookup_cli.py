from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in this folder's __init__.py before this file runs


def preflight_lookup_cli(worktree: str, files: list[str]) -> int:
    """`codeteam preflight-lookup`: print the codegraph lookup of a planned file set in worktree (resolved against
    the current directory) and return an exit code. A non-empty file set is first recorded in the tree's plan record
    for G1's plan-check, whatever the lookup then returns. With the plan recorded, a lookup that gave no codegraph
    result (3) is followed by one NOTE line and returns 0; with no plan recorded, a lookup's 0 becomes 1; any other
    case returns the lookup's code. A tree with .codegraph/codegraph.db is looked up as indexed; a tree without one
    as not indexed."""
    resolved = str(host.Path(worktree).resolve())
    recorded = host.record_plan(resolved, files) if files else False
    indexed = host.Path(resolved, ".codegraph", "codegraph.db").exists()
    rc, text = host.preflight_lookup(resolved, files, host.codegraph_run, indexed)
    print(text, end="")
    if recorded and rc == 3:
        print(f"NOTE codegraph: {resolved} gave no codegraph result; plan recorded; check the radius with the rg fallback above")
        return 0
    if not recorded:
        return rc or 1
    return rc
