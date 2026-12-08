# stage2_steps: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def stage2_steps(team: Team, rec: dict, steps: list[tuple[str, str]], group: str, *, concurrent: bool = True,
                 kind: str | None = None, zone: str | None = None) -> bool:
    """Persist the batch in submission order, including failures, before returning its gate result. Its rows carry
    kind, else group, as "group" (D486); the steps run in group's environment. Committed files the batch changed are
    restored as committed (restore_build_changes). A step whose output reports a full disk or
    a compile cache error is named as an infrastructure stop; the land still exits 3, as SPEC v5.4 Stage 2 step 7
    says (D402, D406). zone: the zone the steps test, when they are its zone tests; a step of its that selected no
    check fails when the zone holds an integration test file in the tree (no_check_judge)."""
    results = []
    before = changed_tracked(rec["tree"])
    judge = no_check_judge(team, lambda name: zone, lambda: tree_files(team, rec["tree"]), results.append)
    ok, lines = run_steps(rec["tree"], steps, team_env(team, group), concurrent=concurrent, on_result=judge)
    order = {name: i for i, (name, _) in enumerate(steps)}
    results.sort(key=lambda result: order[result["name"]])
    rec.setdefault("stage2", []).extend(stage2_record(results, kind or group))
    team.save_wo(rec)
    print("\n".join(lines))
    for stopper, notice in STOP_NOTICES.items():
        stopped = [result["name"] for result in results if result.get("stopped_by") == stopper]
        if stopped:
            print(notice.format(steps=", ".join(stopped)), flush=True)
    stale = made_stale(team, rec, restore_build_changes(rec, before))
    if stale:
        rec["stage2"].append({"step": "committed lock files current", "result": "fail", "seconds": 0.0,
                              "group": kind or group})
        team.save_wo(rec)
        print(f"FAIL {rec['wo']}: its build rewrote {', '.join(stale)}, which this work order made stale: it changes "
              f"the manifest that feeds it ({', '.join(sorted({LOCK_MANIFESTS[os.path.basename(f)] for f in stale}))}). "
              "Commit the regenerated file with this work order, or, when another zone owns it, land with that zone's "
              "work order as a set; then run land again.", flush=True)
        return False
    return ok
