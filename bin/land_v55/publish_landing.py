from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def publish_landing(team: Team, change: str, rec: dict, folder: Path, cfg: Path, step: str = "land-verdict",
                    recheck: bool = True, g7_passed: bool = False, comments_only: bool = False,
                    no_new_failure: bool = False, published: str | None = None) -> None:
    """G8 (callers hold the landing lock): on a ccjin team rec first gets "g8" (integration_proven), outside the
    approvals lock; integration's tip then gets its evidence (record_publish_evidence: refused, exit 3, base unmoved).
    Then, in one holding of approvals_lock (so a send-back or withdraw lands either before the read or after base has
    moved), with recheck the review is read again and, when it stands, base moves to integration only if it is still
    where this tool recorded it; nothing else runs under the lock. A change sent back, withdrawn, or reworked and
    approved again at another commit after it landed (unapproved_members) is not published: once the lock is released
    integration goes back to the recorded base (reset_landing), the zone's coordinator is told it lands again once Kong
    approves it again (sent back), is retired (withdrawn: its next squash is a new change) or lands at its new commit
    in the next batch (reworked), and the publish refuses (exit 3) with base unmoved. publish_batch
    passes recheck=False for its members, as it has moved base and checked them already; the move still runs under the
    lock. A refused move (base moved): once the lock is released integration goes back to the base where it is now and
    the change lands again from G6 after accept-positions (exit 3): base is not recorded, so the next land-change stops
    at the §14.1 guard (exit 5) until the orchestrator accepts the moved base. A publish
    that fails any other way (a JjError or ValueError, exit 1 through jj_failures) leaves the landing waiting in
    LANDING_FILE with integration on the landed merge and base unmoved, or already on that merge when only the read-back
    after the move failed: `land-verdict <change> pass` retries the publish (when base had moved, it takes the refused
    path above) and `land-verdict <change> fail` puts integration back on the record's base. Published, the held G9 set
    goes if G7's commit took it (drop_taken_receipts), and when this publish moved base from its recorded position (a
    batch member's does not) the live checkout moves onto base and, once it has moved, its loops restart, its landing
    runners are asked to restart and, in codeteam's own checkout, the build queue's restart is requested
    (move_live_checkout) if the diff from the recorded
    base touches their code (or there is no recorded base, or the diff or a program file cannot be read); then this
    squash's approval is marked published (mark_approval_published), so the next squash needs its own, and the change's
    PUBLISHED_FILE row (published_row) names the commit base moved to and the integration commit its own land made
    (`landed`, the record's position): a batch's members share the commit and keep their own lands, which bisect_blame
    searches. When that row leaves every member of rec's zone's landing set published (set_published: a squash its
    request joined into, or one its zone made after the set was named), the set ends (end_set), so a batch's last member
    ends it. Then §9: the findings and slow-tests follow-ups the change fixes are closed, then those of every earlier
    published change whose entry is still in FIXES_FILE (_close_fixes; a failed close is one stderr line), the zone's
    held security findings are filed on the change as fix-forwards (file_held_findings, which never raises), each zone
    that reach names for the changed list from the record's base, other than the publishing one, gets a NOTE at its
    coordinator (a failed reach is one stderr line), and the reviewers after publish are asked to read it (ask_review,
    which never raises); then the zones move, naming rec's zone as the published one (move_published_zones: the publish
    stands when they fail: exit 1 for a jj, value or OS error, else the error is raised; no zone folder is cleaned,
    SPEC-build-output-clean §2). Under moves_after_lock (the team carries zone_moves_after_lock) the moves are queued
    there instead and run once the landing lock is released. `step`
    (land-change or land-verdict) names the move-failure message and is the `by` the reset records.
    `published`, the commit Wuji already moved base to (wuji_published), finishes a publish whose bookkeeping never
    ran: no evidence is recorded, nothing runs under approvals_lock and nothing is published again; base is taken as
    moved to it, from the record's base with recheck (accept-positions may already have recorded it), else from the
    recorded position, and everything after the move runs as above."""
    base = team.m.get("base", "main")
    base_ref = f"refs/heads/{base}"
    expected = (host.recorded_positions(team.dir / host.POSITIONS_FILE) or {}).get(base_ref)
    host.integration_proven(team, rec, folder)
    left, refused, target = [], None, published
    if published is None:
        host.record_publish_evidence(team, rec, cfg, g7_passed, comments_only, no_new_failure)
        with host.approvals_lock(team):
            if recheck:
                left = host.unapproved_members(team, rec)
            if not left:
                try:
                    target = host.codeteam_jj.publish(folder, base, team.integration, expected, config=cfg)
                except host.codeteam_jj.PublishRefused as e:
                    refused = e
    elif recheck:
        expected = rec["base"]
    if left:
        position = host.reset_landing(team, rec, folder, cfg, origin=expected or None, step=step)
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
        host.reset_landing(team, rec, folder, cfg, origin=refused.position, step=step)
        host.die(f"publish refused: {refused}; integration reset to {refused.position}; once the orchestrator accepts "
                 f"the moved {base} (accept-positions), land it again from G6: land-change {rec['change_id']}",
                 host.GATE)
    host.record_positions(team, {base_ref: target}, "publish")
    host.drop_taken_receipts(team, rec)
    if target != expected:
        host.move_live_checkout(team, expected, target)
    host.mark_approval_published(team, rec["zone"], rec["commit"])
    row = host.published_row(rec, target, folder, cfg)
    with (team.dir / host.PUBLISHED_FILE).open("a") as log:
        log.write(host.json.dumps(row) + "\n")
    landing_set = host.zone_set(team, rec["zone"])
    if landing_set and host.set_published(team, landing_set):
        host.end_set(team, landing_set["name"])
    (team.dir / host.LANDING_FILE).unlink()
    print(f"published {rec['change_id']} to {base} at {target}")
    _close_fixes(team, rec["change_id"])
    host.file_held_findings(team, rec["zone"], row)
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
    try:
        host.stamp_after_publish(team, rec, folder, cfg, target)
    except (Exception, SystemExit) as e:
        team.log({"time": host.now(), "change_id": rec["change_id"], "docs_stamp_error": f"{type(e).__name__}: {e}"})
    queued = getattr(team, "zone_moves_after_lock", None)
    if queued is None:
        host.move_published_zones(team, rec["zone"], change, step, cfg)
    else:
        queued.append((rec["zone"], change, step, cfg))


