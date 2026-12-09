"""_ccwuji_squash_settled: run a `ccwuji squash` and settle a conflict only on receipt files, for codeteam_jj's
squash and rework."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


def _ccwuji_squash_settled(repo, zone_folder, origin, args, config, run) -> dict:
    """Run `ccwuji <args>` in repo and return its answer. When it refuses with a conflict only on ccjin receipt files
    (validation/jin/ and .jin/) and zone_folder is given, the zone folder is refreshed to the zone's tip, each file
    takes its version at origin (`git show <origin>:<file>` in repo) or is removed where origin has none, those files
    are committed on the zone (the receipts' folders widened into the zone folder for it and narrowed back after), and
    the squash runs again; its answer, or its refusal, is the result (SPEC v5.5 §11,
    "A conflict only on receipt files"). Any other refusal, a conflict on any other file, or a failed refresh,
    widen, commit or narrow raises the first refusal unchanged. The caller holds the zone's ZIT lock."""
    try:
        return host.codeteam_ccwuji(args, repo, config=config, run=run)
    except host.JjError as error:
        answer = error.answer or {}
        files = list(answer.get("files") or [])
        if answer.get("outcome") != "conflict" or not files or not all(map(host._receipt, files)) or not zone_folder:
            raise
        # ccwuji's squash leaves nothing paused, so `ccwuji resolve` has nothing to settle: the zone itself takes the
        # receipts as origin holds them, in a commit holding those files only, and the squash is made again.
        try:
            host.refresh_with(zone_folder, config=config, run=run)
            _settle_on_zone(repo, zone_folder, origin, files, config, run)
        except host.JjError:
            raise error
    return host.codeteam_ccwuji(args, repo, config=config, run=run)


def _settle_on_zone(repo, zone_folder, origin, files, config, run):
    # The zone folder's cone holds the zone's paths only, so a receipt the zone has and origin lacks is not on disk:
    # the receipts' folders are widened in for the take and the commit, so its removal is committed, and the cone is
    # put back to the zone's paths whatever happens.
    import os
    dirs = list(dict.fromkeys(os.path.dirname(f) for f in files))
    host.codeteam_ccwuji(["folder", "widen", str(zone_folder), *dirs], zone_folder, config=config, run=run)
    try:
        host._take_onto(repo, zone_folder, origin, files)
        host.commit_files(zone_folder, files, f"receipts as {origin} holds them", config=config, run=run)
    finally:
        host.codeteam_ccwuji(["folder", "narrow", str(zone_folder)], zone_folder, config=config, run=run)
