from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def seam_install_hook(t) -> str:
    """A seam for new-team.md step 10a's install-hook (the union merge attributes): it returns the command init prints
    after "still to run: " and runs nothing, because land's idempotent init entry is not on main yet; it is wired in a
    follow-up."""
    return f"{host.land_cmd(t)} install-hook"
