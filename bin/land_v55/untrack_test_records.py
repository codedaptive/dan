from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs

# The zone tool writes its test records (.json, .log) at a request folder's root, and the land plan one .jsonl;
# root-glob names those root-level files only, the same pattern the team's jj config keeps out of auto-track.
_RECORDS = 'root-glob:".test-record*"'


def untrack_test_records(rec: dict, cfg: Path) -> None:
    """Take the test records out of the request's own last commit, leaving them on disk untracked. The team's jj
    config keeps jj from tracking a new record, but a folder cut before that already tracks one: it rides in the
    request's commit onto the zone, and git status shows it changed, which join refuses as uncommitted work.

    A lone request's records are those @ tracks, squashed into @-. A landing set member's folder may sit on its G1
    merge, where @- is the own last commit and the partner sides, so there the records are those the own
    last commit tracks, the head of @- outside the partners' history (partner_bound: the partner commits G1 last ran
    with, their current versions after a partner's join rewrote them, and the partner zones), and the squash goes
    into it. A record only a
    partner tracks is left alone: untracked on the merge, it would come back from that partner on the squash. Before
    the first join the own commit sits on the partner merge (SPEC v5.5 §17 step 2) and so tracks a partner's record
    too; its removal there is squashed into the own commit, which join then rebases onto the zone without the
    partner. jj runs only when a record sits on disk, so a folder without one (or gone) costs no jj call. Under
    history "ccwuji" nothing runs and the records stay on disk through this step: a record the request's own history
    already tracks stays tracked and rides to the zone with the join's commits, and no check here refuses that (the
    switch procedure, S-93, owns it); a new record stays untracked until added. The join's folder removal
    (remove_request_tree) then deletes the records from disk, under either history."""
    tree = host.Path(rec["tree"])
    if host.codeteam_jj.history() == "ccwuji" or not tree.is_dir() or not any(tree.glob(".test-record*")):
        return
    own = f"heads(@- ~ ::({'|'.join(host.partner_bound(tree, rec, cfg))}))" if "v55_set" in rec else "@-"
    if not host.codeteam_jj._jj(["file", "list", "-r", own if "v55_set" in rec else "@", _RECORDS], tree, cfg,
                                None).stdout.strip():
        return
    host.codeteam_jj._jj(["file", "untrack", _RECORDS], tree, cfg, None)
    host.codeteam_jj._jj(["squash", "--from", "@", "--into", own, "--use-destination-message", _RECORDS], tree, cfg,
                         None)
