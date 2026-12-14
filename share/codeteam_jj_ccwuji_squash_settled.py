"""_ccwuji_squash_settled: run a `ccwuji squash` and settle a conflict only on receipt files, for codeteam_jj's
squash, rework and fold_fix."""

from dan.model.history import Refusal

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def _ccwuji_squash_settled(repo, zone_folder, origin, args, run, *, wait=True) -> dict:
    """Run `ccwuji <args>` in repo and return its answer, settling a conflict only on ccjin receipt files
    (validation/jin/ and .jin/ at the repository top) and running the squash again (SPEC v5.5 §11, "A conflict only on
    receipt files"); the second squash's answer, or its refusal, is the result.

    A refusal "zone-paused" (the zone's after-publish replay paused in its paused_folder) is settled by _settle_paused
    through `ccwuji resolve`; it needs neither zone_folder nor origin. A refusal "conflict" (no pause: the zone was left
    in place) is settled on the zone (_settle_on_zone) when zone_folder is given, and raises unchanged when it is not.
    A conflict on any other file raises a new JjError, from the first refusal, carrying its answer: "<first refusal>;
    conflicted files: <every conflicted file, comma-separated>". Any other refusal raises unchanged. A settle that
    fails raises a new JjError carrying the first refusal's answer, and no second squash runs: "<first refusal>; the
    receipts were not settled: <step> failed: <cause>" for the zone, "<first refusal>; the receipts were not settled:
    ccwuji resolve left the zone paused in <folder>" for a pause. The caller holds the zone's ZIT lock. wait is passed
    to every ccwuji call made here, the settle's included (codeteam_ccwuji: whether a refusal on a held Wuji lock is
    waited out), except `ccwuji resolve` (settle_receipts)."""
    try:
        return host.codeteam_ccwuji(args, repo, run=run, wait=wait)
    except host.JjError as error:
        answer = error.answer or {}
        if answer.get("outcome") == Refusal.ZONE_PAUSED and answer.get("paused_folder"):
            _settle_paused(repo, error, answer["paused_folder"], run=run, wait=wait)
            return host.codeteam_ccwuji(args, repo, run=run, wait=wait)
        files = list(answer.get("files") or [])
        if answer.get("outcome") != Refusal.CONFLICT or not files:
            raise
        _raise_unless_receipts(error, files)
        if not zone_folder:
            raise
        # The squash refused with the zone left in place and nothing paused, so `ccwuji resolve` has nothing to
        # settle: the zone itself takes the receipts as origin holds them, in a commit holding those files only, and
        # the squash is made again.
        failed = _settle_on_zone(repo, zone_folder, origin, files, run=run, wait=wait)
        if failed:
            step, cause = failed
            unsettled = host.JjError(f"{error}; the receipts were not settled: {step} failed: {cause}")
            unsettled.answer = error.answer
            raise unsettled from cause
    return host.codeteam_ccwuji(args, repo, run=run, wait=wait)


def _settle_paused(repo, error, folder, run, wait):
    """Settle the zone paused in folder: `ccwuji status` there names the paused replay; with none left (it was
    resolved meanwhile) return so the squash runs again. Raise from error unless every paused file is a receipt, then
    settle them through `ccwuji resolve` (settle_receipts, as ACTOR) on the paused replay's onto, raising when the zone
    stays paused. Only ccwuji 0.9.4 and later pause a zone; a pause whose status names no files or no onto is raised
    from error, never settled."""
    paused = host.codeteam_ccwuji(["status"], folder, actor=None, run=run, wait=wait).get("paused")
    if not paused:
        return
    if not paused.get("files") or not paused.get("onto"):
        missing = host.JjError(f"{error}; ccwuji status in {folder} named no paused files")
        missing.answer = error.answer
        raise missing from error
    _raise_unless_receipts(error, list(paused["files"]))
    if not host.settle_receipts(repo, folder, paused["onto"], run=run, actor=host.ACTOR):
        unsettled = host.JjError(f"{error}; the receipts were not settled: ccwuji resolve left the zone paused in "
                                 f"{folder}")
        unsettled.answer = error.answer
        raise unsettled from error


def _raise_unless_receipts(error, files):
    if not all(map(host._receipt, files)):
        conflicted = host.JjError(f"{error}; conflicted files: {', '.join(files)}")
        conflicted.answer = error.answer
        raise conflicted from error


def _settle_on_zone(repo, zone_folder, origin, files, run, wait):
    """Refresh zone_folder to the zone's tip, widen it to the receipts' folders the tip holds (per host._argv_batches
    batch of those folders, one `git ls-tree -d` and, only when the batch has held folders, one `ccwuji folder widen`
    of those, stopping at the first that fails), write each file as origin holds it (host._take_onto), commit those
    files on the zone, and narrow back whatever happens once any widen batch succeeded. Return None, or (step, error)
    for the first step that failed: "refresh", "widen" (an ls-tree or a widen of any batch), "take", "commit" or
    "narrow"."""
    import os
    step, widened, failed = "refresh", False, None
    try:
        host.refresh_with(zone_folder, run=run, wait=wait)
        step = "widen"
        # ccwuji 0.9.1 refuses `folder widen` of a path not in the repository at the zone's tip, so only the folders
        # the tip holds are widened. A folder only origin has holds only files to write, never one to remove, and the
        # take writes those without a widen.
        # Both the ls-tree and the widen take the folders in argv, so each runs per host._argv_batches batch; a
        # batch's held folders are a part of it and so fit the same budget.
        for batch in host._argv_batches(list(dict.fromkeys(os.path.dirname(f) for f in files))):
            listed = set(host._git(["ls-tree", "-d", "--name-only", "HEAD", "--", *batch], zone_folder,
                                   run=run).stdout.splitlines())
            held = [d for d in batch if d in listed]
            if held:
                # The cone holds the zone's paths only, so a receipt the zone has and origin lacks is on disk only
                # after this widen, and its removal is then committed.
                host.codeteam_ccwuji(["folder", "widen", str(zone_folder), *held], zone_folder,
                                     run=run, wait=wait)
                widened = True
        step = "take"
        host._take_onto(repo, zone_folder, origin, files)
        step = "commit"
        host.commit_files(zone_folder, files, f"receipts as {origin} holds them", run=run, wait=wait)
    except (OSError, host.JjError) as error:
        failed = (step, error)
    if widened:
        try:
            host.codeteam_ccwuji(["folder", "narrow", str(zone_folder)], zone_folder, run=run, wait=wait)
        except host.JjError as error:
            failed = failed or ("narrow", error)
    return failed
