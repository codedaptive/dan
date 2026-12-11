from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def _has_own_change(repo: str, head: str, targets) -> bool:
    """True when head carries a diff of its own beyond some target's merge-base."""
    for _, ref in targets:
        mb = host.subprocess.run(["git", "-C", repo, "merge-base", head, ref], capture_output=True, text=True).stdout.strip()
        if mb and mb != head:
            return True
    return False
