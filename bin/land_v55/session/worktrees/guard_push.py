from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def guard_push(t, branch):
    if t.local_only:
        # Implicit `git push` on this branch goes to a remote that does not
        # exist and fails. Scoped to this branch; teardown removes it.
        host.git(t.repo, "config", f"branch.{branch}.pushRemote", "codeteam-no-push")
