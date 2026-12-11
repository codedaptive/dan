from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def check_landing_approval(team: Team, change: str, change_id: str, zone: str, current: str) -> None:
    """The zone's squash out needs an approval at its current commit (approval_record, with current for an old-form
    record). An approval recorded with a fix (approve --with-fix) is held with exit 3, nothing written, while the
    squash is unchanged since the reviewed commit: the fix is not folded in yet, and the message names the fold
    (`fold <zone> --fix <fix_request>`), or, for a record with no fix_request, asks for the approval again. An
    approval at another commit keeps forward only: a current commit made before the approval (made_after_approval
    False) is refused with exit 3 as older than it, since Kong's newer approval replaced its own, and one whose order
    against it cannot be read (None) is refused with exit 3 as unreadable; either way nothing is saved.
    Otherwise the approval is re-recorded when kept_approval keeps it (the own patch the approved one's, SPEC v5.5 §7
    step 4, or only Kong's recorded fix since the commit the approval names), and refused with exit 3 otherwise,
    with Kong asked (a REQUEST to the guard) to review only the added part: show <change_id> --since-approval;
    nothing is saved. The re-record runs
    under the approvals lock, after reading the approval again there: one a send-back or withdraw dropped since the
    first read (it no longer names the approved commit) is refused with exit 3 and nothing is saved, so a sent-back
    squash is never saved as approved (SPEC v5.5 §9). change and change_id only name the squash in the printed
    lines."""
    record = host.approval_record(team, zone, current)
    if record is None:
        host.die(f"land-change {change}: no approval recorded")
    approved, reviewed, fix = record.get("commit_id"), record.get("reviewed"), record.get("fix")
    if (isinstance(reviewed, str) and isinstance(fix, str) and fix
            and host.codeteam_jj.unchanged_since(team.repo, current, reviewed)):
        request = record.get("fix_request")
        fold = (f"fold {zone} --fix {request}" if isinstance(request, str)
                else f"its fix request has no name recorded; approve {change} again with --with-fix")
        host.die(f"land-change {change}: held: the fix approved with it at {reviewed} is not folded in yet; {fold}, "
                 f"then land it again", host.GATE)
    if approved == current:
        return
    verdict = host.made_after_approval(team, record, current)
    if verdict is None:
        host.die(f"land-change {change}: the order of {current} and its approval at {approved} cannot be shown (a time "
                 f"is unreadable); it is not landed", host.GATE)
    if not verdict:
        host.die(f"land-change {change}: {current} is older than Kong's newer approval at {approved}, which replaced "
                 f"its approval; it is not landed", host.GATE)
    kept = host.kept_approval(team, zone, approved, current)
    if kept is None:
        team.notify(team.c("kong", team.m.get("guard", "Kong")), "REQUEST",
                    f"{change_id} of zone/{zone} changed since its approval at {approved}; review the added part: "
                    f"show {change_id} --since-approval")
        host.die(f"land-change {change}: changed since its approval at {approved}; Kong reviews it again", host.GATE)
    with host.approvals_lock(team):
        if (host.approval_record(team, zone, current) or {}).get("commit_id") != approved:
            host.die(f"land-change {change}: its approval at {approved} was dropped; Kong reviews it again", host.GATE)
        host.save_kept_approval(team, zone, change_id, current, kept, approved)
