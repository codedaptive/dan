import json
from contextlib import contextmanager

from dan.landing.findings.store import append_findings
from dan.landing.review.findings import FindingsLock
from dan.landing.review.routing import security_fix_forward
from dan.landing.shared.commands import SECURITY_HELD_DIR, now
from dan.landing.shared.seat_recipient import seat_recipient
from dan.ports.landing import LandingPorts


def security_findings(ports: LandingPorts, folder):
    """The security findings in request folder `folder`'s guard file: the zone tool's review_findings items of kind
    "security", in its order; [] when there are none. A damaged guard file raises whatever review_findings raises, so
    the caller keeps the folder rather than lose a finding."""
    return [f for f in ports.zone_tool().review_findings(folder) if f.get("kind") == "security"]


@contextmanager
def hold_security_findings(ports: LandingPorts, team, rec, findings):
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
        line = json.dumps(
            {
                "where": finding.get("where"),
                "severity": finding.get("severity"),
                "owner": finding.get("owner") or zone,
                "text": finding.get("text"),
                "wo": finding.get("wo") or rec["wo"],
                "time": now(ports),
            }
        )
        try:
            ports.files.ensure_folder(held.parent)
            with FindingsLock(team, ports=ports):
                ports.files.append(held, line + "\n")
        except OSError as e:
            ports.emit(f"security finding {finding.get('where')} ({rec['wo']}) not held: {e}", file=ports.stderr())
            states.append(f"Not held ({e}): file it by hand on the zone's next published change.")
            continue
        added.append(line)
        states.append(f"Held for zone {zone}'s next publish, which files it on that change as a fix-forward.")
    try:
        yield states
    except BaseException:
        if added:
            _hold_security_findings_back_out(ports, team, held, added)
        raise


def _hold_security_findings_back_out(ports: LandingPorts, team, held, added):
    """Remove one copy of each of `added` from the held file under FindingsLock; a failure is one stderr line."""
    try:
        with FindingsLock(team, ports=ports):
            lines = ports.files.read_text(held).splitlines()
            for line in added:
                if line in lines:
                    lines.remove(line)
            ports.files.write_text(held, "".join((f"{line}\n" for line in lines)))
    except Exception as e:  # the removal's own exception is the one that propagates
        ports.emit(f"{held}: held findings of the removal that failed not taken back: {e}", file=ports.stderr())


def raise_security_findings(team, rec, findings, states=None):
    """Raise each of `findings` (security_findings of request rec's folder, which is gone or kept) to the orchestrator
    with one NOTE: its severity, file:line, owner (its own, or the zone), work order (its own, or rec's) and text
    (rule 12: the raise waits for nothing). `states` are one sentence per finding (hold_security_findings' for a
    joined folder, retire_gone_workspace's for an unjoined one); with none, each NOTE says the folder was removed
    without a join, so no publish files the finding."""
    zone = rec["zone"]
    unheld = f"Held nothing: {rec['tree']} was removed without a join, so no publish files it; it is raised only."
    for finding, state in zip(findings, states or [unheld] * len(findings)):
        team.notify(
            seat_recipient(team.m, "orc"),
            "NOTE",
            f"SECURITY | zone {zone} | work order {finding.get('wo') or rec['wo']} | "
            f"sev {finding.get('severity')} | {finding.get('where')}: {finding.get('text')} | "
            f"owner {finding.get('owner') or zone}. {state} It holds no work (rule 12).",
        )


def file_held_findings(ports: LandingPorts, team, zone, row):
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
    if not ports.files.exists(held) and not ports.files.exists(
        claim
    ):  # before the lock: FindingsLock makes the findings folder
        return
    try:
        with FindingsLock(team, ports=ports):
            if ports.files.exists(held):
                ports.files.append(claim, ports.files.read_text(held))
                ports.files.remove(held)
            lines = (
                [line for line in ports.files.read_text(claim).splitlines() if line.strip()]
                if ports.files.exists(claim)
                else []
            )
    except Exception as e:  # the publish has happened: a damaged held or claim file is one line, never a raise
        ports.emit(f"held security findings of {zone} not filed: {e}", file=ports.stderr())
        return
    change, commit = row["change_id"], row["commit"]
    m = f"codeteam-land {team.manifest}"
    for i, line in enumerate(lines):
        try:
            finding = _file_held_findings_file(ports, team, zone, change, commit, json.loads(line))
        except Exception as e:
            ports.emit(
                f"held security finding not filed on {change}: {e}; held for the next publish: {line}",
                file=ports.stderr(),
            )
            _file_held_findings_done(ports, team, held, claim, lines[i + 1 :], back=line)
            continue
        _file_held_findings_done(ports, team, held, claim, lines[i + 1 :])
        try:
            security_fix_forward(ports,
                team, finding, f"change {change} at {commit[:12]}", f"{m} squash {zone} --fixes {finding['id']}"
            )
        except Exception as e:
            ports.emit(f"{finding['id']} filed but not raised: {e}", file=ports.stderr())
    if not lines:
        _file_held_findings_done(ports, team, held, claim, [])


def _file_held_findings_file(ports: LandingPorts, team, zone, change, commit, held):
    """Append one held finding to findings/<change>.json, built as change_finding builds a row; the row filed."""
    (finding,) = append_findings(ports,
        team,
        change,
        lambda items: [
            {
                "id": f"{change}#{len(items) + 1}",
                "time": now(ports),
                "by": "security-held",
                "also": [],
                "feature": change,
                "change_id": change,
                "commit": commit,
                "wos": [held["wo"]],
                "zone": zone,
                "where": held["where"],
                "severity": held["severity"],
                "kind": "security",
                "what": held["text"],
                "belongs": None,
                "state": "open",
                "fixed_by": None,
                "closed": None,
                "reason": None,
            }
        ],
    )
    return finding


def _file_held_findings_done(ports: LandingPorts, team, held, claim, rest, back=None):
    """Under FindingsLock, append `back` (a line not filed) to the held file, then leave `rest` in the claim file,
    deleting it when none is left; a failure is one stderr line."""
    try:
        with FindingsLock(team, ports=ports):
            if back is not None:
                ports.files.append(held, back + "\n")
            if rest:
                ports.files.write_text(claim, "".join((f"{line}\n" for line in rest)))
            else:
                ports.files.remove(claim, missing_ok=True)
    except OSError as e:
        ports.emit(f"{claim}: claim not updated ({e}); a later publish may file its lines again", file=ports.stderr())
