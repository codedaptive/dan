from __future__ import annotations

from dan.ports.session import Session

from dan.runtime.backups import Backups
from dan.runtime.lanes import Lanes
from dan.runtime.published import Published
from dan.runtime.records import Records
from dan.runtime.worktrees import Worktrees

import fnmatch
import functools
from datetime import datetime
from pathlib import Path

from dan.manifest.branch_lines import branch_lines
from dan.manifest.landing import land_v55, landing, landing_branch
from dan.model.errors import ManifestError
from dan.model.text_without_credentials import text_without_credentials
from dan.paths.is_zone_head import is_zone_head
from dan.runtime.detached import detached_wo_branches
from dan.runtime.backup_remote import backup_remote
from dan.runtime.declared_main_and_candidates import declared_main_and_candidates
from dan.runtime.git import git_error_line
from dan.runtime.heads_name import heads_name
from dan.runtime.mirror_ran import mirror_ran
from dan.runtime.mirror_target import mirror_target

_SWEEP_DUE_MIN = 60


def branch_leftovers(session: Session, t, team):
    """Return local and remote leftovers, unmirrored branches, local, remote and allowed
    counts, backups behind and sweeps due. A failed git read raises RuntimeError except
    for merge-base, where failure means ancestry could not be established. A malformed
    branch line or candidate in the manifest raises ManifestError.

    On every team, zone/*, zone-replay/* and checkpoint/* refs are never listed as leftovers
    (here, on the heads remote or as refs/backup copies) or as behind. Under v55 a local zone/,
    zone-replay/ or checkpoint/ head with no refs/backup copy after a mirror run recorded
    success (<team home>/v2/mirror-success.json) is listed as unmirrored. On every team, the
    integration branch is listed as unmirrored only when its refs/backup copy is missing after a
    recorded mirror success; a rewritten copy is not listed, and it is never behind. Under v55 a
    lane head (the team's lane prefix) not checked out in a team worktree is never listed as
    unmirrored; a checked-out one whose copy is missing or diverged is.

    Under [land] v55, non-lab integration and landing branches are allowed. Work orders
    and requests are allowed until v55_wo_finished or v55_req_finished says otherwise,
    even when checked out. Finished request backups are never remote leftovers; recent
    ones appear in sweep due. Ancestral backups count as behind. The declared main and
    candidates (declared_main_and_candidates) are never reported as unmirrored.
    Without v55, the base (which the mirror never copies) is not reported as unmirrored either,
    and backups behind and sweeps due are empty.
    """
    ports = session.ports
    def lines(*args):
        result = ports.proc.capture(['git', '-C', str(t.repo), *args])
        if result.returncode:
            if args[0] == "merge-base":
                return []
            raise RuntimeError(f"git {' '.join(map(text_without_credentials, args))}: "
                               f"{text_without_credentials(git_error_line(result))}")
        return [line for line in result.stdout.splitlines() if line]

    keep = kept_branches(session, t, team)
    exempt = declared_main_and_candidates(t.m)
    develops = [line.develop for line in branch_lines(t.m)]
    allow = ["pin/*", *t.m.get("branch_allow", []), *develops, *sorted(exempt)]
    heads = mirror_target(ports, t)
    checked_out, local, remote = branch_refs(lines, heads)
    if getattr(t, "root", None):
        checked_out |= detached_wo_branches(ports.files, Path(t.root) / "land" / "wo", lines("worktree", "list", "--porcelain"))

    v55 = land_v55(t)
    finished = Published.v55_wo_finished(session, t) if v55 else None
    req_finished = Published.v55_req_finished(session, t) if v55 else None
    team_branches = {t.integration, landing_branch(t)} if v55 and not t.lab else set()

    def ok(b):
        if finished and b.startswith("wo/"):
            return not finished(b)
        if req_finished and b.startswith("req/"):
            return not req_finished(b)
        return (b in keep or b in checked_out or b in team_branches
                or any(fnmatch.fnmatch(b, g) for g in allow))

    extra_local = Backups.local_leftovers(session, t, local, ok)
    allowed = {b for b in local if ok(b)}
    compare = (allowed - (checked_out - keep)) | {b for b in local if is_zone_head(b)}
    target, _ = backup_remote(ports, t, create=False)
    ran = functools.cache(lambda: mirror_ran(ports.files, t.home))
    if v55:
        mirror, candidates, behind = Worktrees.v55_mirror(
            t, remote, local, allow, lines, target, heads_enabled=bool(heads)
        )
        extra_remote, sweep_due = _remote_leftovers(session, t, candidates, team_branches, ok)
        unmirrored, backup_behind = _mirror_status(local, compare, mirror, behind, ran, exempt, t.integration,
                                                    checked_out, t.prefix)
    else:
        extra_remote = sorted(b for b in remote if not ok(b) and not is_zone_head(b))
        if target:
            backups = {
                ref.removeprefix("refs/backup/"): sha
                for sha, ref in (l.split() for l in lines("ls-remote", target, "refs/backup/*"))
            }
            unmirrored = sorted(b for b in compare
                                if b not in exempt and b != t.base and not is_zone_head(b)
                                and (b not in backups and ran() if b == t.integration
                                     else backups.get(b) != local[b]))
        else:
            unmirrored = []
        backup_behind, sweep_due = [], []
    return (extra_local, extra_remote, unmirrored, len(local), len(remote), len(allowed),
            backup_behind, sweep_due)


