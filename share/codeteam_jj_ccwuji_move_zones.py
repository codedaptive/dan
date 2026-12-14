"""Move free zones and the published zone, if any, in one `ccwuji after-publish` call.

A zone's squash out is the commit at refs/wuji/squash/<z> when origin does not hold it, read before the ccwuji call.
after-publish leaves it on the old origin, so a zone answered moved with a squash out is re-squashed; a zone answered
current is re-squashed only when its squash's parent is not origin's commit, so a squash made on origin's commit keeps
its approval; a conflicted zone never is, nor a zone ccwuji found already paused in its folder, which it left out of
the move. Every ccwuji call here is made with wait False, so codeteam never waits on a
lock under the ZIT locks (ccwuji itself waits about 10 s on its op-log lock before refusing): a busy or held-lock
refused after-publish leaves every zone "later", a zone it left out because another op holds its join lock (`held`)
is "later" too, and such a rereview leaves its zone "later", for the next pass to answer. Any other after-publish
refusal (exit 3) leaves each zone it did not move "refused", its error carrying ccwuji's text; a zone left unmoved
by any other failure is "failed". after-publish failing on a request folder that vanished mid-walk is called again
once, at once. A zone answered current whose squash out has an approval for another
commit gets only `ccwuji rereview` of the approved commit against the squash."""

import contextlib
import re

from dan.model.history import Refusal

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf

# ccwuji's lines for a zone it left in place, paused in its zone folder at the tip or (no folder, or one not at the
# tip) not; one line per conflicted file follows either, up to the next line starting _ENDS.
_CONFLICTED = (
    re.compile(r"^zone (?P<zone>\S+) left in place at \S+: replaying (?P<commit>\S+) onto origin conflicts in:$"),
    re.compile(r"^zone (?P<zone>\S+) left in place: its replay onto origin conflicted at (?P<commit>\S+); paused in "),
)
_ENDS = ("zone ", "the zone folder ", "brought the zone folder ", "request ", "left ")


def _ccwuji_move_zones(repo, origin, folders, published, approved, *, run, try_lock) -> dict:
    moves = dict.fromkeys(folders, host.ZoneMove("later", {}, None, None, None))
    with contextlib.ExitStack() as stack:
        def free(zone):
            return stack.enter_context((try_lock or host._try_exclusive)(
                host._zone_file(repo, host.ZIT_LOCK_PREFIX, zone, ".lock")))

        if published and not free(published):
            return moves
        outs = {key: _squash_out(repo, origin, key, run=run) for key in folders if key != published and free(key)}
        if not published and not outs:
            return moves
        called = [key for key in folders if key == published or key in outs]
        try:
            answer, error = _after_publish(repo, published, outs, run=run)
        except host.JjError as failure:
            return {**moves, **dict.fromkeys(called, host.ZoneMove("failed", {}, None, None, str(failure)))}
        if error is not None and _ccwuji_busy(error):
            return moves
        stopped = {host.Path(path).resolve()
                   for path in (*answer.get("folders_refused", ()), *answer.get("folders_failed", ()))}
        conflicts = _conflicts(answer.get("lines", ()))
        for key in called:
            move = _zone_move(repo, origin, key, folders[key], answer, error, conflicts, outs.get(key),
                              (approved or {}).get(key), run=run)
            moves[key] = _folder_stopped(move, error) if host.Path(folders[key]).resolve() in stopped else move
    return moves


def _folder_stopped(move, error):
    # The zone itself may have moved and been re-squashed; its folder did not follow.
    if str(error) in (move.error or ""):
        return move
    return host.ZoneMove("failed", move.conflicts, move.squash, move.squash_commit,
                         "; ".join(filter(None, (str(error), move.error))))


def _bare(key):
    # ccwuji names a zone without the "zone/" its branch carries.
    return key.removeprefix("zone/")


def _squash_out(repo, origin, key, run):
    # (commit, stale) for the commit at ccwuji's squash ref when origin does not hold it, else None; rev-parse exits 1
    # for a missing ref.
    try:
        commit = host._git(["rev-parse", "--verify", "--quiet", f"refs/wuji/squash/{_bare(key)}^{{commit}}"],
                           repo, run=run).stdout.strip()
    except host.JjError:
        return None
    # rev-list answers exit 0 either way, where merge-base --is-ancestor's "no" is exit 1, which _git raises.
    if not host._git(["rev-list", "-n", "1", f"{origin}..{commit}"], repo, run=run).stdout.strip():
        return None
    return commit, _stale(repo, origin, commit, run=run)


def _stale(repo, origin, commit, run):
    # Whether the squash's parent is not origin's commit; one that cannot be read is not stale, so the zone is left alone.
    try:
        parent, base = host._git(["rev-parse", f"{commit}^", f"{origin}^{{commit}}"], repo, run=run).stdout.split()
    except host.JjError:
        return False
    return parent != base


