from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def cmd_land_verdict(team, a):
    """G7: Nagatha's verdict on the waiting landing. fail, when the squash owns a failure inside the failing check's cover (failing_members), puts
    integration back on base, drops the squash's approval and sends the squash back to its zone, else leaves it to
    the base run (fail_landing, off_path_failure); the verdict's placeless failures are owed in OWED_FILE first and
    filed to orc once by the next filing (file_placeless): when the landing, or a batch's rest that lands again
    (reland_rest), publishes, else with the send-back, the hold or the refusal; pass publishes (G8) and runs §9.
    Either verdict first flags G7 tests that ran over the slow-tests limit (g7_slow_tests), which never holds the
    verdict. A ccjin team's landing (its record has "g7_no_checks", which wait_for_verdict and g7-run write only on
    such a team) first commits G7's receipts, with any G9 set held, on integration (commit_g7_receipts), so G8
    publishes that commit when there is one, and the receipts ride in a publish the base run allows after a fail; a
    fail that sends a squash back backs them out with the batch.
    A pass on a landing Wuji already published (wuji_published: base equals integration) finishes it instead:
    publish_batch or publish_landing with published=, which record no evidence and publish nothing again; the
    slow-tests flag and the G7 receipts commit, already done by the pass that published, do not run again. It
    refuses (exit 3, the record left waiting) when G7's receipts commit, or origin's base when read, is not
    integration's.
    Exit 0 done, 2 a fail without failures, or a fail on a record whose "g7_failures" is missing or empty, refused
    before anything moves (SPEC v5.5 §11 "A fail that names no failure"), 3 publish refused (base moved, or a member
    sent back, withdrawn or reworked after it landed) or the finish of a published landing refused (above), 5
    refused: among them a pass on a record marked "g7_check_again" unless g7-run ran its steps and none failed
    ("g7_failed" == []), and a pass on a record marked "added" (land-change --all added squashes to the batch) unless
    a g7-run started at or after the add ran its steps ("g7_started" not before "added", and "g7_failed" saved) or
    the batch has no G7 step; each
    publishes nothing and leaves the record waiting (_check_rerun, _check_added).

    The change is optional: given, it must be a change that waits, or resolve to the commit one landed; omitted, the
    verdict is on whatever waits. On a batch (SPEC v5.5 §8) the verdict covers every member: the slow-tests flag is
    raised once, naming every member; fail is fail_batch (with no member failing the base run decides,
    off_path_failure, and with one failing the rest wait for a full G7: reland_rest; the rest after a one-out
    send-back, off_path_failure's _one_out, and a backed-out batch landed again on another tree,
    off_path_no_new_failure, wait the same way, with what is owed left for the next filing), pass is publish_batch; a
    pass first reads the review again (unapproved_members):
    a single landing sent back, withdrawn or reworked after it landed is refused with base unmoved, and a batch
    member so found leaves while the rest land again and wait for a full G7 (reland_rest).
    The verdict holds the landing lock; a publish's zone moves run after it is released, before the command returns
    (moves_after_lock). The first move failure is raised after the rest ran: exit 1 for a library, value or OS error
    (move_published_zones), else the error itself; the publish stands.
    Under the landing lock, before anything else, require_seat lets only the integrator's session and a run with no
    session give it; any other is refused, exit 5."""
    what = "land-verdict" if a.change is None else f"land-verdict {a.change}"
    host.require_v55("land-verdict", team)
    with host.moves_after_lock(team), host.Lock(team):
        host.require_seat(team, "land-verdict")
        path = team.dir / host.LANDING_FILE
        if not path.is_file():
            host.die(f"{what}: no landing waits for a verdict")
        rec = host.json.loads(path.read_text())
        if a.verdict == "fail" and not a.failure:
            host.die(f'{what} fail: give the failures with --failure "<file:line what>"', host.CONFLICT)
        if a.verdict == "pass":
            _check_rerun(what, rec)
            _check_added(what, rec)
        with host.jj_failures(what):
            if a.change is not None:
                _check_waits(team, what, a.change, rec)
            if a.verdict == "fail" and not rec.get("g7_failures"):
                host.die(f"{what} fail: G7's record names no failure by test; run g7-run, then give the verdict again",
                         host.CONFLICT)
            folder = host.integration_folder(team)
            published = host.wuji_published(team, rec, what) if a.verdict == "pass" else None
            if published:
                if "batch" in rec:
                    host.publish_batch(team, rec, folder, published=published)
                else:
                    host.publish_landing(team, rec["change_id"] if a.change is None else a.change, rec, folder,
                                         published=published)
                return
            host.g7_slow_tests(team, folder, rec)
            if "g7_no_checks" in rec:
                host.commit_g7_receipts(team, rec, folder)
            if "batch" in rec:
                if a.verdict == "fail":
                    host.fail_batch(team, rec, folder, a.failure)
                else:
                    host.publish_batch(team, rec, folder, g7_passed=True)
                return
            if a.verdict == "fail":
                host.fail_landing(team, rec, folder, a.failure)
            else:
                host.publish_landing(team, rec["change_id"] if a.change is None else a.change, rec, folder,
                                     g7_passed=True)


def _check_waits(team: Team, what: str, change: str, rec: dict) -> None:
    """Refuse a named change that is not one of the changes waiting by its change ID, and does not resolve to the
    commit one of them landed."""
    members = host.landing_members(rec)
    ids = [member["change_id"] for member in members]
    if change in ids or (host.codeteam_jj.resolve_revision(team.repo, change)[1]
                         in {member.get("commit") for member in members}):
        return
    host.die(f"{what}: {change} is not {'the change' if len(ids) == 1 else 'a change'} waiting ({', '.join(ids)})")


def _check_rerun(what: str, rec: dict) -> None:
    """Refuse a pass on a record whose failed compile steps wait to run once more (SPEC v5.5 §8 step 3), unless g7-run
    ran them and none failed."""
    if rec.get("g7_check_again") and rec.get("g7_failed") != []:
        host.die(f"{what} pass: the failed compile steps wait to run once more; run g7-run, then pass, or give fail "
                 'with the failures (--failure "<file:line what>")')


def _check_added(what: str, rec: dict) -> None:
    """Refuse a pass on a batch that land-change --all added to ("added") until a g7-run started at or after the add
    has run its steps over the whole batch ("g7_failed" saved): no added squash publishes on a G7 that did not test
    it (SPEC v5.5 §8 "Adding to a landed batch"). A batch with no G7 step has nothing to run, and g7-run marks
    nothing for it, so the pass goes on."""
    if "added" not in rec or not rec.get("g7"):
        return
    started = rec.get("g7_started")
    if (started and "g7_failed" in rec
            and host.dt.datetime.fromisoformat(started) >= host.dt.datetime.fromisoformat(rec["added"])):
        return
    host.die(f"{what} pass: squashes were added to the batch after its G7; run g7-run over the whole batch, then pass")