def _mirror_status(local, compare, mirror, behind, ran, exempt, integration, checked_out, prefix):
    unmirrored, backup_behind = [], []
    for branch in sorted(compare):
        if mirror(branch) == local[branch]:
            continue
        if branch == integration or is_zone_head(branch):
            if mirror(branch) is None and ran():
                unmirrored.append(branch)
            continue
        if behind(branch, local[branch]):
            backup_behind.append(branch)
        elif branch not in exempt and (branch in checked_out or not branch.startswith(prefix)):
            unmirrored.append(branch)
    return unmirrored, backup_behind


def _remote_leftovers(session: Session, t, candidates, team_branches, ok):
    extra, finished_backups = [], []
    for ref in candidates:
        branch = ref.removeprefix("refs/backup/")
        if branch in team_branches or (branch.startswith(("wo/", "req/")) and ok(branch)):
            continue
        if ref.startswith("refs/backup/req/"):
            finished_backups.append(ref)
        else:
            extra.append(ref)
    return extra, _sweep_due(session, t, finished_backups)


def _sweep_due(session: Session, t, finished_backups):
    """List finished request backups first published 0 to under _SWEEP_DUE_MIN minutes
    ago, in sorted order. Read each zone's publication times once."""
    ports = session.ports
    now = datetime.fromtimestamp(ports.clock.now()).astimezone()
    times = {}
    due = []
    for r in finished_backups:
        zone, _, last = r.removeprefix("refs/backup/req/").rpartition("/")
        if zone not in times:
            times[zone] = Published.published_times(session, t, zone)
        when = times[zone].get(last.removeprefix("rwt-"))
        if when is not None and 0 <= (now - when).total_seconds() < _SWEEP_DUE_MIN * 60:
            due.append(r)
    return sorted(due)


def kept_branches(session: Session, t, team):
    """The team's permanent branches under Bob's rule (2026-10-23): its base, exchange and
    integration (factory teams; under [land] v55 init makes no exchange, so only an existing one is kept), landing (non-lab landing teams, v5.4), local lane branches,
    and the manifest's `branch_keep` (moot: stable/1.0.x). Under [land] v55 also zone/<lane>
    for every lane, pinned ones included, and zone/orc.
    A local landing branch whose name starts with the lane prefix also enters
    sweep_landed_branches' squash-trailer search: work on landing has landed.
    """
    keep = {t.base, *t.m.get("branch_keep", [])}
    if not t.lab:
        keep |= {t.exchange, t.integration}
        if landing(t):
            keep.add(landing_branch(t))
    keep |= {Lanes.lane_branch(t, n, r) for n, r in team["lanes"].items() if not r.get("ref")}
    if land_v55(t):
        keep |= {f"zone/{n}" for n in [*team["lanes"], "orc"]}
    return keep


