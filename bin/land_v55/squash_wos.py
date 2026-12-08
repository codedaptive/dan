"""squash_wos: the work orders a squash's commits name in their Request lines, for its PUBLISHED_FILE row."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def squash_wos(folder: Path, commit: str, cfg: Path) -> list[str] | None:
    """The names in the `Request: <wo>` lines of every commit in commit's jj evolog, each once, sorted; [] when none
    names one. None under history "ccwuji" (no jj call), and None with one stderr line when the evolog cannot be read:
    it runs after the publish, so it never raises."""
    try:
        if host.codeteam_jj.history() == "ccwuji":
            return None
        return sorted({name for name in (line.removeprefix("Request:").strip() for line in host.codeteam_jj._jj(
            ["evolog", "-r", commit, "--no-graph", "-T", 'commit.description() ++ "\\n"'], folder, cfg, None
        ).stdout.splitlines() if line.startswith("Request:")) if name})
    except Exception as e:
        print(f"work orders of {commit[:12]} not read: {e}", file=host.sys.stderr)
        return None
