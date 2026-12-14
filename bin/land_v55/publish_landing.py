from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def publish_landing(team: Team, change: str, rec: dict, folder: Path, step: str = "land-verdict",
                    recheck: bool = True, g7_passed: bool = False, comments_only: bool = False,
                    no_new_failure: bool = False, published: str | None = None, moves: bool = True) -> None:
    """G8 (callers hold the landing lock): on a ccjin team rec first gets "g8" (integration_proven), outside the
    approvals lock; integration's tip then gets its evidence (record_publish_evidence: refused, exit 3, base unmoved).
    Then, in one holding of approvals_lock (so a send-back or withdraw lands either before the read or after base has
    moved), with recheck the review is read again and, when it stands, base moves to integration only if it is still
    where this tool recorded it; nothing else runs under the lock. A change sent back, withdrawn, or reworked and
    approved again at another commit after it landed (unapproved_members) is not published: once the lock is released
    integration goes back to the recorded base (reset_landing), the zone's coordinator is told it lands again once Kong
    approves it again (sent back), is retired (withdrawn: its next squash is a new change) or lands at its new commit
    in the next batch (reworked), and the publish refuses (exit 3) with base unmoved. publish_batch
    passes recheck=False and published=target for each member, so it neither takes the approvals lock nor moves base
    again. A refused move (base moved): once the lock is released integration goes back to the base where it is now and
    the change lands again from G6 after accept-positions (exit 3): base is not recorded, so the next land-change stops
    at the §14.1 guard (exit 5) until the orchestrator accepts the moved base. A publish
    that fails any other way (a JjError or ValueError, exit 1 through jj_failures) leaves the landing waiting in
    LANDING_FILE with integration on the landed merge and base unmoved, or already on that merge when only the read-back
    after the move failed. The tested tip is saved before base moves. `land-verdict <change> pass` retries the publish
    or finishes a matching move without duplicating the change's row at that commit. Published, the held G9 set
    goes if G7's commit took it (drop_taken_receipts), and when this publish moved base from its recorded position (a
    batch member's does not) the live checkout moves onto base and, once it has moved, its loops restart, its landing
    runners are asked to restart and, in codeteam's own checkout, the build queue's restart is requested
    (move_live_checkout) if the diff from the recorded
    base touches their code (or there is no recorded base, or the diff or a program file cannot be read).
    After move_live_checkout, pack_refs runs `git pack-refs --all`; a failure prints one stderr line.
    Then this squash's approval is marked published (mark_approval_published), so the next squash needs its own, and the change's
    PUBLISHED_FILE row (published_row) names the commit base moved to and the integration commit its own land made
    (`landed`, the record's position): a batch's members share the commit and keep their own lands, which bisect_blame
    searches. Once `published <id>` is printed, when that row leaves every member of a landing set holding rec's zone
    published (set_published), the set ends (_end_published_set), so a batch's last member ends it. Then §9: the
    findings and slow-tests follow-ups the change fixes are closed, then those of every earlier published change whose
    entry is still in FIXES_FILE (close_published_fixes; a failed close is one stderr line), the zone's
    held security findings are filed on the change as fix-forwards (file_held_findings, which never raises), each zone
    that reach names for the changed list from the record's base, other than the publishing one, gets a NOTE at its
    coordinator (a failed reach is one stderr line), and the reviewers after publish are asked to read it (ask_review,
    which never raises), and the placeless failures rec carries in "g7_placeless", with any an earlier landing left
    in OWED_FILE, are filed to orc (file_placeless: rec's were moved to OWED_FILE, with off_path_fix_forward's
    owe_only, before LANDING_FILE was removed, so a raise after the removal leaves them owed; a failed filing is one
    stderr line, and it and the rest stay in OWED_FILE for the next filing; refused as sent back, withdrawn or
    reworked, or as base moved, they are filed before the exit, a failed filing again one stderr line before the
    refusal, and on any other refusal or failure none is). With moves=False, publish_batch handles the moves
    once after all member rows. Otherwise the zones move, naming rec's zone as the published one, and each other zone the moves record marks published (a
    batch's member zones) moving alone as published (move_published_zones: the publish stands when they fail: exit 1
    for a JjError, value or OS error, else the error is raised; no zone folder is cleaned,
    SPEC-build-output-clean §2). Under moves_after_lock (the team carries zone_moves_after_lock) the moves are queued
    there instead and run once the landing lock is released. `step`
    (land-change or land-verdict) names the move-failure message and is the `by` the reset records.
    `published`, the commit Wuji already moved base to (wuji_published), resumes unfinished bookkeeping:
    no evidence is recorded, nothing runs under approvals_lock and nothing is published again; base is taken as
    moved to it, from the record's base with recheck (accept-positions may already have recorded it), else from the
    recorded position, and everything after the move runs as above."""
    base = team.m.get("base", "main")
    base_ref = f"refs/heads/{base}"
    expected = (host.recorded_positions(team.dir / host.POSITIONS_FILE) or {}).get(base_ref)
    host.integration_proven(team, rec, folder)
    left, refused, target = [], None, published
    if published is None:
        host.record_publish_evidence(team, rec, g7_passed, comments_only, no_new_failure)
        host.record_g7_tested(team, rec)
        with host.approvals_lock(team):
            if recheck:
                left = host.unapproved_members(team, rec)
            if not left:
                try:
                    target = host.codeteam_jj.publish(folder, base, team.integration, expected)
                except host.codeteam_jj.PublishRefused as e:
                    refused = e
    elif recheck:
        expected = rec["base"]
    if left:
        position = host.reset_landing(team, rec, folder, origin=expected or None, step=step)
        host.file_placeless(team, rec)
        team.notify(host.zone_coordinator(team, rec["zone"]), "NOTE",
                    f"{rec['change_id']} was not published to {base}: it was sent back, withdrawn, or reworked and "
                    "approved again at another commit after it landed. Sent back, it lands again once Kong approves it "
                    "again; withdrawn, it is retired and the zone's next squash is a new change; reworked, its new "
                    "commit lands at the next batch")
        host.die(f"publish refused: {rec['change_id']} was sent back, withdrawn, or reworked and approved again at "
                 f"another commit after it landed; integration reset to {position}; sent back, it lands again once Kong "
                 "approves it again; withdrawn, it is retired and the zone's next squash is a new change; reworked, its "
                 "new commit lands at the next batch", host.GATE)
    if refused:
        host.reset_landing(team, rec, folder, origin=refused.position, step=step)
        host.file_placeless(team, rec)
        host.die(f"publish refused: {refused}; integration reset to {refused.position}; once the orchestrator accepts "
                 f"the moved {base} (accept-positions), land it again from G6: land-change {rec['change_id']}",
                 host.GATE)
    host.record_positions(team, {base_ref: target}, "publish")
    host.drop_taken_receipts(team, rec)
    if target != expected:
        host.move_live_checkout(team, expected, target)
        host.pack_refs(team)
    host.mark_approval_published(team, rec["zone"], rec["commit"])
    row = host.published_row(rec, target, folder)
    host.append_published_row(team, row)
    host.queue_docs_job(team, rec, target, row, folder)
    host.off_path_fix_forward(team, rec, [], owe_only=True)
    (team.dir / host.LANDING_FILE).unlink()
    print(f"published {rec['change_id']} to {base} at {target}")
    _end_published_set(team, rec["zone"])
    host.close_published_fixes(team, rec["change_id"], target)
    host.file_held_findings(team, rec["zone"], row)
    host.file_squash_fix_forwards(team, folder, rec, row)
    try:
        zones = host.reach(team, folder, rec["changed"], base=rec["base"])
    except Exception as e:
        print(f"publish NOTEs not sent: {e}", file=host.sys.stderr)
        zones = []
    for zone in zones:
        if zone != rec["zone"]:
            team.notify(host.zone_coordinator(team, zone), "NOTE",
                        f"{rec['change_id']} from zone/{rec['zone']} is on {base} at {target}: it changes your code or "
                        f"code you call: {', '.join(rec['changed'])}")
    host.ask_review(team, rec, base, target)
    host.file_placeless(team, rec)
    if moves:
        host.queue_zone_moves(team, rec["zone"], change, step)


def _end_published_set(team: Team, zone: str) -> None:
    """End each landing set in SETS_FILE that holds zone once every member has published (set_published, SPEC v5.5
    §17 step 8): first the open requests of the set's member zones (set_live_records with held: held ones too, not
    joined ones, none of another zone) are taken off their partners (release_set_folders, which prints a line for each
    whose release conflicts; that request keeps its partners), then the set ends (end_set), conflicts or not; the
    publish does not exit for them."""
    path = team.dir / host.SETS_FILE
    sets = host.json.loads(path.read_text()) if path.exists() else {}
    for name, landing_set in sets.items():
        zones = {member["zone"] for member in landing_set["members"]}
        if zone in zones and host.set_published(team, landing_set):
            host.release_set_folders(team, name, host.set_live_records(team, zones, held=True))
            host.end_set(team, name)
