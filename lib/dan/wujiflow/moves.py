"""Classify each after-publish result and preserve held-back requests during re-squash."""
import contextlib
import re
from collections import Counter

from dan.model.errors import JjError
from dan.model.history import ZIT_LOCK_PREFIX, Refusal, ZoneMove
from dan.model.request_trailer import request_values
from dan.model.wuji import lock_held

from .message import default_message, request_lines

# ccwuji's lines for a zone it left in place, paused in its zone folder at the tip or (no folder, or one not at the
# tip) not; one line per conflicted file follows either, up to the next line starting _ENDS.
_CONFLICTED = (
    re.compile(r"^zone (?P<zone>\S+) left in place at \S+: replaying (?P<commit>\S+) onto origin conflicts in:$"),
    re.compile(r"^zone (?P<zone>\S+) left in place: its replay onto origin conflicted at (?P<commit>\S+); paused in "),
)
_ENDS = ("zone ", "the zone folder ", "brought the zone folder ", "request ", "left ")


def move_zones(self, repo, origin, folders, *, approved=None, try_lock=None, published=None,
               closed=None) -> dict:
    """Move every zone's work and folder onto the published origin (SPEC v5.5 §9.2, §9.3); return each zone's ZoneMove.

    `ccwuji after-publish` takes the optional published zone ("zone/<z>") and --move for each other free zone.
    With published None or "", every free zone is a --move, except one whose squash origin already holds: that zone
    is left out of the call and is "refused", its error saying to name it as the published zone, unless ccwuji
    answers busy. If the published
    zone is locked, or published is None or "" and no zone is left to move, every other zone is "later" and ccwuji
    does not run. A zone
    ccwuji left in place is "conflicted" with the commit whose replay conflicts and its files, and a zone ccwuji found
    already paused in its folder is "conflicted" with no files; a zone whose folder ccwuji refused or failed is
    "failed". If reading the squash ref, its parent or whether origin holds it fails, the zone is "failed" with
    the read error and is not moved. A zone ccwuji's after-publish refused (exit 3, not busy, held-lock or a zone
    held by another op's join lock) and did not move is "refused", with ccwuji's text in its error; a zone ccwuji left
    out because another op holds its join lock is "later"; a zone answered moved with a squash out (the commit at
    refs/wuji/squash/<z>, when origin does not hold it) is re-squashed with rework, its squash "pending" without an approval, else
    "unchanged" or "changed" by `ccwuji rereview`, or "conflicted" with the old squash commit and the files ccwuji
    names, and None when ccwuji has nothing to squash; a zone answered current is re-squashed the same way only when
    its squash's parent is not origin's commit, so a squash made on origin's commit (its parent is origin's commit)
    keeps its approval, and one whose approval is for another commit gets only `ccwuji rereview` of the approved
    commit against it. Every ccwuji call here is made with wait False, so codeteam never waits on a lock under these
    locks (ccwuji itself waits about 10 s on its op-log lock before refusing): when after-publish answers busy or is
    refused because another op holds one of Wuji's locks, every zone except those with read errors is "later", and
    such a rereview leaves its zone "later", for the next pass to answer; a busy or held-lock refused rework squash
    is "failed" like any rework error.
    after-publish failing because a request folder it walked has vanished is called again once at once, and a second
    such failure leaves each zone in the call "failed" with ccwuji's error, which names the folder.

    closed is not used: `ccwuji after-publish` takes no folder argument."""
    if not origin:
        raise ValueError("an origin revision is required")
    if not all(folders):
        raise ValueError("a zone name is required")
    moves = dict.fromkeys(folders, ZoneMove("later", {}, None, None, None))
    with contextlib.ExitStack() as stack:
        def free(zone):
            return stack.enter_context((try_lock or self.try_exclusive)(
                self.zone_file(repo, ZIT_LOCK_PREFIX, zone, ".lock")))

        if published and not free(published):
            return moves
        outs = {key: _squash_out(self, repo, origin, key) for key in folders if key != published and free(key)}
        failed = {key: out for key, out in outs.items() if isinstance(out, ZoneMove)}
        moves |= failed
        outs = {key: out for key, out in outs.items() if key not in failed}
        landed = {key: out[0] for key, out in outs.items() if out and out[1] is None}
        refused = {key: ZoneMove("refused", {}, None, None,
                                 f"zone {_bare(key)}'s squash {commit} is on origin: name it as the published zone")
                   for key, commit in landed.items()}
        outs = {key: out for key, out in outs.items() if key not in landed}
        if not published and not outs:
            return moves | refused
        called = [key for key in folders if key == published or key in outs]
        try:
            answer, error = _after_publish(self, repo, published, outs)
        except JjError as failure:
            return {**moves, **refused, **dict.fromkeys(called, ZoneMove("failed", {}, None, None, str(failure)))}
        if error is not None and _ccwuji_busy(error):
            return moves
        moves |= refused
        stopped = {self.files.resolve(path)
                   for path in (*answer.get("folders_refused", ()), *answer.get("folders_failed", ()))}
        conflicts = _conflicts(answer.get("lines", ()))
        for key in called:
            move = _zone_move(self, repo, origin, key, folders[key], answer, error, conflicts, outs.get(key),
                              (approved or {}).get(key))
            moves[key] = _folder_stopped(move, error) if self.files.resolve(folders[key]) in stopped else move
    return moves


