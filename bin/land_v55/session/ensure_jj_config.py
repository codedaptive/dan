from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in this folder's __init__.py before this file runs


def ensure_jj_config(t) -> None:
    """Under v5.5, has codeteam-land write the team's jj config before a session starts, so the wrapper finds
    it; codeteam-land owns where it lives and what it holds. Raises RuntimeError naming the command when the
    run fails, times out or exits non-zero. Off, it runs nothing."""
    if not host.land_v55(t):
        return
    argv = [str(host.TOOL_DIR / "bin" / "codeteam-land"), str(t.manifest), "jj-config"]
    try:
        r = host.subprocess.run(argv, capture_output=True, text=True, timeout=120)
    except (OSError, host.subprocess.TimeoutExpired) as e:
        raise RuntimeError(f"{' '.join(argv)} failed: {e}") from e
    if r.returncode != 0:
        last = (r.stderr or "").strip().splitlines()[-1:] or [f"exit {r.returncode}"]
        raise RuntimeError(f"{' '.join(argv)} failed: {last[0]}")
