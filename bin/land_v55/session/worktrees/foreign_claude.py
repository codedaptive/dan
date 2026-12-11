from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def foreign_claude(d: Path) -> bool:
    """A .claude folder that holds another product's own files: it exists, is not one codeteam made, and has
    a real file or folder (not a link) among CLAUDE_ENTRIES. An own-home assistant's home can be another
    product's checkout with its own agents/, hooks/ and skills/; a home codeteam linked by hand holds only
    links, so it is not foreign and gets relinked."""
    if not d.exists() or host.ours(d):
        return False
    return any((d / e).exists() and not (d / e).is_symlink() for e in host.CLAUDE_ENTRIES)
