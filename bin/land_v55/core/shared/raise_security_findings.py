# raise_security_findings: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def raise_security_findings(team, rec, findings, *, hold):
    """Raise each of `findings` (security_findings of request rec's folder, which is gone) to the orchestrator with
    one NOTE: its severity, file:line, owner (its own, or the zone), work order (its own, or rec's) and text (rule 12:
    the raise waits for nothing). With `hold` (the folder was joined, so its code lands with the zone's next squash),
    each is first appended as one JSON line to <team.dir>/SECURITY_HELD_DIR/<zone>.jsonl under FindingsLock, for that
    publish to file (file_held_findings). An OSError on that write is one stderr line naming the finding, its NOTE
    says it is not held, and the next finding goes on: the removal has happened, so this never raises for it."""
    zone = rec["zone"]
    for finding in findings:
        row = {"where": finding.get("where"), "severity": finding.get("severity"),
               "owner": finding.get("owner") or zone, "text": finding.get("text"),
               "wo": finding.get("wo") or rec["wo"], "time": now()}
        state = (f"Held nothing: {rec['tree']} was removed without a join, so its code never lands."
                 if not hold else _raise_security_findings_hold(team, zone, row))
        team.notify(team.c("orchestrator", "orc"), "NOTE",
                    f"SECURITY | zone {zone} | work order {row['wo']} | sev {row['severity']} | "
                    f"{row['where']}: {row['text']} | owner {row['owner']}. {state} It holds no work (rule 12).")


def _raise_security_findings_hold(team, zone, row):
    """Append `row` to the zone's held file under FindingsLock; the NOTE's sentence on what became of it."""
    held = team.dir / SECURITY_HELD_DIR / f"{zone}.jsonl"
    try:
        held.parent.mkdir(parents=True, exist_ok=True)
        with FindingsLock(team), held.open("a") as log:
            log.write(json.dumps(row) + "\n")
    except OSError as e:
        print(f"security finding {row['where']} ({row['wo']}) not held: {e}", file=sys.stderr)
        return f"Not held ({e}): file it by hand on the zone's next published change."
    return f"Held for zone {zone}'s next publish, which files it on that change as a fix-forward."
