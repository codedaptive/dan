from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def ours(claude_dir: Path) -> bool:
    """A .claude folder codeteam made: it carries a .gitignore of `*`."""
    gi = claude_dir / ".gitignore"
    return gi.exists() and gi.read_text().strip() == "*"
