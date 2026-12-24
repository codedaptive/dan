from __future__ import annotations

from dan.landing.bisect.probes import bisect_probe
from dan.landing.shared.commands import die, out
from dan.landing.shared.seat_recipient import seat_recipient
from dan.manifest.landing import jin2
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team

from .check import check_at
from .history import landings, stage6_passed, validation_rows
from .install import validate_lock
from .tier import alpha_cfg


def bisect_landing(ports: LandingPorts, team: Team, a: dict, hashes: list[str], good: set[str], bad: str) -> int:
    if bad not in hashes:
        die(ports, f"{bad} is not a landing")
    hi = hashes.index(bad)
    lo = max((i for i, h in enumerate(hashes[:hi]) if h in good), default=-1)
    cand = list(range(lo + 1, hi + 1))  # The culprit is after the last pass and at or before bad.
    while len(cand) > 1:
        mid = cand[len(cand) // 2 - 1]
        res = (bisect_probe(ports, team, a, hashes[mid])[0] if jin2(team.m)
               else check_at(ports, team, a, hashes[mid], "validation"))
        if res["result"] == "pass":
            cand = [i for i in cand if i > mid]
        elif res["result"] == "fail":
            cand = [i for i in cand if i <= mid]
        else:
            die(ports, f"bisect stopped: {res.get('detail') or 'no proof at ' + hashes[mid]}", 1)
    return cand[0]


def cmd_alpha_bisect(ports: LandingPorts, team: Team, args) -> None:
    """Probe validation without recording Stage 6 runs; report the first bad landing after confirming it.

    A bisect is run by hand and reverts nothing (SPEC-branch-flow-v5.1, alpha-bisect and revert). Its probes move
    the clone, so the whole bisect waits for, then holds, validate_lock; a running validation's clone stays on its
    commit until that run ends."""
    if jin2(team.m):
        seq = landings(ports, team)
        hashes = [h for h, _, _ in seq]
        if args.hash not in hashes or bisect_probe(ports, team, {}, args.hash)[0]["result"] != "fail":
            die(ports, f"bisect stopped: no failing result at {args.hash}", 1)
        index = bisect_landing(ports, team, {}, hashes, set(), args.hash)
        h, wo, zone = seq[index]
        parent = hashes[index - 1] if index else out(ports, team.repo, "rev-parse", f"{h}^")
        if not index and bisect_probe(ports, team, {}, parent)[0]["result"] != "pass":
            die(ports, f"bisect stopped: no passing result at {parent}", 1)
        ports.stdout(f"culprit: {wo} at {h[:10]} (zone {zone})")
        return
    a = alpha_cfg(ports, team) or die(ports, "no alphallm")
    with validate_lock(ports, team):
        seq = landings(ports, team)
        hashes = [h for h, _, _ in seq]
        rows = validation_rows(ports, team)
        good = {row["commit"] for row in rows if stage6_passed(rows, row["commit"])}
        index = bisect_landing(ports, team, a, hashes, good, args.hash)
        h, wo, zone = seq[index]
        parent = hashes[index - 1] if index > 0 else out(ports, team.repo, "rev-parse", f"{h}^")
        docs = tuple(team.c("docs_only_suffixes", [".md"]))
        files = out(ports, team.repo, "diff", "--name-only", f"{h}^", h).split()
        orc = seat_recipient(team.m, "orc")
        if files and all(f.endswith(docs) for f in files):
            team.notify(orc, "NOTE", f"validation bisect stopped at {wo} ({h[:10]}), a docs-only landing: not "
                                     "blamed and not reverted. The failure is older or flaky; the next landing's run "
                                     "tells.")
            return
        again = check_at(ports, team, a, h, "validation")
        if again["result"] == "pass":
            team.notify(orc, "NOTE", f"validation bisect: {wo} ({h[:10]}) passed when run again: flaky, not reverted.")
            return
        if parent not in good:
            before = check_at(ports, team, a, parent, "validation")
            if before["result"] != "pass":
                team.notify(orc, "NOTE", f"validation bisect: {h[:10]}'s parent {parent[:10]} fails too: the "
                                         f"failure is older than {wo}, which is not reverted.")
                return
        team.notify(orc, "NOTE", f"validation bisect: {wo} (landed at {h[:10]}, zone {zone}) broke the validation "
                                 "suite.")
        team.notify(seat_recipient(team.m, zone), "NOTE",
                    f"validation bisect: {wo} (landed at {h[:10]}) broke landing's validation suite.")
        ports.stdout(f"culprit: {wo} at {h[:10]} (zone {zone})")
