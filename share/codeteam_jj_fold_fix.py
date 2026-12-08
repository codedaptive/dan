"""fold_fix: fold a joined fix request into its zone's squash under ccwuji, for codeteam_jj.fold_fix."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def fold_fix(repo, zone, request, *, message=None, config, run=None, lock=None) -> tuple[host.Squash, dict | None]:
    """Fold the fix request's commits into the zone's squash with `ccwuji squash <zone> --fix <request>` (actor
    codeteam-land, in repo), with `--message=<message>` when a message is given, under the zone's ZIT lock, and return
    (Squash, zone_move): the squash keeps its change ID and gets a new commit, and zone_move is ccwuji's answer of how
    the zone moved, or None.

    The zone's S-2 record and commit record are written from ccwuji's answer, as squash writes them. A ccwuji refusal
    raises JjError with ccwuji's answer on `answer` (codeteam_ccwuji) and writes neither record. Under history "jj" it
    raises JjError before any process starts."""
    if host.history() != "ccwuji":
        raise host.JjError("fold_fix: only under history \"ccwuji\"")
    with host.zit_lock(repo, zone, lock=lock):
        # ccwuji names a zone without the "zone/" its branch carries; the message is one argv item, so a text starting
        # with "-" is never read as a flag.
        answer = host.codeteam_ccwuji(
            ["squash", zone.removeprefix("zone/"), "--fix", request,
             *((f"--message={message}",) if message is not None else ())],
            repo, config=config, run=run)
        host._zone_file(repo, host.SQUASH_PREFIX, zone).write_text(answer["change_id"] + "\n")
        host._record_commit(repo, zone, answer["change_id"], answer["commit"])
    # A conflicted ccwuji join moves no ref, so a zone branch never holds a conflict and neither does its squash.
    return host.Squash(answer["change_id"], answer["commit"], False), answer.get("zone_move")
