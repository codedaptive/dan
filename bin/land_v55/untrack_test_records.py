from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs

# The zone tool writes its test records (.json, .log) at a request folder's root, and the land plan one .jsonl;
# root-glob names those root-level files only, the same pattern the team's jj config keeps out of auto-track.
_RECORDS = 'root-glob:".test-record*"'


def untrack_test_records(rec: dict, cfg: Path) -> None:
    """Take the test records out of a request folder's request change, leaving them on disk untracked. The team's jj
    config keeps jj from tracking a new record, but a folder cut before that already tracks one: it rides in the
    request change (@-) onto the zone, and git status shows it changed, which join refuses as uncommitted work. jj
    runs only when a record sits on disk, so a folder without one (or gone) costs no jj call."""
    tree = host.Path(rec["tree"])
    if not tree.is_dir() or not any(tree.glob(".test-record*")):
        return
    if not host.codeteam_jj._jj(["file", "list", "-r", "@", _RECORDS], tree, cfg, None).stdout.strip():
        return
    host.codeteam_jj._jj(["file", "untrack", _RECORDS], tree, cfg, None)
    host.codeteam_jj._jj(["squash", "--from", "@", "--into", "@-", "--use-destination-message", _RECORDS], tree, cfg,
                         None)
