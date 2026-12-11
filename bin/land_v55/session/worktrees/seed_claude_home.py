from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def seed_claude_home(t):
    dst = t.home / "claude"
    bundle = host.TOOL_DIR / "agents-bundle"
    # Without a claude_source the bundle is the claude home's source; a home without catalog.json is not one the bundle
    # installed, so it is kept as it is.
    if not t.claude_source and bundle.is_dir():
        if dst.exists() and not (dst / "catalog.json").is_file():
            host.say_line("claude home: kept")
            return
        dst.mkdir(parents=True, exist_ok=True)
        host.install_bundle(t, bundle, dst)
        return
    if dst.exists():
        host.say_line("claude home: kept")
        return
    dst.mkdir(parents=True)
    if not t.claude_source or not t.claude_source.exists():
        host.warn("no claude_source; claude home starts empty")
        return
    for e in host.CLAUDE_ENTRIES:
        src = t.claude_source / e
        if src.is_dir():
            host.shutil.copytree(src, dst / e, symlinks=False)
        elif src.is_file():
            host.shutil.copy2(src, dst / e)
    host.say_line(f"claude home: seeded from {t.claude_source}")
