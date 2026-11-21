from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def _landed(repo: str, head: str, targets) -> str | None:
    """The first target that already holds this commit's own change since it branched, or None.
    Squash-safe: the change counts as landed when its diff reverse-applies cleanly onto the
    target's tree, so it needs no trailer and no ancestry."""
    g = lambda *a, **k: host.subprocess.run(["git", "-C", repo, *a], capture_output=True, **k)
    for name, ref in targets:
        mb = g("merge-base", head, ref, text=True).stdout.strip()
        if not mb:
            continue
        diff = g("diff", "--binary", mb, head).stdout
        if not diff.strip():
            return name                      # nothing of its own beyond the target
        with host.tempfile.NamedTemporaryFile() as idx:
            env = {**host.os.environ, "GIT_INDEX_FILE": idx.name}
            if host.subprocess.run(["git", "-C", repo, "read-tree", ref], env=env, capture_output=True).returncode:
                continue
            if host.subprocess.run(["git", "-C", repo, "apply", "--cached", "--check", "-R", "-"],
                              input=diff, env=env, capture_output=True).returncode == 0:
                return name
    return None
