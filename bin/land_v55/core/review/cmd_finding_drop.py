# cmd_finding_drop: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def cmd_finding_drop(team, a):
    if re.fullmatch(r"slow#\d+", a.id):
        # R-26: a slow-tests follow-up judged not real is dropped like a finding, in slow-tests.json (D476).
        with FindingsLock(team):
            items = drop_slow(load_slow_tests(team), a.id, a.reason, os.environ.get("CODETEAM_SESSION", "?"), now())
            if items is None:
                die(f"no open slow-tests follow-up {a.id} ({slow_tests_path(team)})")
            save_record(slow_tests_path(team), items)
        print(f"{a.id}: dropped")
        return
    find_finding(team, a.id) or die(f"no finding {a.id}")
    update_finding(team, a.id, state="dropped", reason=a.reason, closed=now(),
                   dropped_by=os.environ.get("CODETEAM_SESSION", "?"))
    print(f"{a.id}: dropped")
