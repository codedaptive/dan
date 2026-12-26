from __future__ import annotations

from dan.ports.session import Session

from dan.runtime.lanes import Lanes
from dan.runtime.published import Published
from dan.runtime.records import Records

import fnmatch
from pathlib import Path

from dan.manifest.landing import landing
from dan.runtime.api_resume.local_leftovers import local_leftovers
from dan.runtime.api_resume.zone_copies import zone_copies
from dan.runtime.detached import detached_wo_branches
from dan.runtime.git import git_error_line


def branch_leftovers(session: Session, t, team):
    """Return local and remote leftovers, unmirrored branches, local, remote and allowed
    counts, and the note zone_copies gives. A failed git read raises RuntimeError.

    With [land] enabled, a non-lab team's integration branch is allowed. Work orders
    and requests are allowed until v55_wo_finished or v55_req_finished says otherwise,
    even when checked out. Unmirrored then holds the base, branch_keep and allow-glob
    branches origin has at another SHA or lacks, never main, candidate or a local
    zone/*, and the landed zone refs zone_copies lists.
    Without [land] enabled, unmirrored compares every allowed branch and the note is empty.
    """
    ports = session.ports
    def lines(*args):
        result = ports.proc.capture(['git', '-C', str(t.repo), *args])
        if result.returncode:
            raise RuntimeError(f"git {' '.join(args)}: {git_error_line(result)}")
        return [line for line in result.stdout.splitlines() if line]

    keep = kept_branches(session, t, team)
    allow = ["pin/*", *t.m.get("branch_allow", [])]
    checked_out, local, remote = branch_refs(lines)
    if getattr(t, "root", None):
        checked_out |= detached_wo_branches(ports.files, Path(t.root) / "land" / "wo", lines("worktree", "list", "--porcelain"))

    lands = landing(t)
    finished = Published.v55_wo_finished(session, t) if lands else None
    req_finished = Published.v55_req_finished(session, t) if lands else None
    team_branches = {t.integration} if lands and not t.lab else set()

    def ok(b):
        if finished and b.startswith("wo/"):
            return not finished(b)
        if req_finished and b.startswith("req/"):
            return not req_finished(b)
        return (b in keep or b in checked_out or b in team_branches
                or any(fnmatch.fnmatch(b, g) for g in allow))

    extra_local = local_leftovers(t, local, ok)
    allowed = {b for b in local if ok(b)}
    unmirrored = [b for b in allowed - (checked_out - keep) if remote.get(b) != local[b]]
    zone_note = ""
    if lands:
        copies, zone_note = zone_copies(session, t, lines)
        unmirrored = [b for b in unmirrored if _heads_named(t, b, allow)] + copies
    return (extra_local, sorted(b for b in remote if not ok(b)), sorted(unmirrored),
            len(local), len(remote), len(allowed), zone_note)


def _heads_named(t, branch, allow):
    """Whether a landing team's branch is expected on origin under its own name."""
    if branch.startswith("zone/") or branch in {"main", "candidate"}:
        return False
    return (branch == t.base or branch in t.m.get("branch_keep", [])
            or any(fnmatch.fnmatch(branch, g) for g in allow))


def kept_branches(session: Session, t, team):
    """The team's permanent branches under Bob's rule (2026-10-23): its base, exchange and
    integration (factory teams; with [land] enabled init makes no exchange, so only an existing one is kept), local lane branches,
    and the manifest's `branch_keep` (moot: stable/1.0.x). With [land] enabled also zone/<lane>
    for every lane, pinned ones included, and zone/orc.
    """
    keep = {t.base, *t.m.get("branch_keep", [])}
    if not t.lab:
        keep |= {t.exchange, t.integration}
    keep |= {Lanes.lane_branch(t, n, r) for n, r in team["lanes"].items() if not r.get("ref")}
    if landing(t):
        keep |= {f"zone/{n}" for n in [*team["lanes"], "orc"]}
    return keep


def cmd_branch_audit(session: Session, t, args):
    """Branches that Bob's rule (2026-10-23) does not allow, here and on GitHub. The rule:
    GitHub mirrors the machine (with [land] enabled, as branch_leftovers says),
    and when work is idle the only branches are stable/1.0.x, develop/1.1.x, exchange,
    integration, one lane/<lane> per lane (and, with [land] enabled, one zone/<zone> per lane
    plus zone/orc), the pins other teams check out (pin/*), and work in progress. Work in
    progress here means a branch that a worktree has checked out, or a name matching the
    manifest's `branch_allow` globs; with [land] enabled a non-lab team's integration
    branch is allowed too, and a wo/* branch is work in progress until its work order is finished by its
    retired record (<wo>.retired.json; not one given up: no "joined" key, removed_by abandoned or folder-remove) or
    by its name in a published row's wos (land/v55-published.jsonl), unless a live record, a held mark or an
    unreadable landed or retired record says otherwise (v55_wo_finished), checked out or not; a
    req/<zone>/rwt-<request> branch is work in progress until its request is named in the wos of a published row
    of its zone and has neither a live record nor a folder wo/<zone>/<request> (v55_req_finished).
    Lists, never deletes; exits 1 for cleanup and 2 if git cannot read the branch inventory.
    With [land] enabled, main and candidate are never reported as unmirrored, and a zone's copy is checked on
    [land] zone_remote; when that is not set, one line says so and the exit code is unchanged."""
    team = Records.load_team(session, t)
    try:
        (extra_local, extra_remote, unmirrored, nlocal, nremote, nallowed,
         zone_note) = branch_leftovers(session, t, team)
    except RuntimeError as error:
        print(f"branch-audit: {error}", file=session.ports.stderr())
        return 2
    print(f"branches: {nlocal} here, {nremote} on GitHub; allowed by the rule: {nallowed} here", file=session.ports.stdout())
    if zone_note:
        print(zone_note, file=session.ports.stdout())
    for title, items in (("here, not allowed", extra_local), ("on GitHub, not allowed", extra_remote),
                         ("allowed but GitHub differs (or lacks it)", unmirrored)):
        if items:
            print(f"{title}: {len(items)}", file=session.ports.stdout())
            for b in items[:60]:
                print(f"  {b}", file=session.ports.stdout())
            if len(items) > 60:
                print(f"  ... and {len(items) - 60} more", file=session.ports.stdout())
    if extra_local or extra_remote or unmirrored:
        return 1
    print("clean: only the allowed branches, and GitHub matches", file=session.ports.stdout())
    return 0


def branch_refs(lines):
    """(checked_out, local, remote) for branch_leftovers: the branches the repo's worktrees have checked out, and
    {branch: sha} for refs/heads here and on origin, read through lines (git -C <repo> <args>, its non-empty lines)."""
    checked_out = {l.split(" ", 1)[1].replace("refs/heads/", "") for l in lines("worktree", "list", "--porcelain")
                   if l.startswith("branch ")}
    local = {l.split()[1]: l.split()[0] for l in lines("for-each-ref", "--format=%(objectname) %(refname:short)", "refs/heads")}
    remote = {}
    for l in lines("ls-remote", "--heads", "origin"):
        sha, ref = l.split()
        remote[ref.replace("refs/heads/", "")] = sha
    return checked_out, local, remote
