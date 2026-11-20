from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def check_fix_ids(team: Team, fixes: list[str] | None) -> None:
    """Die (exit 5, REFUSED) at the first id in fixes, in order, that is not open: a slow#N id must be an open entry of
    the slow-tests follow-ups (closed at Stage 4, never a finding), any other id an open finding. No ids: nothing is
    read."""
    for fid in fixes or []:
        if host.re.fullmatch(r"slow#\d+", fid):
            if not any(x.get("id") == fid and x.get("state") == "open" for x in host.load_slow_tests(team)):
                host.die(f"--fixes {fid}: no open slow-tests follow-up {fid} ({host.slow_tests_path(team)})")
            continue
        finding = host.find_finding(team, fid)
        if not finding or finding.get("state") != "open":
            host.die(f"--fixes {fid}: no open finding {fid} (codeteam-land {team.manifest} findings --open)")
