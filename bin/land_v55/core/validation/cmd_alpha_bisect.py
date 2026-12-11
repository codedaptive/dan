# cmd_alpha_bisect: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def cmd_alpha_bisect(team: Team, args) -> None:
    """Probe validation without recording Stage 6 runs; report the first bad landing after confirming it.

    A bisect is run by hand and reverts nothing (SPEC-branch-flow-v5.1, alpha-bisect and revert). Its probes move
    the clone, so the whole bisect waits for, then holds, validate_lock; a running validation's clone stays on its
    commit until that run ends."""
    a = alpha_cfg(team) or die("no alphallm")
    with validate_lock(team):
        seq = landings(team)
        hashes = [h for h, _, _ in seq]
        rows = validation_rows(team)
        good = {row["commit"] for row in rows if stage6_passed(rows, row["commit"])}
        index = bisect_landing(team, a, hashes, good, args.hash)
        h, wo, zone = seq[index]
        parent = hashes[index - 1] if index > 0 else out(team.repo, "rev-parse", f"{h}^")
        docs = tuple(team.c("docs_only_suffixes", [".md"]))
        files = out(team.repo, "diff", "--name-only", f"{h}^", h).split()
        orc = team.c("orchestrator", "orc")
        if files and all(f.endswith(docs) for f in files):
            team.notify(orc, "NOTE", f"validation bisect stopped at {wo} ({h[:10]}), a docs-only landing: not "
                                     "blamed and not reverted. The failure is older or flaky; the next landing's run "
                                     "tells.")
            return
        again = check_at(team, a, h, "validation")
        if again["result"] == "pass":
            team.notify(orc, "NOTE", f"validation bisect: {wo} ({h[:10]}) passed when run again: flaky, not reverted.")
            return
        if parent not in good:
            before = check_at(team, a, parent, "validation")
            if before["result"] != "pass":
                team.notify(orc, "NOTE", f"validation bisect: {h[:10]}'s parent {parent[:10]} fails too: the "
                                         f"failure is older than {wo}, which is not reverted.")
                return
        team.notify(orc, "NOTE", f"validation bisect: {wo} (landed at {h[:10]}, zone {zone}) broke the validation "
                                 "suite.")
        team.notify(f"Coord-{zone}", "NOTE", f"validation bisect: {wo} (landed at {h[:10]}) broke landing's "
                                             "validation suite.")
        print(f"culprit: {wo} at {h[:10]} (zone {zone})")
