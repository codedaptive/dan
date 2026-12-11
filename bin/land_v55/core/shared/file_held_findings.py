# file_held_findings: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def file_held_findings(team, zone, row):
    """File the zone's held security findings (hold_security_findings' <team.dir>/SECURITY_HELD_DIR/<zone>.jsonl) on
    the change `row` (its published row: change_id, commit) just published: each row is built as change_finding
    builds one and appended to findings/<change_id>.json, then security_fix_forward is called as route_finding calls
    it for a security finding. Under FindingsLock the held file's text
    is appended to a claim file (one left by an interrupted pass keeps its lines), the held file is removed, and the
    claim file is read; the filing runs after the lock is released, since append_findings takes it again and a second
    flock in one process blocks. After each line, the claim file is rewritten under the lock with the lines still to
    go, so a pass that stops part way leaves only those for the next publish. A line that cannot be filed is one
    stderr line and goes back into the held file, for the next publish; a raise from security_fix_forward after the
    finding is filed is one stderr line and is not held again. No held file, nothing happens; the publish has
    happened, so this never raises."""
    held = team.dir / SECURITY_HELD_DIR / f"{zone}.jsonl"
    claim = team.dir / SECURITY_HELD_DIR / f"{zone}.claim.jsonl"
    if not held.exists() and not claim.exists():      # before the lock: FindingsLock makes the findings folder
        return
    try:
        with FindingsLock(team):
            if held.exists():
                with claim.open("a") as out:
                    out.write(held.read_text())
                held.unlink()
            lines = [line for line in claim.read_text().splitlines() if line.strip()] if claim.exists() else []
    except Exception as e:      # the publish has happened: a damaged held or claim file is one line, never a raise
        print(f"held security findings of {zone} not filed: {e}", file=sys.stderr)
        return
    change, commit = row["change_id"], row["commit"]
    m = f"codeteam-land {team.manifest}"
    for i, line in enumerate(lines):
        try:
            finding = _file_held_findings_file(team, zone, change, commit, json.loads(line))
        except Exception as e:
            print(f"held security finding not filed on {change}: {e}; held for the next publish: {line}",
                  file=sys.stderr)
            _file_held_findings_done(team, held, claim, lines[i + 1:], back=line)
            continue
        _file_held_findings_done(team, held, claim, lines[i + 1:])
        try:
            security_fix_forward(team, finding, f"change {change} at {commit[:12]}",
                                 f"{m} squash {zone} --fixes {finding['id']}")
        except Exception as e:
            print(f"{finding['id']} filed but not raised: {e}", file=sys.stderr)
    if not lines:
        _file_held_findings_done(team, held, claim, [])


def _file_held_findings_file(team, zone, change, commit, held):
    """Append one held finding to findings/<change>.json, built as change_finding builds a row; the row filed."""
    finding, = append_findings(team, change, lambda items: [{
        "id": f"{change}#{len(items) + 1}", "time": now(), "by": "security-held", "also": [], "feature": change,
        "change_id": change, "commit": commit, "wos": [held["wo"]], "zone": zone, "where": held["where"],
        "severity": held["severity"], "kind": "security", "what": held["text"], "belongs": None, "state": "open",
        "fixed_by": None, "closed": None, "reason": None}])
    return finding


def _file_held_findings_done(team, held, claim, rest, back=None):
    """Under FindingsLock, append `back` (a line not filed) to the held file, then leave `rest` in the claim file,
    deleting it when none is left; a failure is one stderr line."""
    try:
        with FindingsLock(team):
            if back is not None:
                with held.open("a") as log:
                    log.write(back + "\n")
            if rest:
                claim.write_text("".join(f"{line}\n" for line in rest))
            else:
                claim.unlink(missing_ok=True)
    except OSError as e:
        print(f"{claim}: claim not updated ({e}); a later publish may file its lines again", file=sys.stderr)
