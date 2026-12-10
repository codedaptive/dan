from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def sweep_closed_requests(t, team, dry_run, only_lane, tiers) -> int:
    """A closed request that is done: the GitHub backups of its finished ccwuji branches go, and every legacy worktree
    its ledger row recorded goes too (unless it is the lane's own or someone is inside it), with its branch. These
    are the failed attempts, superseded leads and gauntlet losers, which will never be accepted. A ccwuji folder
    (its branch is req/<zone>/rwt-<name>) and its worktree entry are never removed here, in any row, because only
    the landing tool removes a request folder (SPEC v5.5 §5 step 4). A row whose worktrees are all ccwuji folders is
    done when v55_req_finished says each folder's branch is finished (ccwuji commits name their request in a
    `Wuji-Request: rwt-<name>` trailer); any other row is done when its squash (trailer Request: <name>) is accepted
    on the base, or on integration where one exists. A row that is not done stays in .ledger-closed."""
    repo = str(t.repo); removed = 0
    finished = None

    def done(swt, req, branches, wuji):
        nonlocal finished
        if wuji:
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
            branches = [host._request_branch(w) for w in wts]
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
                if str(host.Path(path).resolve()) == str(swt.resolve()) or host._someone_inside(host.Path(path)):
                    left = True; continue
                removed += host._remove_wt(t, path, why, dry_run, drop_branch=True,
                                      branch=str(tr.get("branch", "")).removeprefix("refs/heads/"))
            # A legacy row's branches go too, here and on GitHub, even where the worktree is already gone. A ccwuji
            # folder, its worktree entry and its req/ branch stay for the landing tool: only its GitHub backup copy
            # goes, and only once v55_req_finished says it is finished
            # (WB1, Bob 2026-10-28: superseded leads' branches were left behind on both sides).
            removed += host.drop_request_branches(t, wts, why, dry_run)
            if left or dry_run:
                keep.append(line)
        if not dry_run:
            f.write_text("".join(x + "\n" for x in keep))
    return removed
