"""tool_check_base: the commit the tool-check command passes to tm check as --base, so only findings on lines added
since it refuse."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def tool_check_base(team: Team, top: Path) -> str:
    """The commit the tree at top was cut from or last moved onto: the "zone_boundary" of the first work order record
    (land/wo/*.json, in sorted name order) whose "tree" resolves to top and whose zone_boundary is a non-empty str, a
    record that does not parse skipped (a v5.5 request folder); else, when top is the team's integration folder and
    the waiting landing record is a JSON object with a str "base", that base (G7, the base g7_commands reaches from);
    else `git merge-base HEAD <team.integration>` run in top (a v5.4 tree).

    Raises RuntimeError naming why when git merge-base exits non-zero, cannot be started or runs past 60 seconds."""
    here = top.resolve()
    for path in sorted((team.dir / "wo").glob("*.json")):
        rec = _json(path)
        if (isinstance(rec, dict) and "tree" in rec and isinstance(rec.get("zone_boundary"), str)
                and rec["zone_boundary"] and host.Path(rec["tree"]).resolve() == here):
            return rec["zone_boundary"]
    if here == (team.root / host.INTEGRATION_FOLDER).resolve():
        rec = _json(team.dir / host.LANDING_FILE)
        if isinstance(rec, dict) and isinstance(rec.get("base"), str):
            return rec["base"]
    try:
        git = host.subprocess.run(["git", "merge-base", "HEAD", team.integration], cwd=top, capture_output=True,
                                  text=True, timeout=60)
    except (host.subprocess.TimeoutExpired, OSError) as e:
        raise RuntimeError(f"git merge-base HEAD {team.integration}: {e}") from e
    if git.returncode:
        raise RuntimeError(f"git merge-base HEAD {team.integration} exited {git.returncode}: {git.stderr.strip()}")
    return git.stdout.strip()


def _json(path: Path) -> object:
    """path's JSON, or None when it is missing or does not parse."""
    try:
        return host.json.loads(path.read_text())
    except (OSError, ValueError):
        return None
