from __future__ import annotations

from dan.runtime.backups import Backups
from dan.runtime.lanes import Lanes
from dan.runtime.output import Output
from dan.runtime.published import Published
from dan.runtime.records import Records

import re
from pathlib import Path

from dan.ports.session import RuntimePorts, Session
from dan.runtime.api_resume.activity import (
    _someone_inside,
    _worktrees,
)
from dan.runtime.api_resume.branch_sweep import delete_github_copies
from dan.runtime.api_resume.removal import (
    _landed,
    _remove_wt,
)
from dan.runtime.git import git


def _ledger_rows_for(session: Session, t, team, feature):
    """(lane, worktree ids) from every lane ledger row, open or closed, named after the feature."""
    ports = session.ports
    out_ = []
    for n, r in team["lanes"].items():
        for name, col in ((".ledger.md", 2), (".ledger-closed", 1)):
            f = Lanes.lane_ledger_dir(session, t, n, r) / name
            if not ports.files.exists(f):
                continue
            for line in ports.files.read_text(f, errors='ignore').splitlines():
                parts = [x.strip() for x in line.split("·")]
                if len(parts) == 3 and parts[0] == feature:
                    out_.append((n, [w for w in parts[col].split(",") if w and w != "-"]))
    return out_


def _remote_heads(ports: RuntimePorts, t):
    """origin's branches -> sha, read once per run; {} when backup is off or there is no origin."""
    key = str(t.repo)
    if key not in ports.state.remote_heads:
        heads = {}
        if t.backup and git(ports, t.repo, "remote", "get-url", "origin", check=False).returncode == 0:
            r = git(ports, t.repo, "ls-remote", "--heads", "origin", check=False)
            for l in r.stdout.splitlines():
                sha, ref = l.split()
                heads[ref.replace("refs/heads/", "")] = sha
        ports.state.remote_heads[key] = heads
    return ports.state.remote_heads[key]


def _request_branch(w):
    """The branch of a request worktree recorded on a ledger row: a ccwuji request folder .../wo/<zone>/<name> ->
    req/<zone>/rwt-<name>; an id, agent-<id>, or any other path -> worktree-agent-<id>."""
    p = Path(w)
    if "/" in w and p.parent.parent.name == "wo":
        return f"req/{p.parent.name}/rwt-{p.name}"
    i = p.name if "/" in w else w
    return "worktree-" + (i if i.startswith("agent-") else f"agent-{i}")


def drop_request_branches(session: Session, t, ids, why, dry_run) -> int:
    """Delete the branches of a request's recorded worktrees, here and on GitHub: superseded leads and
    failed attempts of a request that has landed, or of a feature that is approved (WB1, Bob
    2026-10-28). A branch still checked out in a worktree is left for that worktree's own sweep. A GitHub
    copy goes only when this repo holds its commit: unseen work is never deleted.
    A ccwuji req/<zone>/rwt-<name> branch is never deleted here (ccwuji's folder remove owns it, with its snapshot
    ref); only its GitHub copy refs/backup/<branch> goes, and only when v55_req_finished says the request is finished
    (published, no live record, no folder). Returns how many branches or copies it deleted (would, in a dry run)."""
    ports = session.ports
    repo = str(t.repo)
    checked_out = {l.split(" ", 1)[1].replace("refs/heads/", "")
                   for l in git(ports, t.repo, "worktree", "list", "--porcelain", check=False).stdout.splitlines()
                   if l.startswith("branch ")}
    branches = [b for b in map(_request_branch, ids) if b not in checked_out]
    req = [b for b in branches if b.startswith("req/")]

    def drop_req_copies():
        backups, finished = Backups.sweep_backups(session, t, repo), Published.v55_req_finished(session, t)
        n = 0
        for b in req:
            if b not in backups or not finished(b):
                continue
            if dry_run:
                Output.say_line(session, f"  would delete {b} (GitHub backup; {why})"); n += 1; continue
            if delete_github_copies(session, repo, b, False, True)[1]:
                Output.say_line(session, f"  deleted {b} (GitHub backup; {why})"); n += 1
        return n

    remote = _remote_heads(ports, t)
    n = drop_req_copies() if req else 0
    for b in branches:
        if b.startswith("req/"):
            continue
        here = git(ports, t.repo, "rev-parse", "-q", "--verify", f"refs/heads/{b}", check=False).returncode == 0
        there = b in remote and git(ports, t.repo, "cat-file", "-e", f"{remote[b]}^{{commit}}", check=False).returncode == 0
        if not (here or there):
            continue
        where = " and ".join(x for x, on in (("here", here), ("GitHub", there)) if on)
        if dry_run:
            Output.say_line(session, f"  would delete {b} ({where}; {why})"); n += 1; continue
        if here:
            git(ports, t.repo, "branch", "-D", b, check=False)
        if there:
            if git(ports, t.repo, "push", "-q", "origin", "--delete", b, check=False).returncode == 0:
                remote.pop(b, None)
        Output.say_line(session, f"  deleted {b} ({where}; {why})"); n += 1
    return n


