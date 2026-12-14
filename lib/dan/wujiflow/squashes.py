"""Manage an outstanding squash under its zone lock."""
from dan.model.errors import JjError
from dan.model.history import SQUASH_COMMIT_PREFIX, SQUASH_PREFIX, Refusal, Squash

from .message import default_message


def squash(self, repo, zone_folder, origin, zone, message, *, lock=None) -> Squash:
    """Squash the zone's changes since origin into one new commit (SPEC v5.5 §7.1), under zit_lock(repo, zone, lock=lock).

    `ccwuji squash` makes the squash from the zone's configured origin and leaves the zone where it is; zone_folder and
    origin are used only when it refuses with a conflict only on receipt files, which is settled on the zone as origin
    holds them and the squash made again (squash_settled); a zone paused only on receipt files is
    settled through `ccwuji resolve` and the squash made again. The zone's S-2 record and its commit
    record (record_commit) are written from ccwuji's answer, and ccwuji's refusal (with a failed settle step
    named after it), or its answer that the zone has nothing to squash, raises JjError with neither record written."""
    if not origin:
        raise ValueError("an origin revision is required")
    if not zone:
        raise ValueError("a zone name is required")
    if not message:
        raise ValueError("a squash message is required")
    with self.zit_lock(repo, zone, lock=lock):
        # ccwuji names a zone without the "zone/" its branch carries. The message is one argv item, so a text starting
        # with "-" is never read as a flag.
        answer = self.squash_settled(repo, zone_folder, origin, zone.removeprefix("zone/"), message)
        if answer["outcome"] == Refusal.NOTHING_TO_SQUASH:
            # ccwuji squashes from the zone's configured origin, so the origin argument is not named here.
            raise JjError(f"zone {zone} has nothing to squash since its origin")
        self.record_commit(repo, zone, answer, record_change=True)
    # A conflicted ccwuji squash is refused and moves no ref (one only on receipt files is settled first), so a zone
    # branch never holds a conflict and neither does its squash.
    return Squash(answer["change_id"], answer["commit"], False)


def fold_fix(self, repo, zone, request, *, message=None, lock=None) -> tuple[Squash, dict | None]:
    """Fold the fix request's commits into the zone's squash with `ccwuji squash <zone> --fix <request>` (actor
    codeteam-land, in repo), with `--message=<message>` when a message is given, under the zone's ZIT lock, and return
    (Squash, zone_move): the squash keeps its change ID and gets a new commit, and zone_move is ccwuji's answer of how
    the zone moved, or None.

    A zone paused only on receipt files is settled through `ccwuji resolve` and the fold made again, as squash and
    rework settle it (squash_settled; SPEC v5.5 §11, "A conflict only on receipt files"). With no zone folder
    here, a receipt conflict that leaves nothing paused raises as ccwuji refused it.

    The zone's S-2 record and commit record are written from ccwuji's answer, as squash writes them. A ccwuji refusal
    raises JjError with ccwuji's answer on `answer` (Wuji, squash_settled) and writes neither
    record."""
    with self.zit_lock(repo, zone, lock=lock):
        # ccwuji names a zone without the "zone/" its branch carries; the message is one argv item, so a text starting
        # with "-" is never read as a flag.
        answer = self.squash_settled(repo, None, None, zone.removeprefix("zone/"), message, fix=request)
        self.record_commit(repo, zone, answer, record_change=True)
    # A conflicted ccwuji join moves no ref, so a zone branch never holds a conflict and neither does its squash.
    return Squash(answer["change_id"], answer["commit"], False), answer.get("zone_move")


