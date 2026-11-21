# check_and_queue: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def check_and_queue(team: Team, a, names: list[str]) -> None:
    members = checked_members(team, names)
    try:
        base = out(team.repo, "rev-parse", team.integration)
        merge_checked_base(team, members[0][0], base, members[0][1], test=len(members) == 1)
        for rec, _ in members:
            rec.update(base=base, tip=out(rec["tree"], "rev-parse", "HEAD"), files=changed_files(rec["tree"], own_base(team, rec["tree"])))
        zones, reached = check_combined_members(team, members, base)
        rows = members[0][0].get("stage2") or []
        flag = slow_tests_flag(rows)
        queued = now()
        label = stamp_members(team, a, members, names, zones, reached, flag,
                              test_run_s(rows, is_test_step, step_run_seconds))
    finally:
        for rec, _ in members:
            team.save_wo(rec)
    first = members[0][0]
    files = sum((rec["files"] for rec, _ in members), [])
    note, entry = stage2_entry(team, a.wo, members, base, zones, queued, label)
    with Lock(team):
        requests = queue_stage3(team, [rec for rec, _ in members], entry, queued)
    for reviewer, items in requests.items():
        team.notify(reviewer, "REQUEST", stage3_request(team, items))
    # The follow-up's zone needs the work order's own zone and the files the set changed (D548).
    report_slow_tests(team, flag, ", ".join(names), "Stage 2",
                      {"wo": a.wo, "zone": first["zone"], "stage": 2, "commit": first["tip"]}, files)
    print(f"queued {', '.join(names)}; reach: {', '.join(reached)}; Stage 2 passed{note}; review: {entry['review']}")
