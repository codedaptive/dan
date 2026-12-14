"""Checkout discovery shared by Cargo configuration and queue admission."""


def build_worktree(ports):
    """The git top level of the build's folder, or None when it cannot be told. Never raises: it runs on every
    gated build."""
    try:
        return ports.git.root(str(ports.cwd)).strip() or None
    except Exception:
        return None