def drop_approved_request_branches(session: Session, t, team, dry_run, only_lane="") -> int:
    """For request leads: once a feature is approved, every request worktree branch its lanes'
    ledgers recorded for it goes, here and on GitHub, superseded attempts included. Once per feature."""
    n = 0; done = []
    for f, rec in team.get("features", {}).items():
        if not rec.get("approved") or rec.get("request_branches_dropped"):
            continue
        for lane, ids in _ledger_rows_for(session, t, team, f):
            if only_lane and lane != only_lane:
                continue
            n += drop_request_branches(session, t, ids, f"feature {f} approved", dry_run)
        if not dry_run and not only_lane:
            done.append(f)
    if done:
        with_lock = Records.load_team(session, t, write=True)
        for f in done:
            if f in with_lock.get("features", {}):
                with_lock["features"][f]["request_branches_dropped"] = True
        Records.save_json(session, t.team_file, with_lock)
        Records.release_team_lock(session)
    return n


def sweep_closed_requests(session: Session, t, team, dry_run, only_lane, tiers) -> int:
    """A closed request that is done: the GitHub backups of its finished ccwuji branches go, and every legacy worktree
    its ledger row recorded goes too (unless it is the lane's own or someone is inside it), with its branch. These
    are the failed attempts, superseded leads and gauntlet losers, which will never be accepted. A ccwuji folder
    (its branch is req/<zone>/rwt-<name>) and its worktree entry are never removed here, in any row, because only
    the landing tool removes a request folder (SPEC v5.5 §5 step 4). A row whose worktrees are all ccwuji folders is
    done when v55_req_finished says each folder's branch is finished (ccwuji commits name their request in a
    `Wuji-Request: rwt-<name>` trailer); any other row is done when its squash (trailer Request: <name>) is accepted
    on the base, or on integration where one exists. A row that is not done stays in .ledger-closed."""
    ports = session.ports
    repo = str(t.repo); removed = 0
    finished = None

    def done(swt, req, branches, wuji):
        nonlocal finished
        if wuji:
            finished = finished or Published.v55_req_finished(session, t)
            return all(finished(b) for b in branches)
        sq = ports.proc.capture(['git', '-C', str(swt), 'log', '--format=%H', f'--grep=^Request: {re.escape(req)}$', '-1']).stdout.strip()
        return bool(sq) and _landed(ports, repo, sq, tiers)

    by_id = {}
    for tr in _worktrees(ports, t.repo):
        w = tr.get("worktree", "")
        by_id[Path(w).name] = tr; by_id[w] = tr
    for n, r in team["lanes"].items():
        if only_lane and n != only_lane:
            continue
        swt = Lanes.lane_wt(session, t, n, r)
        f = Lanes.lane_ledger_dir(session, t, n, r) / ".ledger-closed"
        if not ports.files.exists(f):
            continue
        keep = []
        for line in ports.files.read_text(f).splitlines():
            parts = [x.strip() for x in line.split("·")]
            if len(parts) != 3:
                continue
            req, wts = parts[0], [w for w in parts[1].split(",") if w and w != "-"]
            branches = [_request_branch(w) for w in wts]
            wuji = bool(branches) and all(b.startswith("req/") for b in branches)
            if not done(swt, req, branches, wuji):
                keep.append(line); continue
            left = False
            why = f"{n} request {req} {'published' if wuji else 'accepted'}"
            for w, b in zip(wts, branches):
                if b.startswith("req/"):
                    continue
                tr = by_id.get(w) or by_id.get(w if w.startswith("agent-") else f"agent-{w}")
                if not tr:
                    continue
                path = tr.get("worktree", "")
                if str(ports.files.resolve(Path(path))) == str(ports.files.resolve(swt)) or _someone_inside(ports, Path(path)):
                    left = True; continue
                removed += _remove_wt(session, t, path, why, dry_run, drop_branch=True,
                                      branch=str(tr.get("branch", "")).removeprefix("refs/heads/"))
            # A legacy row's branches go too, here and on GitHub, even where the worktree is already gone. A ccwuji
            # folder, its worktree entry and its req/ branch stay for the landing tool: only its GitHub backup copy
            # goes, and only once v55_req_finished says it is finished
            # (WB1, Bob 2026-10-28: superseded leads' branches were left behind on both sides).
            removed += drop_request_branches(session, t, wts, why, dry_run)
            if left or dry_run:
                keep.append(line)
        if not dry_run:
            ports.files.write_text(f, ''.join((x + '\n' for x in keep)))
    return removed
