from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def cmd_land_verdict(team, a):
    """G7: Nagatha's verdict on the waiting landing. fail puts integration back on base and sends the squash back to
    its zone; pass publishes (G8) and runs §9. Either verdict first flags G7 tests that ran over the slow-tests
    limit (g7_slow_tests), which never holds the verdict. Exit 0 done, 2 a fail without failures, 3 publish refused,
    5 refused."""
    host.require_v55("land-verdict", team)
    with host.Lock(team):
        cfg = host.jj_config(team)
        path = team.dir / host.LANDING_FILE
        if not path.is_file():
            host.die(f"land-verdict {a.change}: no landing waits for a verdict")
        rec = host.json.loads(path.read_text())
        if a.verdict == "fail" and not a.failure:
            host.die(f'land-verdict {a.change} fail: give the failures with --failure "<file:line what>"', host.CONFLICT)
        with host.jj_failures(f"land-verdict {a.change}"):
            if (a.change != rec["change_id"]
                    and host.codeteam_jj.resolve_revision(team.repo, a.change, config=cfg)[0] != rec["change_id"]):
                host.die(f"land-verdict {a.change}: {a.change} is not the change waiting ({rec['change_id']})")
            folder = host.integration_folder(team, cfg)
            host.g7_slow_tests(team, folder, rec)
            if a.verdict == "fail":
                host.fail_landing(team, rec, folder, a.failure, cfg)
            else:
                host.publish_landing(team, a.change, rec, folder, cfg)
