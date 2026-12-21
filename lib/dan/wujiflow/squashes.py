"""Manage an outstanding squash under its zone lock."""
from dan.model.errors import JjError
from dan.model.history import SQUASH_COMMIT_PREFIX, SQUASH_PREFIX, Refusal, Squash

from .message import default_message


def squash(self, repo, zone_folder, origin, zone, message, *, lock=None, without=()) -> Squash:
    if not origin:
        raise ValueError("an origin revision is required")
    if not zone:
        raise ValueError("a zone name is required")
    if not message:
        raise ValueError("a squash message is required")
    with self.zit_lock(repo, zone, lock=lock):
        answer = self.squash_settled(repo, zone_folder, origin, zone.removeprefix("zone/"), message, without=without)
        if answer["outcome"] == Refusal.NOTHING_TO_SQUASH:
            raise JjError(f"zone {zone} has nothing to squash since its origin")
        self.record_commit(repo, zone, answer, record_change=True)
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


def rework(self, repo, zone_folder, origin, zone, *, lock=None, message=None, wait=True, without=()) -> Squash:
    if not origin:
        raise ValueError("an origin revision is required")
    if not zone:
        raise ValueError("a zone name is required")
    if message is not None and not message.strip():
        raise ValueError("a rework message must not be empty")
    name = zone.removeprefix("zone/")
    with self.zit_lock(repo, zone, lock=lock):
        current = self.git.ref_message(repo, f"refs/wuji/squash/{name}")
        if not current.strip():
            raise JjError(f"zone {zone} has no squash to rework")
        text = default_message(name, current) if message is None else message
        answer = self.squash_settled(repo, zone_folder, origin, name, text, wait=wait, without=without)
        if answer["outcome"] == Refusal.NOTHING_TO_SQUASH:
            error = JjError(f"zone {zone} has nothing to squash since its origin")
            error.answer = answer
            raise error
        self.record_commit(repo, zone, answer)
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