def _after_publish(repo, published, movers, run):
    args = ["after-publish"]
    if published:
        args.append(_bare(published))
    for key in movers:
        args.extend(("--move", _bare(key)))
    for last in (False, True):
        try:
            return host.codeteam_ccwuji(args, repo, run=run, wait=False), None
        except host.JjError as error:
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
                                               or host._lock_held(error.answer) is not None)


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


def _zone_move(repo, origin, key, folder, answer, error, conflicts, out, approved, run):
    bare = _bare(key)
    if bare in answer.get("conflicted", ()) or bare in (item["zone"] for item in answer.get("paused", ())):
        # ccwuji leaves a conflicted zone where it was, so its squash stays as it is. When the zone's folder is at the
        # tip ccwuji pauses the zone there; its squash, rework or fold settles a pause only on receipt files through
        # `ccwuji resolve` (codeteam_jj_ccwuji_squash_settled). With no pause, the squash settles receipts on the zone.
        # A zone ccwuji found already paused is not in "conflicted" and has no file lines: its files are in its
        # folder's `ccwuji status`, and it is left out of the move until resolved.
        return host.ZoneMove("conflicted", conflicts.get(bare, {}), None, None, None)
    if bare in answer.get("held", ()):
        # ccwuji left the zone out because another op holds its join lock: it moves at the next pass.
        return host.ZoneMove("later", {}, None, None, None)
    if bare not in (*answer.get("moved", ()), *answer.get("current", ())):
        # ccwuji's Refused (exit 3) is a refused squash-of or an unrelated history (a held zone is answered above): not
        # a failure.
        status = "refused" if error and answer.get("exit") == 3 else "failed"
        return host.ZoneMove(status, {}, None, None, "; ".join(
            filter(None, (f"ccwuji after-publish did not move zone {bare}", error and str(error)))))
    if out is None:
        return host.ZoneMove("moved", {}, None, None, None)
    if bare in answer.get("moved", ()) or out[1]:
        return _resquash(repo, origin, key, folder, out[0], approved, run=run)
    # Answered current: a squash whose approval is for another commit (a rereview left busy on an earlier pass) gets only
    # the rereview, never a second re-squash.
    if approved is None or approved == out[0]:
        return host.ZoneMove("moved", {}, None, None, None)
    return _rereview(repo, approved, out[0], run=run)


def _resquash(repo, origin, key, folder, out, approved, run):
    bare = _bare(key)
    try:
        message = host._git(["for-each-ref", "--format=%(contents)", f"refs/wuji/squash/{bare}"],
                            repo, run=run).stdout
        without = host._held_back(repo, origin, key, out, run=run, message=message)
    except host.JjError as refusal:
        return host.ZoneMove("moved", {}, "pending", out, str(refusal))
    text = host._caller_text(message)
    argv = ["squash", bare]
    if text and not re.fullmatch(rf"{re.escape(bare)}: \d+ requests", text):
        argv.append(f"--message={text}")
    for request in without:
        argv.extend(["--without", request])
    try:
        answer = host.codeteam_ccwuji(argv, repo, run=run, wait=False)
    except host.JjError as error:
        outcome = (error.answer or {}).get("outcome")
        if outcome == Refusal.CONFLICT:
            return host.ZoneMove("moved", {out: tuple(error.answer.get("files", ()))}, "conflicted", out, None)
        if outcome == Refusal.NOTHING_TO_SQUASH:
            # The moved zone holds nothing beyond origin, so there is no squash to remake.
            return host.ZoneMove("moved", {}, None, None, None)
        return host.ZoneMove("failed", {}, None, None, str(error))
    if answer.get("outcome") == "nothing-to-squash":
        return host.ZoneMove("moved", {}, None, None, None)
    host._record_commit(repo, key, answer["change_id"], answer["commit"])
    if approved is None:
        return host.ZoneMove("moved", {}, "pending", answer["commit"], None)
    return _rereview(repo, approved, answer["commit"], run=run)


def _rereview(repo, approved, commit, run):
    # The same patch means the approval stands for the squash at commit. Busy leaves the zone "later": the next pass
    # finds it current with this squash out and reruns only this rereview.
    try:
        same = host.codeteam_ccwuji(["rereview", approved, commit], repo, run=run,
                                    wait=False)["same_patch"]
    except host.JjError as error:
        if _ccwuji_busy(error):
            return host.ZoneMove("later", {}, None, None, None)
        return host.ZoneMove("failed", {}, None, None, str(error))
    return host.ZoneMove("moved", {}, "unchanged" if same else "changed", commit, None)
