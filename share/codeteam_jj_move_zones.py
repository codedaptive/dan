"""move_zones: move every zone's work and folder onto the published origin with ccwuji, for codeteam_jj.move_zones."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def move_zones(repo, origin, folders, *, approved=None, run=None, try_lock=None, published=None,
               closed=None) -> dict:
    """Move every zone's work and folder onto the published origin (SPEC v5.5 §9.2, §9.3); return each zone's ZoneMove.

    published (the zone the landing just published, as "zone/<z>") is required, and one
    `ccwuji after-publish <published> --move <z>...` moves it and every zone of folders whose ZIT lock is free, all
    locks held across the call; while published's lock is held every zone is "later" and ccwuji does not run. A zone
    ccwuji left in place is "conflicted" with the commit whose replay conflicts and its files, and a zone ccwuji found
    already paused in its folder is "conflicted" with no files; a zone whose folder
    ccwuji refused or failed is "failed"; a zone ccwuji's after-publish refused (exit 3, not busy, held-lock or a zone
    held by another op's join lock) and did not move is "refused", with ccwuji's text in its error; a zone ccwuji left
    out because another op holds its join lock is "later"; a zone answered moved with a squash out (the commit at
    refs/wuji/squash/<z>, when origin does not hold it) is re-squashed with rework, its squash "pending" without an approval, else
    "unchanged" or "changed" by `ccwuji rereview`, or "conflicted" with the old squash commit and the files ccwuji
    names, and None when ccwuji has nothing to squash; a zone answered current is re-squashed the same way only when
    its squash's parent is not origin's commit, so a squash made on origin's commit (its parent is origin's commit)
    keeps its approval, and one whose approval is for another commit gets only `ccwuji rereview` of the approved
    commit against it. Every ccwuji call here is made with wait False, so codeteam never waits on a lock under these
    locks (ccwuji itself waits about 10 s on its op-log lock before refusing): when after-publish answers busy or is
    refused because another op holds one of Wuji's locks, every zone is "later", and such a rereview leaves its zone
    "later", for the next pass to answer; a busy or held-lock refused rework squash is "failed" like any rework error.
    after-publish failing because a request folder it walked has vanished is called again once at once, and a second
    such failure leaves each zone in the call "failed" with ccwuji's error, which names the folder.

    closed is not used: `ccwuji after-publish` takes no folder argument (codeteam_jj_ccwuji_move_zones)."""
    if not origin:
        raise ValueError("an origin revision is required")
    if not all(folders):
        raise ValueError("a zone name is required")
    return host._ccwuji_move_zones(repo, origin, folders, published, approved, run=run,
                                   try_lock=try_lock)
