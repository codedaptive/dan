from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def cmd_branch_audit(t: Team, args):
    """Branches that Bob's rule (2026-10-23) does not allow, here and on GitHub. The rule:
    GitHub mirrors the machine (under [land] v55 as refs/backup/<branch>, see branch_leftovers),
    and when work is idle the only branches are stable/1.0.x, develop/1.1.x, exchange,
    integration, one lane/<lane> per lane (and, under [land] v55, one zone/<zone> per lane
    plus zone/orc), the pins other teams check out (pin/*), and work in progress. Work in
    progress here means a branch that a worktree has checked out, or a name matching the
    manifest's `branch_allow` globs; under [land] v55 a non-lab team's integration and landing
    branches are allowed too, and a wo/* branch is work in progress until its work order is finished by its
    retired record (<wo>.retired.json; not one given up: no "joined" key, removed_by abandoned or folder-remove) or
    by its name in a published row's wos (land/v55-published.jsonl), unless a live record, a held mark or an
    unreadable landed or retired record says otherwise (v55_wo_finished), checked out or not; a
    req/<zone>/rwt-<request> branch is work in progress until its request is named in the wos of a published row
    of its zone and has neither a live record nor a folder wo/<zone>/<request> (v55_req_finished).
    Lists, never deletes; exits 1 for cleanup and 2 if git cannot read the branch inventory.
    Under v55, main and candidate are never reported as unmirrored. Differing zone backups
    and other ancestral backups are behind, not cleanup. Finished request backups are not
    cleanup either; those published within the past hour are listed as sweep due."""
    team = host.load_team(t)
    try:
        (extra_local, extra_remote, unmirrored, nlocal, nremote, nallowed, backup_behind,
         sweep_due) = host.branch_leftovers(t, team)
    except RuntimeError as error:
        print(f"branch-audit: {error}", file=host.sys.stderr)
        return 2
    print(f"branches: {nlocal} here, {nremote} on GitHub; allowed by the rule: {nallowed} here")
    for title, items in (("here, not allowed", extra_local), ("on GitHub, not allowed", extra_remote),
                         ("allowed but GitHub differs (or lacks it)", unmirrored),
                         ("backup behind, next push due", backup_behind), ("sweep due", sweep_due)):
        if items:
            print(f"{title}: {len(items)}")
            for b in items[:60]:
                print(f"  {b}")
            if len(items) > 60:
                print(f"  ... and {len(items) - 60} more")
    if extra_local or extra_remote or unmirrored:
        return 1
    if backup_behind:
        print("clean: only the allowed branches; GitHub's backups catch up at the next push")
    elif sweep_due:
        print("clean: only the allowed branches; the next sweep deletes GitHub's backups of published requests")
    else:
        print("clean: only the allowed branches, and GitHub matches")
    return 0
