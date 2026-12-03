from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def cmd_squash_withdraw(team, a):
    """Take the zone's squash out of review (jj_withdraw), retiring its change ID while its work stays on the zone,
    keeping the squash's last commit as refs/archive/squash/<change ID>, recording the withdrawal with its reason,
    closing its review and carrying its fixes entry to the zone's next squash; tells Kong, and Nagatha when it was
    approved. Exit 0 done, 1 a jj or library refusal (a divergent squash among them), the squash's commit could not
    be kept, or git could not tell whether that commit is on base (then nothing is withdrawn), or a step failed after
    the change ID was retired or while it could not be read whether it was (then the withdrawal stays recorded), 2 a
    blank --reason or the zone's work conflicted, 3 the zone's ZIT lock held or folders open on its work (join them
    first), 5 no squash out, it waits on integration for its verdict, or it was published to base while the withdraw
    waited for G8's approvals window."""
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
    _tell_withdrawn(team, a.zone, change_id, made.commit_id, a.reason, approved)
    print(f"withdrew {change_id} {made.commit_id}{' conflicted' if made.conflicted else ''}; "
          f"kept as refs/archive/squash/{change_id}")
    if made.conflicted:
        host.die(f"squash-withdraw {a.zone}: the zone's work is conflicted: a lead resolves it, and zit runs again "
                 "before the next squash", host.CONFLICT)


def _withdraw_under_zit_lock(team, a, folder, origin, cfg):
    """Under the zone's ZIT lock, taken without waiting, so squash commands on the zone stay apart. It takes no landing
    lock (SPEC v5.5 §8 step 1) and waits at most for G8's approvals window, from G8's second review read until base
    has moved. A squash already on integration is refused from a plain read of the landing record (waiting_landing,
    §7 step 6).
    jj_withdraw hands its keep the squash's commit before any write. keep, in one hold of the approvals lock, refuses
    (exit 5) a commit already on base (commit_on_base) or records the withdrawal, then releases the lock and archives
    the commit. No jj call runs under that lock, and G8 holds it from its second read until base has moved, so a
    withdraw recorded before that read takes the member out of its batch and one after it finds the squash on base.
    When anything escapes jj_withdraw once the record is saved, _settle_failed_withdraw reads the squash out again
    (outside the approvals lock): still out, the record is removed under the approvals lock and the failure stands;
    retired, the record stays, its review is closed, its fixes entry carried and Kong (and Nagatha when approved)
    told (exit 1); unreadable, the record, its review and its fixes entry stay and nobody is told (exit 1). After
    jj_withdraw returns: close its review (drop_squash_review, which takes the approvals lock itself; the flock is not
    re-entrant) and carry its fixes entry to the zone's next squash (drop_fixes) instead of dropping it, since its
    work stays on the zone.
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
        approved, saved = None, None

        def keep(commit):
            nonlocal approved, saved
            with host.approvals_lock(team):
                if host.commit_on_base(team, commit, f"squash-withdraw {a.zone}"):
                    host.die(f"squash-withdraw {a.zone}: {change_id} at {commit} is published to {origin}; a published "
                             "squash is never withdrawn")
                approved = host.approved_commit(team, a.zone, commit)
                host.save_withdrawal(team, {"change_id": change_id, "commit_id": commit, "zone": a.zone,
                                            "reason": a.reason, "time": host.now(), "ref": ref, "approved": approved})
                saved = commit
            # Not a ref jj imports, so the archived commit (the squash's pre-withdraw commit, which jj hides once its
            # change ID is retired) stays reachable and jj util gc keeps it. Written before any jj write: a failure
            # here finds the squash still out, so the record is removed and its review stands for a rerun.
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
        except BaseException as e:
            if saved is not None:
                _settle_failed_withdraw(team, a.zone, change_id, saved, a.reason, approved, e,
                                        lambda: host.codeteam_jj.squash_out(team.repo, folder, origin, key, config=cfg))
            raise
        host.drop_squash_review(team, a.zone, made.commit_id, change_id)
        # Caught here: jj_failures would turn a ValueError into exit 1, saying the withdraw that happened failed.
        try:
            host.drop_fixes(team, change_id, a.zone)
        except (OSError, ValueError) as e:
            print(f"squash-withdraw {a.zone}: {change_id} withdrawn, but its fixes entry was not carried to the zone's next squash: {e}",
                  file=host.sys.stderr)
        return change_id, made, approved, None


def _tell_withdrawn(team, zone, change_id, commit, reason, approved):
    """The NOTEs a withdraw sends (SPEC v5.5 §7 step 6): Kong with the change ID, zone, commit and reason, and Nagatha
    too when the squash was approved (approved names the approved commit)."""
    team.notify(team.c("kong", team.m.get("guard", "Kong")), "NOTE",
                f"{change_id} (zone {zone}) withdrawn at {commit}: {reason}. Its review is closed; the "
                "zone's next squash is a new change")
    if approved is not None:
        team.notify(team.c("nagatha", "Nagatha"), "NOTE",
                    f"{change_id} (zone {zone}) withdrawn: {reason}. It was approved at {approved}; it is not landed")


def _settle_failed_withdraw(team, zone, change_id, commit, reason, approved, error, read_squash_out):
    """After a failure escaping jj_withdraw once the withdrawal is recorded, with the ZIT lock still held. The squash
    still out: remove the record under the approvals lock and return, so the caller re-raises the failure. Its change
    ID retired: keep the record, close its review (drop_squash_review takes the approvals lock itself), carry its
    fixes entry to the zone's next squash (drop_fixes), tell Kong and Nagatha as a withdraw that succeeds does
    (_tell_withdrawn) and exit 1. Whether it is out cannot be read: keep the record, so G8 never publishes the change,
    leave its review and fixes entry, tell nobody, and exit 1; a rerun overwrites the record only while the squash is
    still out (a retired one answers exit 5)."""
    step = error.code if isinstance(error, SystemExit) else error
    try:
        out = read_squash_out()
    except Exception as read_error:
        host.die(f"squash-withdraw {zone}: {change_id} is recorded as withdrawn, but a later step failed: {step}; and "
                 f"whether its change ID is retired cannot be read: {read_error}; its review stands; read the zone's "
                 "squash out before withdrawing again", 1)
    if out == change_id:
        with host.approvals_lock(team):
            (team.dir / "withdrawn" / f"{change_id}.json").unlink(missing_ok=True)
        return
    host.drop_squash_review(team, zone, commit, change_id)
    try:
        host.drop_fixes(team, change_id, zone)
    except (OSError, ValueError) as e:
        print(f"squash-withdraw {zone}: {change_id} withdrawn, but its fixes entry was not carried to the zone's next "
              f"squash: {e}", file=host.sys.stderr)
    _tell_withdrawn(team, zone, change_id, commit, reason, approved)
    host.die(f"squash-withdraw {zone}: {change_id} is withdrawn (its change ID is retired) and recorded, but a later "
             f"step failed: {step}; its review is closed", 1)
