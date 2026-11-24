from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def cmd_land_verdict(team, a):
    """G7: Nagatha's verdict on the waiting landing. fail, when the squash's changed lines lie on a failure's path,
    puts integration back on base, drops the squash's approval and sends the squash back to its zone, else
    publishes it (fail_landing); pass publishes (G8) and runs §9. Either verdict first flags G7 tests that ran over
    the slow-tests
    limit (g7_slow_tests), which never holds the verdict. Exit 0 done, 2 a fail without failures, 3 publish refused,
    5 refused.

    The change is optional: given, it must be a change that waits, or resolve to the commit one landed; omitted, the verdict is on whatever
    waits. On a batch (SPEC v5.5 §8) the verdict covers every member: the slow-tests flag is raised once, naming the
    first member; fail is fail_batch, pass is publish_batch."""
    what = "land-verdict" if a.change is None else f"land-verdict {a.change}"
    host.require_v55("land-verdict", team)
    with host.Lock(team):
        cfg = host.jj_config(team)
        path = team.dir / host.LANDING_FILE
        if not path.is_file():
            host.die(f"{what}: no landing waits for a verdict")
        rec = host.json.loads(path.read_text())
        if a.verdict == "fail" and not a.failure:
            host.die(f'{what} fail: give the failures with --failure "<file:line what>"', host.CONFLICT)
        with host.jj_failures(what):
            if a.change is not None:
                _check_waits(team, what, a.change, rec, cfg)
            folder = host.integration_folder(team, cfg)
            if "batch" in rec:
                host.g7_slow_tests(team, folder, {**rec, **host.landing_members(rec)[0]})
                if a.verdict == "fail":
                    host.fail_batch(team, rec, folder, a.failure, cfg)
                else:
                    host.publish_batch(team, rec, folder, cfg)
                return
            host.g7_slow_tests(team, folder, rec)
            if a.verdict == "fail":
                host.fail_landing(team, rec, folder, a.failure, cfg)
            else:
                host.publish_landing(team, rec["change_id"] if a.change is None else a.change, rec, folder, cfg)


def _check_waits(team: Team, what: str, change: str, rec: dict, cfg: Path) -> None:
    """Refuse a named change that is not one of the changes waiting by its change ID, and does not resolve to the
    commit one of them landed."""
    members = host.landing_members(rec)
    ids = [member["change_id"] for member in members]
    if change in ids or (host.codeteam_jj.resolve_revision(team.repo, change, config=cfg)[1]
                         in {member.get("commit") for member in members}):
        return
    host.die(f"{what}: {change} is not {'the change' if len(ids) == 1 else 'a change'} waiting ({', '.join(ids)})")
