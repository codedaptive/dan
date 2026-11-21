host: object  # set by bin/watch-agent before this file runs: its globals, read at call time


def worktree_of(rec):
    return (rec or {}).get("cwd") or ""
