from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def merge_into(t, tier_or_wt, src):
    """Merge `src` into a checkout; on conflict abort and report."""
    wt = tier_or_wt
    r = host.git(wt, "merge", "--no-edit", "-q", src, check=False)
    if r.returncode:
        files = host.out(wt, "diff", "--name-only", "--diff-filter=U")
        host.git(wt, "merge", "--abort", check=False)
        host.warn(f"merging {src} into {host.head_branch(wt)} has conflicts in: {files or r.stderr.strip()}; "
             f"{host.head_branch(wt)} left as it was")
        return False
    return True
