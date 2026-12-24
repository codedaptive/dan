"""Join and settle receipt-only conflicts in request and zone folders."""
from dataclasses import replace
from pathlib import Path

from dan.model.errors import GitError, JjError
from dan.model.history import JoinResult, Refusal
from dan.paths.argv import argv_batches
from dan.paths.landing import receipt_path
from dan.paths.old_stored_names import OLD_STORED
from dan.wujiflow.join_status import join_status


def settle_receipts(self, repo, folder, onto, *, actor=None):
    """Finish a ccwuji join or replay in folder paused only on ccjin receipt files (validation/jin/ and .jin/, at the
    repository top): per conflicted commit `ccwuji resolve` writes the files (files-written), each takes its version at
    onto (`git show <onto>:<file>` in repo) or is removed when onto has none, and `ccwuji resolve` again applies the
    commit or stops at the next conflicted one. True when it finished; False when a conflict in any other file, or an
    answer it does not know, leaves it paused for the lane (SPEC v5.5 §11, "A conflict only on receipt files").
    ccwuji only: it calls Wuji, passing actor to `ccwuji resolve`: a zone folder's resolve requires one
    (squash_settled passes OLD_STORED.made_by), and join's, in a request folder, passes none. No zone is assumed: join
    passes the zone's ref; other callers may pass the base."""
    for _ in range(60):
        try:
            answer = self.wuji.resolve(folder, zone=actor is not None)
        except JjError as error:
            answer = error.answer or {}
        outcome, files = answer.get("outcome"), list(answer.get("files") or [])
        if outcome == "still-marked":
            files = [str(path.relative_to(folder)) for top in ("validation/jin", ".jin")
                     for path in self.files.walk_files(Path(folder) / top)
                     if b"<<<<<<<" in self.files.read_bytes(path)]
        if outcome in ("files-written", "still-marked"):
            if not files or not all(receipt_path(f) for f in files):
                return False
            _take_onto(self, repo, folder, onto, files)
        elif outcome == "conflicted":
            if not all(receipt_path(f) for f in files):
                return False
        else:
            return bool(answer.get("ok"))
    return False


def _take_onto(self, repo, folder, onto, files):
    """Write each of files in folder as `git show <onto>:<file>` in repo gives it, or remove it where onto has none."""
    for f in files:
        path = Path(folder) / f
        try:
            data = self.checkout.blob(repo, f"{onto}:{f}")
        except GitError as error:
            if error.code is None and error.__cause__ is not None:
                raise
            if self.files.exists(path):
                self.files.remove(path)
        else:
            self.files.ensure_folder(path.parent)
            self.files.write(path, data)


def join(self, repo, request_folder, request, zone, *, lock=None, source=None,
         with_=(), base=None, wait=True) -> JoinResult:
    """Bring a request's commits onto its zone (SPEC v5.5 §5.2, §5.3), under the zone's ZIT lock.

    By default (wait=True), join waits for the Wuji lock. With wait=False it makes one ccwuji attempt.
    If Wuji reports a held lock, join re-raises the busy WujiRefused to the caller instead of returning
    a JoinResult. lock_held matches the refusal's lines. The ZIT lock is unchanged.

    `ccwuji join` runs in request_folder (request is only checked to be non-empty, source is not used), with
    `--with <name>` for each partner named in with_, in order: "joined", "moved" when ccwuji rebased the request onto
    the zone, or "conflicted" with the commit that did not apply and its files, unless only ccjin receipt files
    conflicted: settle_receipts then takes the zone's version of each and join answers "moved". zone is the
    zone's bookmark itself (zone/<name>). A "joined" answer with request_from but no zone movement returns
    "not-joined" without syncing. Without request_from, the same applies if the request tip equals the supplied base.
    An ok answer whose outcome is neither joined nor rebased is "not-joined" too. An ok answer's result carries
    ccwuji's outcome and its lines (joined by newlines) as message. For the other ok answers, the zone folder is reset to HEAD under the same lock; a failed sync leaves the outcome
    standing and sets warning to the error text. "joined" has moved the zone, so the caller must have G1 passed in
    the `--with` request folder (the merge of the zone with its partners) before it calls join (§17 step 3); "moved"
    moves nothing on the zone. When neither the zone nor a partner moved, ccwuji gives the zone only the request's own
    commits; when one moved, ccwuji replays the request onto a new merge and answers rebased, join returns "moved",
    and the zone takes nothing. join does not judge whether a partner's move touches the member's reach: the caller
    (land) judges reach (SPEC v5.5 §17 step 3) and may call join again at once, and a second join right after a
    "moved" joins the request."""
    if not request:
        raise ValueError("a request revision is required")
    if not zone:
        raise ValueError("a zone name is required")
    with self.zit_lock(repo, zone, lock=lock):
        try:
            answer = self.wuji.join(request_folder, tuple(with_), wait=wait)
        except JjError as error:
            if error.answer is None or error.answer.get("outcome") != Refusal.CONFLICTED:
                raise
            files = tuple(error.answer["files"])
            if not (files and all(receipt_path(f) for f in files)
                    and self.settle_receipts(repo, request_folder, zone)):
                return JoinResult("conflicted", {error.answer["commit"]: files})
            return JoinResult("moved", {})
        result = join_status(answer, base)
        if result.status == "not-joined":
            return result
        try:
            _sync_zone_folder(self, repo, zone)
        except JjError as error:
            return replace(result, warning=str(error))
    return result


