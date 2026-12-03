from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def cmd_squash_withdraw(team, a):
    """Take the zone's squash out of review (jj_withdraw), retiring its change ID while its work stays on the zone,
    keeping the squash's last commit as refs/archive/squash/<change ID>, recording the withdrawal with its reason,
    closing its review and carrying its fixes entry to the zone's next squash; tells Kong, and Nagatha when it was
    approved. Exit 0 done, 1 a jj or library refusal (a divergent squash among them), or the squash's commit could
    not be kept (then nothing is withdrawn), 2 a blank --reason or the zone's work conflicted, 3 the zone's ZIT lock
    held or folders open on its work (join them first), 5 no squash out or it waits on integration for its
    verdict."""
    host.require_v55("squash-withdraw", team)
    if not a.reason.strip():
        host.die(f"squash-withdraw {a.zone}: --reason must give the reason", host.CONFLICT)
    folder = host.existing_zone_folder(team, "squash-withdraw", a.zone)
    cfg = host.jj_config(team)
    origin = team.m.get("base", "main")
    change_id, made, approved, folders = _withdraw_under_zit_lock(team, a, folder, origin, cfg)
    if folders is not None:
        host.die(f"squash-withdraw {a.zone} refused: folders open on its work: {', '.join(folders)}; join them, then "
                 "withdraw again once zit has passed", host.GATE)
    team.notify(team.c("kong", team.m.get("guard", "Kong")), "NOTE",
                f"{change_id} (zone {a.zone}) withdrawn at {made.commit_id}: {a.reason}. Its review is closed; the "
                "zone's next squash is a new change")
    if approved is not None:
        team.notify(team.c("nagatha", "Nagatha"), "NOTE",
                    f"{change_id} (zone {a.zone}) withdrawn: {a.reason}. It was approved at {approved}; it is not landed")
    print(f"withdrew {change_id} {made.commit_id}{' conflicted' if made.conflicted else ''}; "
          f"kept as refs/archive/squash/{change_id}")
    if made.conflicted:
        host.die(f"squash-withdraw {a.zone}: the zone's work is conflicted: a lead resolves it, and zit runs again "
                 "before the next squash", host.CONFLICT)


def _withdraw_under_zit_lock(team, a, folder, origin, cfg):
    """Under the zone's ZIT lock, taken without waiting, so squash commands on the zone stay apart; never under the
    landing lock, so a withdraw never waits for a landing (SPEC v5.5 §8 step 1). A squash already on integration is
    refused from a plain read of the landing record (waiting_landing, §7 step 6); a withdraw after G6's read drops the
    approval (drop_squash_review, under the approvals lock) and G8's second read takes the member out of its batch.
    Then: archive the squash's commit, withdraw it, record, close its review and carry its fixes entry to the zone's
    next squash (drop_fixes) instead of dropping it, since its work stays on the zone.
    Returns its change ID, jj_withdraw's Squash, the commit the zone's approval named before (or None) and the open
    folders (None when none; with folders open, nothing is withdrawn and the Squash and the approved commit are
    None)."""
    key = f"zone/{a.zone}"
    with host.jj_failures(f"squash-withdraw {a.zone}"), host.ExitStack() as held:
        try:
            held.enter_context(host.codeteam_jj.zit_lock(team.repo, key, lock=host.try_exclusive))
        except BlockingIOError:
            host.die(f"squash-withdraw {a.zone}: {key} holds its ZIT lock (zone tests, a join or a squash running); "
                     "withdraw again later", host.GATE)
        change_id = host.codeteam_jj.squash_out(team.repo, folder, origin, key, config=cfg)
        if change_id is None:
            host.die(f"squash-withdraw {a.zone}: {key} has no squash out: none is recorded, or it is gone or published "
                     "(a published squash is never withdrawn)")
        if change_id in host.waiting_landing(team):
            host.die(f"squash-withdraw {a.zone}: {change_id} is on integration waiting for its verdict: land-verdict "
                     f"{change_id} pass|fail first")
        ref = f"refs/archive/squash/{change_id}"

        def keep(commit):
            # Not a ref jj imports, so the archived commit (the squash's pre-withdraw commit, which jj hides once its
            # change ID is retired) stays reachable and jj util gc keeps it. Written before any jj write: a failure
            # here leaves the squash out and its review standing for a rerun.
            r = host.git(team.repo, "update-ref", ref, commit, check=False)
            if r.returncode != 0:
                host.die(f"squash-withdraw {a.zone}: could not keep {commit} as {ref}: {r.stderr.strip()}; nothing is "
                         f"withdrawn: {change_id} is still out and its review stands; withdraw again", 1)

        # The ZIT lock is held here and its flock is not re-entrant, so jj_withdraw is told not to take it again.
        # FoldersOpen is caught inside jj_failures, which would turn it into exit 1, and reported once the ZIT lock
        # is released.
        try:
            made = host.jj_withdraw(team.repo, folder, origin, key, config=cfg, lock=lambda path: host.nullcontext(),
                                    keep=keep)
        except host.codeteam_jj.FoldersOpen as e:
            return change_id, None, None, e.folders
        # Read before the review is dropped below; made.commit_id is the squash's commit, which keep was given, for an
        # old-form approval.
        approved = host.approved_commit(team, a.zone, made.commit_id)
        host.save_withdrawal(team, {"change_id": change_id, "commit_id": made.commit_id, "zone": a.zone,
                                    "reason": a.reason, "time": host.now(), "ref": ref, "approved": approved})
        host.drop_squash_review(team, a.zone, made.commit_id, change_id)
        # Caught here: jj_failures would turn a ValueError into exit 1, saying the withdraw that happened failed.
        try:
            host.drop_fixes(team, change_id, a.zone)
        except (OSError, ValueError) as e:
            print(f"squash-withdraw {a.zone}: {change_id} withdrawn, but its fixes entry was not carried to the zone's next squash: {e}",
                  file=host.sys.stderr)
        return change_id, made, approved, None