def _folder_stopped(move, error):
    # The zone itself may have moved and been re-squashed; its folder did not follow.
    if str(error) in (move.error or ""):
        return move
    return ZoneMove("failed", move.conflicts, move.squash, move.squash_commit,
                         "; ".join(filter(None, (str(error), move.error))))


def _bare(key):
    # ccwuji names a zone without the "zone/" its branch carries.
    return key.removeprefix("zone/")


def _squash_out(self, repo, origin, key):
    ref = f"refs/wuji/squash/{_bare(key)}"
    try:
        commit = self.git.refs(repo, (ref,)).get(ref)
    except JjError as error:
        return ZoneMove("failed", {}, None, None, f"zone {_bare(key)}: reading squash {ref}: {error}")
    if commit is None:
        return None
    try:
        if not self.git.ahead(repo, origin, commit):
            return commit, None
    except JjError as error:
        return ZoneMove("failed", {}, None, None,
                        f"zone {_bare(key)}: reading whether origin holds squash {commit}: {error}")
    try:
        parent, base = self.git.parent_and_base(repo, commit, origin)
    except JjError as error:
        return ZoneMove("failed", {}, None, None,
                        f"zone {_bare(key)}: reading the parent of squash {commit}: {error}")
    return commit, parent != base


def _after_publish(self, repo, published, movers):
    zones = tuple(map(_bare, movers))
    for last in (False, True):
        try:
            return self.wuji.after_publish(repo, _bare(published) if published else None, zones), None
        except JjError as error:
            if error.answer is None:
                raise
            if last or not _vanished(error.answer):
                return error.answer, error


def _vanished(answer):
    # wuji's read of the zones failed on a request folder removed mid-walk, before anything ran: on the next call the
    # removal has usually finished, and wuji skips a worktree whose folder no longer exists.
    return answer.get("outcome") == Refusal.FAILED and any(
        line.startswith("git could not find the git dir of ") for line in answer.get("lines", ()))


def _ccwuji_busy(error):
    # A busy answer (exit 4) or a held-lock refusal (_lock_held) ran nothing: nothing changed, so the next pass may try
    # again.
    return isinstance(error.answer, dict) and (error.answer.get("outcome") == Refusal.BUSY
                                               or lock_held(error.answer) is not None)


def _conflicts(lines):
    # bare zone -> {commit: conflicted files}, from ccwuji's after-publish lines.
    found, files = {}, None
    for line in lines:
        head = next(filter(None, (form.match(line) for form in _CONFLICTED)), None)
        if head:
            files = []
            found[head["zone"]] = (head["commit"], files)
        elif line.startswith(_ENDS):
            files = None
        elif files is not None:
            files.append(line)
    return {zone: {commit: tuple(paths)} for zone, (commit, paths) in found.items()}