def _sync_zone_folder(self, repo, zone):
    """Bring the zone folder's index and files to its HEAD after a join moved zone, the zone's bookmark (zone/<name>):
    ccwuji 0.9.1 moves the branch the zone folder has checked out without updating the folder, so it shows the join as
    staged reverts that a zit would test and a save would commit (creator hotfix 2026-12-08, tessera #27452/#27482). A
    zone folder holds no work of its own (agent verbs are refused there), so a hard reset to HEAD loses nothing;
    untracked receipts stay. A failed listing or reset raises JjError, which join turns into its warning; a branch no
    folder has checked out is a no-op."""
    folders = [tree.path for tree in self.checkout.worktrees(repo) if tree.branch == f"refs/heads/{zone}"]
    if folders:
        self.checkout.reset(folders[-1])


def squash_settled(self, repo, zone_folder, origin, zone, message, *, fix=None, wait=True, without=()) -> dict:
    try:
        return self.wuji.squash(repo, zone, message, fix=fix, without=without, wait=wait)
    except JjError as error:
        answer = error.answer or {}
        if answer.get("outcome") == Refusal.ZONE_PAUSED and answer.get("paused_folder"):
            _settle_paused(self, repo, error, Path(answer["paused_folder"]), wait=wait)
            return self.wuji.squash(repo, zone, message, fix=fix, without=without, wait=wait)
        files = list(answer.get("files") or [])
        if answer.get("outcome") != Refusal.CONFLICT or not files:
            raise
        _raise_unless_receipts(error, files)
        if not zone_folder:
            raise
        failed = _settle_on_zone(self, repo, zone_folder, origin, files, wait=wait)
        if failed:
            step, cause = failed
            unsettled = JjError(f"{error}; the receipts were not settled: {step} failed: {cause}")
            unsettled.answer = error.answer
            raise unsettled from cause
    return self.wuji.squash(repo, zone, message, fix=fix, without=without, wait=wait)


def _settle_paused(self, repo, error, folder, wait):
    """Settle the zone paused in folder: `ccwuji status` there names the paused replay; with none left (it was
    resolved meanwhile) return so the squash runs again. Raise from error unless every paused file is a receipt, then
    settle them through `ccwuji resolve` (settle_receipts, as OLD_STORED.made_by) on the paused replay's onto, raising when the zone
    stays paused. Only ccwuji 0.9.4 and later pause a zone; a pause whose status names no files or no onto is raised
    from error, never settled."""
    paused = self.wuji.status(folder, wait=wait).get("paused")
    if not paused:
        return
    if not paused.get("files") or not paused.get("onto"):
        missing = JjError(f"{error}; ccwuji status in {folder} named no paused files")
        missing.answer = error.answer
        raise missing from error
    _raise_unless_receipts(error, list(paused["files"]))
    if not self.settle_receipts(repo, folder, paused["onto"], actor=OLD_STORED.made_by):
        unsettled = JjError(f"{error}; the receipts were not settled: ccwuji resolve left the zone paused in "
                                 f"{folder}")
        unsettled.answer = error.answer
        raise unsettled from error


def _raise_unless_receipts(error, files):
    if not all(map(receipt_path, files)):
        conflicted = JjError(f"{error}; conflicted files: {', '.join(files)}")
        conflicted.answer = error.answer
        raise conflicted from error


def _settle_on_zone(self, repo, zone_folder, origin, files, wait):
    """Refresh zone_folder to the zone's tip, widen it to the receipts' folders the tip holds (per argv_batches
    batch of those folders, one `git ls-tree -d` and, only when the batch has held folders, one `ccwuji folder widen`
    of those, stopping at the first that fails), write each file as origin holds it (_take_onto), commit those
    files on the zone, and narrow back whatever happens once any widen batch succeeded. Return None, or (step, error)
    for the first step that failed: "refresh", "widen" (an ls-tree or a widen of any batch), "take", "commit" or
    "narrow"."""
    step, widened, failed = "refresh", False, None
    try:
        self.wuji.refresh(zone_folder, wait=wait)
        step = "widen"
        # ccwuji 0.9.1 refuses `folder widen` of a path not in the repository at the zone's tip, so only the folders
        # the tip holds are widened. A folder only origin has holds only files to write, never one to remove, and the
        # take writes those without a widen.
        # Both the ls-tree and the widen take the folders in argv, so each runs per argv_batches batch; a
        # batch's held folders are a part of it and so fit the same budget.
        for batch in argv_batches(list(dict.fromkeys(str(Path(f).parent) for f in files))):
            listed = set(self.git.tree_names(zone_folder, "HEAD", directories=tuple(batch)))
            held = [d for d in batch if d in listed]
            if held:
                # The cone holds the zone's paths only, so a receipt the zone has and origin lacks is on disk only
                # after this widen, and its removal is then committed.
                self.wuji.widen(zone_folder, tuple(held), wait=wait)
                widened = True
        step = "take"
        _take_onto(self, repo, zone_folder, origin, files)
        step = "commit"
        self.wuji.commit_files(zone_folder, files, f"receipts as {origin} holds them", wait=wait)
    except (OSError, JjError) as error:
        failed = (step, error)
    if widened:
        try:
            self.wuji.narrow(zone_folder, wait=wait)
        except JjError as error:
            failed = failed or ("narrow", error)
    return failed