def cmd_branch_audit(session: Session, t, args):
    """Branches that Bob's rule (2026-10-23) does not allow, here and on the heads remote. The rule:
    the heads remote mirrors the machine (under [land] v55 as refs/backup/<branch>, see branch_leftovers),
    and when work is idle the only branches are stable/1.0.x, develop/1.1.x, exchange,
    integration, one lane/<lane> per lane, the pins other teams check out (pin/*), and work in progress. Work in
    progress here means a branch that a worktree has checked out, or a name matching the
    manifest's `branch_allow` globs; under [land] v55 a non-lab team's integration and landing
    branches are allowed too, and a wo/* branch is work in progress until its work order is finished by its
    retired record (<wo>.retired.json; not one given up: no "joined" key, removed_by abandoned or folder-remove) or
    by its name in a published row's wos (land/v55-published.jsonl), unless a live record, a held mark or an
    unreadable landed or retired record says otherwise (v55_wo_finished), checked out or not; a
    req/<zone>/rwt-<request> branch is work in progress until its request is named in the wos of a published row
    of its zone and has neither a live record nor a folder wo/<zone>/<request> (v55_req_finished).
    On every team, zone/*, zone-replay/* and checkpoint/* refs are never listed as leftovers (here, on the heads remote
    or as refs/backup copies) or as behind. Under v55 a local zone/, zone-replay/ or checkpoint/ head with no
    refs/backup copy after a mirror run recorded success (<team home>/v2/mirror-success.json) is listed as unmirrored.
    On every team, the integration branch is listed as unmirrored only when its refs/backup copy is missing after a
    recorded mirror success, and never as behind. Under v55 a lane/<lane> head not checked out in a team worktree is
    never listed as unmirrored; a checked-out one whose copy is missing or diverged is. The counts and the remote leftovers name the team's heads remote.
    Lists, never deletes; exits 1 for cleanup and 2 if git cannot read the branch inventory or the manifest
    cannot be read (a malformed branch line or candidate).
    The declared main and candidates are never reported as unmirrored. Ancestral backups are behind,
    not cleanup. Finished request backups are not cleanup either; those published within the past hour are listed as sweep due."""
    team = Records.load_team(session, t)
    try:
        (extra_local, extra_remote, unmirrored, nlocal, nremote, nallowed, backup_behind,
         sweep_due) = branch_leftovers(session, t, team)
    except (RuntimeError, ManifestError) as error:
        print(f"branch-audit: {error}", file=session.ports.stderr())
        return 2
    name = heads_name(t.heads_remote)
    remote = name or "the remote"
    here = f"{nlocal} here" if name is None else f"{nlocal} here, {nremote} on {name}"
    print(f"branches: {here}; allowed by the rule: {nallowed} here", file=session.ports.stdout())
    for title, items in (("here, not allowed", extra_local), (f"on {remote}, not allowed", extra_remote),
                         (f"allowed but {remote} differs (or lacks it)", unmirrored),
                         ("backup behind, next push due", backup_behind), ("sweep due", sweep_due)):
        if items:
            print(f"{title}: {len(items)}", file=session.ports.stdout())
            for b in items[:60]:
                print(f"  {b}", file=session.ports.stdout())
            if len(items) > 60:
                print(f"  ... and {len(items) - 60} more", file=session.ports.stdout())
    if extra_local or extra_remote or unmirrored:
        return 1
    if backup_behind:
        print(f"clean: only the allowed branches; {remote}'s backups catch up at the next push", file=session.ports.stdout())
    elif sweep_due:
        print(f"clean: only the allowed branches; the next sweep deletes {remote}'s backups of published requests", file=session.ports.stdout())
    elif name is None:
        print("clean: only the allowed branches", file=session.ports.stdout())
    else:
        print(f"clean: only the allowed branches, and {name} matches", file=session.ports.stdout())
    return 0


def branch_refs(lines, heads: str) -> tuple[set[str], dict[str, str], dict[str, str]]:
    """(checked_out, local, remote) for branch_leftovers: the branches the repo's worktrees have checked out, and
    {branch: sha} for refs/heads here and on the configured heads target, read through lines."""
    checked_out = {l.split(" ", 1)[1].replace("refs/heads/", "") for l in lines("worktree", "list", "--porcelain")
                   if l.startswith("branch ")}
    local = {l.split()[1]: l.split()[0] for l in lines("for-each-ref", "--format=%(objectname) %(refname:short)", "refs/heads")}
    if not heads:
        return checked_out, local, {}
    remote = {}
    for l in lines("ls-remote", "--heads", heads):
        sha, ref = l.split()
        remote[ref.replace("refs/heads/", "")] = sha
    return checked_out, local, remote