def _zone_move(self, repo, origin, key, folder, answer, error, conflicts, out, approved):
    bare = _bare(key)
    if bare in answer.get("conflicted", ()) or bare in (item["zone"] for item in answer.get("paused", ())):
        # ccwuji leaves a conflicted zone where it was, so its squash stays as it is. When the zone's folder is at the
        # tip ccwuji pauses the zone there; its squash, rework or fold settles a pause only on receipt files through
        # `ccwuji resolve` (squash_settled). With no pause, the squash settles receipts on the zone.
        # A zone ccwuji found already paused is not in "conflicted" and has no file lines: its files are in its
        # folder's `ccwuji status`, and it is left out of the move until resolved.
        return ZoneMove("conflicted", conflicts.get(bare, {}), None, None, None)
    if bare in answer.get("held", ()):
        # ccwuji left the zone out because another op holds its join lock: it moves at the next pass.
        return ZoneMove("later", {}, None, None, None)
    if bare not in (*answer.get("moved", ()), *answer.get("current", ())):
        # ccwuji's Refused (exit 3) is a refused squash-of or an unrelated history (a held zone is answered above): not
        # a failure.
        status = "refused" if error and answer.get("exit") == 3 else "failed"
        return ZoneMove(status, {}, None, None, "; ".join(
            filter(None, (f"ccwuji after-publish did not move zone {bare}", error and str(error)))))
    if out is None:
        return ZoneMove("moved", {}, None, None, None)
    if bare in answer.get("moved", ()) or out[1]:
        return _resquash(self, repo, origin, key, folder, out[0], approved)
    # Answered current: a squash whose approval is for another commit (a rereview left busy on an earlier pass) gets only
    # the rereview, never a second re-squash.
    if approved is None or approved == out[0]:
        return ZoneMove("moved", {}, None, None, None)
    return _rereview(self, repo, approved, out[0])


def _resquash(self, repo, origin, key, folder, out, approved):
    bare = _bare(key)
    try:
        message = self.git.ref_message(repo, f"refs/wuji/squash/{bare}")
        without = _held_back(self, repo, origin, key, out, message=message)
    except JjError as refusal:
        return ZoneMove("moved", {}, "pending", out, str(refusal))
    try:
        answer = self.wuji.squash(repo, bare, default_message(bare, message), without=without, wait=False)
    except JjError as error:
        outcome = (error.answer or {}).get("outcome")
        if outcome == Refusal.CONFLICT:
            return ZoneMove("moved", {out: tuple(error.answer.get("files", ()))}, "conflicted", out, None)
        if outcome == Refusal.NOTHING_TO_SQUASH:
            # The moved zone holds nothing beyond origin, so there is no squash to remake.
            return ZoneMove("moved", {}, None, None, None)
        return ZoneMove("failed", {}, None, None, str(error))
    if answer.get("outcome") == "nothing-to-squash":
        return ZoneMove("moved", {}, None, None, None)
    self.record_commit(repo, key, answer)
    if approved is None:
        return ZoneMove("moved", {}, "pending", answer["commit"], None)
    return _rereview(self, repo, approved, answer["commit"])


def _rereview(self, repo, approved, commit):
    # The same patch means the approval stands for the squash at commit. Busy leaves the zone "later": the next pass
    # finds it current with this squash out and reruns only this rereview.
    try:
        same = self.wuji.rereview(repo, approved, commit, wait=False)["same_patch"]
    except JjError as error:
        if _ccwuji_busy(error):
            return ZoneMove("later", {}, None, None, None)
        return ZoneMove("failed", {}, None, None, str(error))
    return ZoneMove("moved", {}, "unchanged" if same else "changed", commit, None)


def _request_values(self, repo, revisions):
    return [request_values(field) for field in self.git.request_trailers(repo, revisions)]


def _request_counts(commits):
    counts = Counter()
    for names in commits:
        counts.update(names or [None])
    return counts


def _held_back(self, repo, origin, key, squash, *, message) -> tuple[str, ...]:
    try:
        lines = request_lines(message)
        if not lines:
            raise JjError(f"squash {squash} has no readable request lines")
        carried = {line[2:].partition(": ")[0] for line in lines}
        source = self.git.trailer(repo, squash, "Wuji-Squash-Of")
        if not source:
            raise JjError(f"squash {squash} has no Wuji-Squash-Of for {', '.join(sorted(carried))}")
        original = _request_counts(_request_values(self, repo, f"{squash}^1..{source}"))
        commits = _request_values(self, repo, f"{origin}..refs/heads/{key}")
        zone = _request_counts(commits)
    except (JjError, OSError, UnicodeError) as error:
        raise JjError(f"{key}: cannot identify requests: {' '.join(str(error).splitlines())}") from error
    if zone[None] > original[None]:
        raise JjError(f"{key}: {zone[None] - original[None]} zone commits since the squash have no Wuji-Request")
    mixed = sorted({name for names in commits if carried & set(names) and set(names) - carried for name in names})
    if mixed:
        raise JjError(f"{key}: a zone commit holds carried and held-back requests: {', '.join(mixed)}")
    for name in carried:
        if not original[name] or zone[name] != original[name]:
            raise JjError(f"{key}: request {name} has {original[name]} source commits and {zone[name]} zone commits")
    return tuple(sorted(zone.keys() - carried - {None}))
