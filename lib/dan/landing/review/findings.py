"""Findings for landing reviews."""
import errno
import json
import re
import shlex

from dan.landing.queue.followups import load_slow_tests, slow_tests_path
from dan.landing.shared.commands import die, now, spawn
from dan.landing.shared.records import save_record
from dan.paths.lane import safe
from dan.ports.landing import LandingPorts
from dan.review.findings import drop_slow

# ---------------------------------------------------------------- review
# Stage 3 (the guard alone) reviews work-order commits before landing; Nagatha writes tests in feature rounds after
# landing. Perkins is not a feature owner: he reviews landed work when his orchestrator asks (D561).

FINDING_KINDS = ("spec", "architecture", "boundary", "layer", "security", "test", "comment", "convention", "other")


# findings: land/findings/<feature>.json (<change> under v5.5, <wo> for tool findings), a list of entries

def findings_path(team, f):
    return team.dir / "findings" / f"{safe(f)}.json"


class FindingsLock:
    """Serialize finding edits on the same inode as the change and publication commands."""

    def __init__(self, team, *, ports: LandingPorts):
        self.files = ports.files
        self.p = team.dir / "findings" / ".lock"
        self.files.ensure_folder(self.p.parent)

    def __enter__(self):
        self.fd = self.files.lock(self.p, mode=0o644)

    def __exit__(self, *a):
        self.files.unlock(self.fd)


def load_findings(team, f, *, ports: LandingPorts):
    """The findings of f; [] when it has no file. A file that cannot be read or is not JSON raises."""
    try:
        text = ports.files.read_text(findings_path(team, f))
    except OSError as error:
        if error.errno == errno.ENOENT:
            return []
        raise
    return json.loads(text)


def save_findings(team, f, items, *, ports: LandingPorts):
    p = findings_path(team, f)
    tmp = p.with_name(f".{p.name}.tmp")
    ports.files.write_text(tmp, json.dumps(items, indent=1) + "\n")
    ports.files.move_atomic(tmp, p)


def find_finding(team, fid, *, ports: LandingPorts):
    f = fid.rsplit("#", 1)[0]
    return next((x for x in load_findings(team, f, ports=ports) if x["id"] == fid), None)


def update_finding(team, fid, *, ports: LandingPorts, **fields):
    f = fid.rsplit("#", 1)[0]
    with FindingsLock(team, ports=ports):
        items = load_findings(team, f, ports=ports)
        for x in items:
            if x["id"] == fid:
                x.update(fields)
        save_findings(team, f, items, ports=ports)


def all_findings(team, *, ports: LandingPorts):
    for p in sorted(ports.files.glob(team.dir / "findings", "*.json")):
        try:
            yield from json.loads(ports.files.read_text(p))
        except ValueError:
            pass


def agree_finding(team, feature: str, fid: str, me: str, *, ports: LandingPorts) -> None:
    with FindingsLock(team, ports=ports):
        items = load_findings(team, feature, ports=ports)
        x = next((x for x in items if x["id"] == fid), None) or die(ports, f"no finding {fid} in {feature}")
        if me != x["by"] and me not in x["also"]:
            x["also"].append(me)
        save_findings(team, feature, items, ports=ports)
    print(f"{fid}: {me} agrees (no new request)")


def cmd_findings(team, a, *, ports: LandingPorts):
    """The findings of one feature or published change, or all of them, with --open and --zone filters; under
    [land] v55 the listing of all of them also holds the findings Kong sent back, has not approved since
    and has not dropped (sent-back-drop)."""
    from dan.landing.findings.listing import (
        filtered_findings,
        findings_key,
        print_findings,
    )
    key = findings_key(ports, team, a.feature)
    items = filtered_findings(load_findings(team, key, ports=ports) if key else list(all_findings(team, ports=ports)), a)
    # A named feature or change has no sent-back findings of its own.
    held = ([] if key else ports.sent_back_open(team, a.zone)) if team.v55 else None
    if a.json:
        print(json.dumps(items if held is None else {"findings": items, "sent_back": held}, indent=1))
        return
    print_findings(ports, items, held)


def cmd_finding_drop(team, a, *, ports: LandingPorts):
    """Drop an open finding (or a slow-tests follow-up, slow#N), and withdraw the finding's FIX-FORWARD requests
    whose turn v2 has not run yet."""
    if re.fullmatch(r"slow#\d+", a.id):
        # R-35: a slow-tests follow-up judged not real is dropped like a finding, in slow-tests.json (D476).
        with FindingsLock(team, ports=ports):
            items = drop_slow(load_slow_tests(team, ports=ports), a.id, a.reason, ports.actor, now(ports))
            if items is None:
                die(ports, f"no open slow-tests follow-up {a.id} ({slow_tests_path(team)})")
            save_record(ports, slow_tests_path(team), items)
        print(f"{a.id}: dropped")
        return
    find_finding(team, a.id, ports=ports) or die(ports, f"no finding {a.id}")
    update_finding(team, a.id, state="dropped", reason=a.reason, closed=now(ports),
                   dropped_by=ports.actor, ports=ports)
    print(f"{a.id}: dropped")
    _withdraw_fix_forward(team, a.id, ports=ports)


def _withdraw_fix_forward(team, fid, *, ports: LandingPorts):
    """One `codeteam2 drop` of the message ids Team.notify logged for this finding's FIX-FORWARD posts; v2 reports a
    message delivered and past its turn as not dropped and leaves it. The trailing " |" keeps X#1 from matching X#10.
    say prints one id (#42) or, for several targets, #44,45; a broadcast's range (#1..#9) has no ids to take.
    This stands in for re-reading a finding's state before its post (Orc #14051), with three limits: messages posted
    before notify logged them are not withdrawn; a drop within seconds of a post can miss its id, since notify's say
    runs in the background and may not have written the log yet; and fix-forward-sent.log is never trimmed."""
    try:
        lines = ports.files.read_text(team.dir / "fix-forward-sent.log").splitlines()
    except OSError as error:
        if error.errno != errno.ENOENT:
            raise
        return
    ids = list(dict.fromkeys(i for line in lines if f"FIX-FORWARD {fid} |" in line
                             for m in re.finditer(r"\| #([\d,]+) \|", line) for i in m.group(1).split(",")))
    if not ids:
        return
    tmpl = team.c("withdraw", f"{ports.bin_dir.parent / 'v2' / 'bin' / 'codeteam2'} drop {{manifest}} {{ids}} --note {{note}}")
    spawn(ports, tmpl.format(manifest=shlex.quote(str(team.manifest)), ids=" ".join(shlex.quote(i) for i in ids),
                      note=shlex.quote(f"finding {fid} dropped")))


def close_named_fixes(team, rec, *, ports: LandingPorts):
    for fid in rec.get("fixes") or []:
        update_finding(team, fid, state="closed", fixed_by=rec["wo"], closed=now(ports), ports=ports)
