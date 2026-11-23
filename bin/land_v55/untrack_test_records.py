from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs

# The zone tool writes its test records (.json, .log) at a request folder's root, and the land plan one .jsonl;
# root-glob names those root-level files only, the same pattern the team's jj config keeps out of auto-track.
_RECORDS = 'root-glob:".test-record*"'


def untrack_test_records(rec: dict, cfg: Path) -> None:
    """Take the test records out of the request's own last commit, leaving them on disk untracked. The team's jj
    config keeps jj from tracking a new record, but a folder cut before that already tracks one: it rides in the
    request's commit onto the zone, and git status shows it changed, which join refuses as uncommitted work.

    The own last commit is @- for a lone request. A landing set member's folder sits on a merge with its partner
    zones, so there it is the head of @-'s parents outside the partners' history. A record only a partner tracks is
    left alone: untracked on the merge, it would come back from that partner on the squash. jj runs only when a
    record sits on disk, so a folder without one (or gone) costs no jj call."""
    tree = host.Path(rec["tree"])
    if not tree.is_dir() or not any(tree.glob(".test-record*")):
        return
    own = f"heads(@- ~ ::({'|'.join(rec['merge_parents'][1:])}))" if "v55_set" in rec else "@-"
    if not host.codeteam_jj._jj(["file", "list", "-r", own, _RECORDS], tree, cfg, None).stdout.strip():
        return
    host.codeteam_jj._jj(["file", "untrack", _RECORDS], tree, cfg, None)
    host.codeteam_jj._jj(["squash", "--from", "@", "--into", own, "--use-destination-message", _RECORDS], tree, cfg,
                         None)
