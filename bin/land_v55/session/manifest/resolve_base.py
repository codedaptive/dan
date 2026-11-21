from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def resolve_base(t: Team) -> str:
    if host.branch_exists(t.repo, t.base):
        return t.base
    if host.ref_exists(t.repo, f"origin/{t.base}"):
        # LIFTED fallback idea (create_worktree): use the other side when one is missing.
        return f"origin/{t.base}"
    host.sys.exit(f"base branch '{t.base}' not found locally or on origin in {t.repo}")
