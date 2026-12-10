from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def pin_codegraph(path: Path):
    """Pin a standing worktree (the base checkout, a tier checkout or a lane's standing worktree) in CodeGraph, so the
    MCP servers that open it never idle-release it or evict it from their project cache (request
    worktrees stay unpinned). `codeteam init` calls it for each worktree it has just created and, on every
    run, for the base checkout (new-team.md step 5a). Best effort: with no codegraph
    CLI, a CLI that cannot be started, or a failed pin, init carries on with a warning."""
    exe = host._codegraph_exe()
    if not exe:
        host.warn(f"worktree {path.name}: not pinned in CodeGraph (no codegraph on PATH)")
        return
    try:
        r = host.subprocess.run([exe, "project", "pin", str(path)], capture_output=True, text=True,
                           env=dict(host.os.environ, DO_NOT_TRACK="1"))
    except OSError as e:
        host.warn(f"worktree {path.name}: codegraph could not be started to pin it: {e}")
        return
    if r.returncode:
        host.warn(f"worktree {path.name}: codegraph project pin failed: {(r.stderr or r.stdout).strip()}")
    else:
        host.say_line(f"worktree {path.name}: pinned in CodeGraph")
    host.seed_codegraph(path)