def _close_fixes(team: Team, change_id: str) -> None:
    """Close the findings and slow-tests follow-ups change_id fixes, then retry each leftover: every other entry in
    FIXES_FILE whose change is published, in the file's order. Each ID closed is printed; a close that fails is one
    stderr line and the next goes on, so the publish, which has happened, never stops here. change_id's own close
    reports OSError and ValueError; a leftover's reports any Exception. Entries of unpublished changes are left."""
    _close_one(team, change_id, (OSError, ValueError))
    for leftover in _leftovers(team, change_id):
        _close_one(team, leftover, Exception)


def _close_one(team: Team, change_id: str,
               errors: type[Exception] | tuple[type[Exception], ...]) -> None:
    """close_fixes for change_id, printing each ID closed; an exception of the `errors` kind is one stderr line."""
    try:
        closed = host.close_fixes(team, change_id)
    except errors as e:
        print(f"findings fixed by {change_id} not closed: {e}", file=host.sys.stderr)
        return
    for fid in closed:
        print(f"closed {fid} (fixed by {change_id})")


def _leftovers(team: Team, change_id: str) -> list[str]:
    """The FIXES_FILE keys other than change_id that a PUBLISHED_FILE row names, in the file's order. The map is read
    under FindingsLock, released before any close; no map: [] and no lock, since FindingsLock's constructor makes the
    findings folder. A map or published log that cannot be read is one stderr line and []: any exception while
    reading or filtering them, such as a file that fails to open, text that is not JSON, a map that is not a JSON
    object, or a published row that is not one."""
    path = team.dir / host.FIXES_FILE
    if not path.is_file():
        return []
    try:
        with host.FindingsLock(team):
            fixes = host.json.loads(path.read_text() or "{}")
        published = {row.get("change_id") for row in host.published_rows(team)}
        return [cid for cid in fixes.keys() if cid != change_id and cid in published]
    except Exception as e:
        print(f"published changes' findings not retried: {e}", file=host.sys.stderr)
        return []
