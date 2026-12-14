"""join: bring a request's commits onto its zone with `ccwuji join`, for codeteam_jj.join."""

from dan.model.history import Refusal

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def join(repo, request_folder, request, zone, *, run=None, lock=None, source=None,
         with_=()) -> host.JoinResult:
    """Bring a request's commits onto its zone (SPEC v5.5 §5.2, §5.3), under the zone's ZIT lock.

    `ccwuji join` runs in request_folder (request is only checked to be non-empty, source is not used), with
    `--with <name>` for each partner named in with_, in order: "joined", "moved" when ccwuji rebased the request onto
    the zone, or "conflicted" with the commit that did not apply and its files, unless only ccjin receipt files
    conflicted: codeteam_jj.settle_receipts then takes the zone's version of each and join answers "moved". zone is the
    zone's bookmark itself (zone/<name>). After a ccwuji answer of ok, not the settled-receipts "moved", the zone
    folder is reset to its HEAD under the same lock (_sync_zone_folder); a failed sync leaves that outcome standing,
    with warning set to the error's text. "joined" has already moved the zone, so the caller must have G1 passed in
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
    with host.zit_lock(repo, zone, lock=lock):
        try:
            # join is the request's own verb: ccwuji takes no --actor on it.
            answer = host.codeteam_ccwuji(["join", *(item for name in with_ for item in ("--with", name))],
                                          request_folder, actor=None, run=run)
        except host.JjError as error:
            if error.answer is None or error.answer.get("outcome") != Refusal.CONFLICTED:
                raise
            files = tuple(error.answer["files"])
            if not (files and all(host._receipt(f) for f in files)
                    and host.settle_receipts(repo, request_folder, zone, run=run)):
                return host.JoinResult("conflicted", {error.answer["commit"]: files})
            # Only ccjin receipts conflicted and each took the zone's version: the request was replayed onto the
            # zone, so its tests run again, as after a rebase (creator hotfix 2026-12-08, Orc-Wuji #27386, jin #27379).
            return host.JoinResult("moved", {})
        # "rebased": the request now sits on zone commits its tests never saw, so G1 runs again (§5.2); every other
        # outcome ccwuji answers ok leaves the request in the zone. The join has landed by now, so a failed sync
        # cannot undo it: the outcome stands and carries the error as its warning.
        status = "moved" if answer["outcome"] == "rebased" else "joined"
        try:
            _sync_zone_folder(repo, zone)
        except host.JjError as error:
            return host.JoinResult(status, {}, str(error))
    return host.JoinResult(status, {})


def _sync_zone_folder(repo, zone):
    """Bring the zone folder's index and files to its HEAD after a join moved zone, the zone's bookmark (zone/<name>):
    ccwuji 0.9.1 moves the branch the zone folder has checked out without updating the folder, so it shows the join as
    staged reverts that a zit would test and a save would commit (creator hotfix 2026-12-08, tessera #27452/#27482). A
    zone folder holds no work of its own (agent verbs are refused there), so a hard reset to HEAD loses nothing;
    untracked receipts stay. A failed listing or reset raises JjError, which join turns into its warning; a branch no
    folder has checked out is a no-op."""
    listing = host.subprocess.run(["git", "-C", str(repo), "worktree", "list", "--porcelain"], capture_output=True,
                                  text=True)
    if listing.returncode:
        raise host.JjError(f"git worktree list exited {listing.returncode}: {listing.stderr.strip()}")
    folder = None
    for block in listing.stdout.split("\n\n"):
        lines = dict(l.split(" ", 1) for l in block.splitlines() if " " in l)
        if lines.get("branch") == f"refs/heads/{zone}":
            folder = lines.get("worktree")
    if not folder:
        return
    reset = host.subprocess.run(["git", "-C", folder, "reset", "-q", "--hard", "HEAD"], capture_output=True, text=True)
    if reset.returncode:
        raise host.JjError(f"git reset exited {reset.returncode}: {reset.stderr.strip()}")
