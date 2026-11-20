from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def file_held_findings(team: Team, zone: str, change_id: str, commit: str) -> None:
    """File each security finding held for zone (SECURITY_HELD_DIR/<zone>.jsonl, held by raise_security_findings) on
    the change that just published at commit: new_change_finding, then security_fix_forward with the zone's next
    squash as the fix. A line that fails to file is one stderr line and stays held; the lines filed are dropped from
    the file, lines held meanwhile are kept, and an empty file is removed. No held file: nothing, and no FindingsLock
    (its constructor makes the findings folder). Never raises.

    The filing runs outside the lock (security_fix_forward sends mail, append_findings takes the lock itself). A line
    filed whose removal from the held file then fails is filed again at the zone's next publish."""
    path = team.dir / host.SECURITY_HELD_DIR / f"{zone}.jsonl"
    if not path.exists():
        return
    try:
        with host.FindingsLock(team):
            lines = path.read_text().splitlines()
        filed = {line for line in lines if _filed(team, zone, change_id, commit, line)}
        with host.FindingsLock(team):
            kept = [line for line in path.read_text().splitlines() if line not in filed] if path.exists() else []
            if kept:
                tmp = path.with_name(f".{path.name}.tmp")
                tmp.write_text("".join(line + "\n" for line in kept))
                host.os.replace(tmp, path)
            else:
                path.unlink(missing_ok=True)
    except Exception as e:
        print(f"held security findings of zone {zone} not filed: {e}", file=host.sys.stderr)


def _filed(team: Team, zone: str, change_id: str, commit: str, line: str) -> bool:
    """File one held line on the change; False, with one stderr line, when anything in it fails."""
    try:
        held = host.json.loads(line)
        finding = host.new_change_finding(team, {"change_id": change_id, "commit": commit}, zone, held["where"],
                                          held["severity"], "security", held["text"], None,
                                          f"change-reviewer on {held['wo']}")
        host.security_fix_forward(team, finding, f"change {change_id} at {commit[:12]}",
                                  f"codeteam-land {team.manifest} squash {zone} --fixes {finding['id']}")
    except Exception as e:
        print(f"held security finding not filed, kept for the next publish: {line}: {e}", file=host.sys.stderr)
        return False
    return True