def rework(self, repo, zone_folder, origin, zone, *, lock=None, message=None, wait=True) -> Squash:
    """Remake the zone's squash from the zone's tip (SPEC v5.5 §7.4, settled S-2); raises ValueError for an empty or
    blank message.

    Under zit_lock(repo, zone, lock=lock), `ccwuji squash <z> [--message=<text>]` in repo (z is zone without its
    "zone/") remakes the squash at refs/wuji/squash/<z> from the zone's tip (same change ID, new commit when the zone
    or text changed); text is message, or with message None the caller's text of the current squash's message (without
    a last paragraph made wholly of Wuji-<Key> trailers, and the request lines before it). With message None and a
    caller's text that is empty or only ccwuji's default subject "<z>: <n> requests", no --message is passed, so ccwuji
    writes its own subject and request lines from the tip. zone_folder and origin are used only when it refuses with a
    conflict only on receipt files, which is settled on the zone as origin holds them and the squash made again
    (squash_settled), as is a zone paused only on receipt files, through `ccwuji resolve`; a zone
    with no squash out raises JjError, ccwuji's answer that the zone has nothing to squash raises JjError with that
    answer on its `answer`, and ccwuji's refusal (with a failed settle step named after it) raises JjError. wait is
    passed to every ccwuji call but `ccwuji resolve` (Wuji: whether a refusal on a held Wuji lock is waited
    out).

    The returned squash is written to the zone's commit record, under the lock; the S-2 record is never rewritten,
    because the loop reads its mtime as the time the squash was last touched."""
    if not origin:
        raise ValueError("an origin revision is required")
    if not zone:
        raise ValueError("a zone name is required")
    # The squash keeps the caller's text, so an empty or blank message is refused.
    if message is not None and not message.strip():
        raise ValueError("a rework message must not be empty")
    # ccwuji names a zone without the "zone/" its branch carries.
    name = zone.removeprefix("zone/")
    with self.zit_lock(repo, zone, lock=lock):
        # A missing ref lists nothing.
        current = self.git.ref_message(repo, f"refs/wuji/squash/{name}")
        if not current.strip():
            raise JjError(f"zone {zone} has no squash to rework")
        text = default_message(name, current) if message is None else message
        answer = self.squash_settled(repo, zone_folder, origin, name, text, wait=wait)
        if answer["outcome"] == Refusal.NOTHING_TO_SQUASH:
            # ccwuji answers ok with no change_id here; the answer rides on the error so a caller can tell this from a
            # refusal.
            error = JjError(f"zone {zone} has nothing to squash since its origin")
            error.answer = answer
            raise error
        self.record_commit(repo, zone, answer)
    # A conflicted ccwuji squash is refused and moves no ref (one only on receipt files is settled first), so a zone
    # branch never holds a conflict and neither does its squash.
    return Squash(answer["change_id"], answer["commit"], False)


def withdraw(self, repo, zone_folder, origin, zone, *, lock=None, keep=None) -> Squash:
    """Withdraw the zone's squash under zit_lock(repo, zone, lock=lock): the squash is the commit at
    refs/wuji/squash/<name>, where <name> is the zone without its zone/ prefix; with no such ref it raises JjError
    before `keep` and any write. `keep` (when given) runs once with that commit before any write, and an error it
    raises propagates with nothing written and the squash left in place. `ccwuji withdraw` then deletes the ref and
    moves no other; once it succeeds the S-2 record and the commit record are cleared. zone_folder and origin are not
    used, and the returned Squash (ccwuji's change ID, the withdrawn commit) is never conflicted."""
    if not origin:
        raise ValueError("an origin revision is required")
    if not zone:
        raise ValueError("a zone name is required")
    # ccwuji names a zone without the "zone/" its branch carries.
    name = zone.removeprefix("zone/")
    with self.zit_lock(repo, zone, lock=lock):
        try:
            commit = self.git.revision(repo, f"refs/wuji/squash/{name}")
        except JjError as error:
            raise JjError(f"zone {zone} has no squash to withdraw") from error
        if keep is not None:
            keep(commit)
        answer = self.wuji.withdraw(repo, name)
        for prefix in (SQUASH_PREFIX, SQUASH_COMMIT_PREFIX):
            self.files.remove(self.zone_file(repo, prefix, zone), missing_ok=True)
    return Squash(answer["change_id"], commit, False)
