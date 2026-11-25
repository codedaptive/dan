# hold_security_findings: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

@contextmanager
def hold_security_findings(team, rec, findings):
    """Hold `findings` (security_findings of request rec's folder, which is joined) for the zone's next publish
    while the folder is removed in the `with` body: each is appended as one JSON line {where, severity, owner, text,
    wo, time} to <team.dir>/SECURITY_HELD_DIR/<zone>.jsonl under FindingsLock before the body runs, so a kill during
    the removal loses none, and the publish files them (file_held_findings). Yields one sentence per finding, in
    order, for its NOTE (raise_security_findings). An OSError on a finding's write is one stderr line, and its
    sentence says it is not held. If the body raises (SystemExit from die included), exactly the lines appended here
    are taken back out of the held file under the lock, so a retry holds them once, and the exception propagates; a
    back-out that fails is one stderr line."""
    zone = rec["zone"]
    held = team.dir / SECURITY_HELD_DIR / f"{zone}.jsonl"
    added, states = [], []
    for finding in findings:
        line = json.dumps({"where": finding.get("where"), "severity": finding.get("severity"),
                           "owner": finding.get("owner") or zone, "text": finding.get("text"),
                           "wo": finding.get("wo") or rec["wo"], "time": now()})
        try:
            held.parent.mkdir(parents=True, exist_ok=True)
            with FindingsLock(team), held.open("a") as log:
                log.write(line + "\n")
        except OSError as e:
            print(f"security finding {finding.get('where')} ({rec['wo']}) not held: {e}", file=sys.stderr)
            states.append(f"Not held ({e}): file it by hand on the zone's next published change.")
            continue
        added.append(line)
        states.append(f"Held for zone {zone}'s next publish, which files it on that change as a fix-forward.")
    try:
        yield states
    except BaseException:
        if added:
            _hold_security_findings_back_out(team, held, added)
        raise


def _hold_security_findings_back_out(team, held, added):
    """Remove one copy of each of `added` from the held file under FindingsLock; a failure is one stderr line."""
    try:
        with FindingsLock(team):
            lines = held.read_text().splitlines()
            for line in added:
                if line in lines:
                    lines.remove(line)
            held.write_text("".join(f"{line}\n" for line in lines))
    except Exception as e:      # the removal's own exception is the one that propagates
        print(f"{held}: held findings of the removal that failed not taken back: {e}", file=sys.stderr)
