from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def seed_codegraph(path: Path):
    """Give a worktree a CodeGraph index now, seeded from its nearest sibling that has one (bin/codeteam-seed-index,
    about a second). CodeGraph seeds only on the first query in a worktree, and skips a pinned project that has no
    index, so 28 of moot's 41 lane worktrees never had one (Bob, 2026-11-06). Best effort. CODETEAM_SEED_INDEX, when
    set and non-empty, names the tool instead: codeteam-seed-index calls /opt/homebrew/bin/codegraph by absolute path,
    so a test replaces the whole tool (as CODETEAM_CODEGRAPH does for codegraph)."""
    tool = host.os.environ.get("CODETEAM_SEED_INDEX") or host.TOOL_DIR / "bin" / "codeteam-seed-index"
    try:
        r = host.subprocess.run([str(tool), str(path)], capture_output=True, text=True,
                           env=dict(host.os.environ, DO_NOT_TRACK="1"))
        host.say_line((r.stdout or r.stderr).strip() or f"worktree {path.name}: codegraph seed rc {r.returncode}")
    except OSError as e:
        host.warn(f"worktree {path.name}: codegraph seed: {e}")
