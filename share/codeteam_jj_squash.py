"""squash: squash a zone's changes since its origin into one new commit with ccwuji, for codeteam_jj.squash."""

from dan.model.history import Refusal

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def squash(repo, zone_folder, origin, zone, message, *, run=None, lock=None) -> host.Squash:
    """Squash the zone's changes since origin into one new commit (SPEC v5.5 §7.1), under zit_lock(repo, zone, lock=lock).

    `ccwuji squash` makes the squash from the zone's configured origin and leaves the zone where it is; zone_folder and
    origin are used only when it refuses with a conflict only on receipt files, which is settled on the zone as origin
    holds them and the squash made again (codeteam_jj_ccwuji_squash_settled); a zone paused only on receipt files is
    settled through `ccwuji resolve` and the squash made again. The zone's S-2 record and its commit
    record (codeteam_jj_record_commit) are written from ccwuji's answer, and ccwuji's refusal (with a failed settle step
    named after it), or its answer that the zone has nothing to squash, raises JjError with neither record written."""
    if not origin:
        raise ValueError("an origin revision is required")
    if not zone:
        raise ValueError("a zone name is required")
    if not message:
        raise ValueError("a squash message is required")
    with host.zit_lock(repo, zone, lock=lock):
        # ccwuji names a zone without the "zone/" its branch carries. The message is one argv item, so a text starting
        # with "-" is never read as a flag.
        answer = host._ccwuji_squash_settled(repo, zone_folder, origin,
                                             ["squash", zone.removeprefix("zone/"), f"--message={message}"], run=run)
        if answer["outcome"] == Refusal.NOTHING_TO_SQUASH:
            # ccwuji squashes from the zone's configured origin, so the origin argument is not named here.
            raise host.JjError(f"zone {zone} has nothing to squash since its origin")
        host._zone_file(repo, host.SQUASH_PREFIX, zone).write_text(answer["change_id"] + "\n")
        host._record_commit(repo, zone, answer["change_id"], answer["commit"])
    # A conflicted ccwuji squash is refused and moves no ref (one only on receipt files is settled first), so a zone
    # branch never holds a conflict and neither does its squash.
    return host.Squash(answer["change_id"], answer["commit"], False)
