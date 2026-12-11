"""tool_check_base: the commit the tool-check command passes as cctao check's --base or as [land] check_command's {base},
so only findings on lines added since it refuse."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def tool_check_base(team: Team, top: Path) -> str:
    """The commit the tree at top was cut from or last moved onto: the "zone_boundary" of the first work order record
    (land/wo/*.json, in sorted name order) whose "tree" resolves to top and whose zone_boundary is a non-empty str, a
    record that does not parse skipped (a request folder); else, when top is the team's integration folder and the
    waiting landing record is a JSON object with a str "base", that base (G7, the base g7_commands reaches from); else
    (a zone folder, or the integration folder with no waiting landing record) `git merge-base HEAD <ref>` run in top.
    On a v5.5 team ref is the manifest's base branch: G7 judges from the base branch, and the integration branch can
    sit inside a zone's history above lines G7 still counts, so the check counts every line the zone holds above the
    base, as G7 does. On a v5.4 team ref is team.integration.

    Raises RuntimeError naming the ref and why when git merge-base exits non-zero or cannot be started."""
    here = top.resolve()
    for path in sorted((team.dir / "wo").glob("*.json")):
        rec = host.json_or_none(path)
        if (isinstance(rec, dict) and "tree" in rec and isinstance(rec.get("zone_boundary"), str)
                and rec["zone_boundary"] and host.Path(rec["tree"]).resolve() == here):
            return rec["zone_boundary"]
    if here == (team.root / host.INTEGRATION_FOLDER).resolve():
        rec = host.json_or_none(team.dir / host.LANDING_FILE)
        if isinstance(rec, dict) and isinstance(rec.get("base"), str):
            return rec["base"]
    ref = team.m.get("base", "main") if team.v55 is True else team.integration
    try:
        git = host.subprocess.run(["git", "merge-base", "HEAD", ref], cwd=top, capture_output=True, text=True)
    except OSError as e:
        raise RuntimeError(f"git merge-base HEAD {ref}: {e}") from e
    if git.returncode:
        raise RuntimeError(f"git merge-base HEAD {ref} exited {git.returncode}: {git.stderr.strip()}")
    return git.stdout.strip()
