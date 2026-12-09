from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def cmd_land_verdict(team, a):
    """G7: Nagatha's verdict on the waiting landing. fail, when the squash owns a failure (failing_members), puts
    integration back on base, drops the squash's approval and sends the squash back to its zone, else publishes it
    under jj, or under history "ccwuji" leaves it to the base run (fail_landing, off_path_failure); pass publishes (G8) and runs §9. Either verdict first flags G7 tests that ran over the slow-tests
    limit (g7_slow_tests), which never holds the verdict, then restores the files the [land.docs] after step rebuilt in
    the integration folder's working copy for G7 (drop_docs_rebuild; the whole working copy when the changed files
    could not be read), before anything moves integration. A pass on a ccjin team's landing (its record has
    "g7_no_checks", which wait_for_verdict and g7-run write only on such a team) first commits G7's receipts, with
    any G9 set held, on integration (commit_g7_receipts, which runs drop_docs_rebuild after capturing them), so G8
    publishes that commit when there is one; under history "ccwuji" a fail on such a record whose "g7_failures" names
    a failure does too, so the receipts ride in a publish the base run allows, and a fail that sends a squash back
    backs them out with the batch.
    A pass under history "ccwuji" on a landing Wuji already published (wuji_published: base equals integration)
    finishes it instead: publish_batch or publish_landing with published=, which record no evidence and publish nothing
    again; the slow-tests flag and the G7 receipts commit, already done by the pass that published, do not run
    again. It refuses (exit 3, the record left waiting) when G7's receipts commit, or origin's base when read, is not
    integration's.
    Exit 0 done, 2 a fail without failures, or a fail under history "ccwuji" on a record whose "g7_failures" is
    missing or empty, refused before anything moves (SPEC v5.5 §11 "A fail that names no failure"), 3 publish
    refused (base moved, or a member sent back, withdrawn or reworked after it landed) or the finish of a published
    landing refused (above), 5 refused: among them a pass on a record marked "g7_check_again" unless g7-run ran its steps and none
    failed ("g7_failed" == []); it publishes nothing and leaves the record waiting (_check_rerun).

    The change is optional: given, it must be a change that waits, or resolve to the commit one landed; omitted, the
    verdict is on whatever waits. On a batch (SPEC v5.5 §8) the verdict covers every member: the slow-tests flag is
    raised once, naming every member; fail is fail_batch (with no member failing, under history "ccwuji" the
    base run decides, off_path_failure, and with one failing the rest wait for a full G7; under jj only when a member went back and g7-run recorded a failed
    compile step do the members left wait for a rerun of the failed compile steps before G8, once: a record already
    re-checked publishes the rest at once; else they publish at once), pass is publish_batch; a pass first
    reads the review again (unapproved_members): a single landing sent back, withdrawn or reworked after it landed is refused
    with base unmoved, and a batch member so found leaves with its set partners while the rest land again and publish
    (under history "ccwuji" they wait for a full G7: reland_rest).
    The verdict holds the landing lock; a publish's zone moves run after it is released, before the command returns
    (moves_after_lock). The first
    move failure is raised after the rest ran: exit 1 for a jj, value or OS error (move_published_zones), else the
    error itself; the publish stands."""
    what = "land-verdict" if a.change is None else f"land-verdict {a.change}"
    host.require_v55("land-verdict", team)
    with host.moves_after_lock(team), host.Lock(team):
        cfg = host.jj_config(team)
        path = team.dir / host.LANDING_FILE
        if not path.is_file():
            host.die(f"{what}: no landing waits for a verdict")
        rec = host.json.loads(path.read_text())
        if a.verdict == "fail" and not a.failure:
            host.die(f'{what} fail: give the failures with --failure "<file:line what>"', host.CONFLICT)
        if a.verdict == "pass":
            _check_rerun(what, rec)
        with host.jj_failures(what):
            if a.change is not None:
                _check_waits(team, what, a.change, rec, cfg)
            if a.verdict == "fail" and not rec.get("g7_failures") and host.codeteam_jj.history() == "ccwuji":
                host.die(f"{what} fail: G7's record names no failure by test; run g7-run, then give the verdict again",
                         host.CONFLICT)
            folder = host.integration_folder(team, cfg)
            published = host.wuji_published(team, rec, what) if a.verdict == "pass" else None
            if published:
                if "batch" in rec:
                    host.publish_batch(team, rec, folder, cfg, published=published)
                else:
                    host.publish_landing(team, rec["change_id"] if a.change is None else a.change, rec, folder, cfg,
                                         published=published)
                return
            host.g7_slow_tests(team, folder, rec)
            if "g7_no_checks" in rec and (a.verdict == "pass" or host.codeteam_jj.history() == "ccwuji"):
                host.commit_g7_receipts(team, rec, folder, cfg)
            else:
                host.drop_docs_rebuild(rec, folder, cfg)
            if "batch" in rec:
                if a.verdict == "fail":
                    host.fail_batch(team, rec, folder, a.failure, cfg)
                else:
                    host.publish_batch(team, rec, folder, cfg, g7_passed=True)
                return
            if a.verdict == "fail":
                host.fail_landing(team, rec, folder, a.failure, cfg)
            else:
                host.publish_landing(team, rec["change_id"] if a.change is None else a.change, rec, folder, cfg,
                                     g7_passed=True)


def _check_waits(team: Team, what: str, change: str, rec: dict, cfg: Path) -> None:
    """Refuse a named change that is not one of the changes waiting by its change ID, and does not resolve to the
    commit one of them landed."""
    members = host.landing_members(rec)
    ids = [member["change_id"] for member in members]
    if change in ids or (host.codeteam_jj.resolve_revision(team.repo, change, config=cfg)[1]
                         in {member.get("commit") for member in members}):
        return
    host.die(f"{what}: {change} is not {'the change' if len(ids) == 1 else 'a change'} waiting ({', '.join(ids)})")


def _check_rerun(what: str, rec: dict) -> None:
    """Refuse a pass on a record whose failed compile steps wait to run once more (SPEC v5.5 §8 step 3), unless g7-run
    ran them and none failed."""
    if rec.get("g7_check_again") and rec.get("g7_failed") != []:
        host.die(f"{what} pass: the failed compile steps wait to run once more; run g7-run, then pass, or give fail "
                 'with the failures (--failure "<file:line what>")')
