from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def sweep_closed_requests(t, team, dry_run, only_lane, tiers) -> int:
    """A closed request that is done: every worktree its ledger row recorded goes, with its branch. These are the
    failed attempts, superseded leads and gauntlet losers, which will never be accepted. A row whose worktrees are
    all ccwuji folders is done when v55_req_finished says each folder's req/<zone>/rwt-<name> branch is finished
    (ccwuji commits name their request in a `Wuji-Request: rwt-<name>` trailer); any other row when its squash (trailer Request: <name>) is
    accepted on exchange. A row that is not done stays in .ledger-closed."""
    repo = str(t.repo); removed = 0
    finished = None

    def done(swt, req, wts):
        nonlocal finished
        branches = [host._request_branch(w) for w in wts]
        if branches and all(b.startswith("req/") for b in branches):
            finished = finished or host.v55_req_finished(t)
            return all(finished(b) for b in branches)
        sq = host.subprocess.run(["git", "-C", str(swt), "log", "--format=%H", f"--grep=^Request: {host.re.escape(req)}$", "-1"],
                                 capture_output=True, text=True).stdout.strip()
        return bool(sq) and host._landed(repo, sq, tiers)

    by_id = {}
    for tr in host._worktrees(t.repo):
        w = tr.get("worktree", "")
        by_id[host.Path(w).name] = tr; by_id[w] = tr
    for n, r in team["lanes"].items():
        if only_lane and n != only_lane:
            continue
        swt = host.lane_wt(t, n, r)
        f = host.lane_ledger_dir(t, n, r) / ".ledger-closed"
        if not f.exists():
            continue
        keep = []
        for line in f.read_text().splitlines():
            parts = [x.strip() for x in line.split("·")]
            if len(parts) != 3:
                continue
            req, wts = parts[0], [w for w in parts[1].split(",") if w and w != "-"]
            if not done(swt, req, wts):
                keep.append(line); continue
            left = False
            for w in wts:
                tr = by_id.get(w) or by_id.get(w if w.startswith("agent-") else f"agent-{w}")
                if not tr:
                    continue
                path = tr.get("worktree", "")
                if str(host.Path(path).resolve()) == str(swt.resolve()) or host._someone_inside(host.Path(path)):
                    left = True; continue
                removed += host._remove_wt(t, path, f"{n} request {req} accepted", dry_run, drop_branch=True,
                                      branch=str(tr.get("branch", "")).removeprefix("refs/heads/"))
            # Their branches go too, here and on GitHub, even where the worktree is already gone (a ccwuji req/ branch
            # stays: only its GitHub backup copy goes)
            # (WB1, Bob 2026-10-28: superseded leads' branches were left behind on both sides).
            removed += host.drop_request_branches(t, wts, f"{n} request {req} accepted", dry_run)
            if left or dry_run:
                keep.append(line)
        if not dry_run:
            f.write_text("".join(x + "\n" for x in keep))
    return removed
