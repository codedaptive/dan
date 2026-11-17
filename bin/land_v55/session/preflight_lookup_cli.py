from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in this folder's __init__.py before this file runs


def preflight_lookup_cli(worktree: str, files: list[str]) -> int:
    """`codeteam preflight-lookup`: print the codegraph lookup of a planned file set in worktree (resolved against
    the current directory) and return the lookup's exit code."""
    rc, text = host.preflight_lookup(str(host.Path(worktree).resolve()), files, host.codegraph_run)
    print(text, end="")
    return rc
