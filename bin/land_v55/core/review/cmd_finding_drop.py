# cmd_finding_drop: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def cmd_finding_drop(team, a):
    """Drop an open finding (or a slow-tests follow-up, slow#N), and withdraw the finding's FIX-FORWARD requests
    whose turn v2 has not run yet."""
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
    _withdraw_fix_forward(team, a.id)


def _withdraw_fix_forward(team, fid):
    """One `codeteam2 drop` of the message ids Team.notify logged for this finding's FIX-FORWARD posts; v2 reports a
    message delivered and past its turn as not dropped and leaves it. The trailing " |" keeps X#1 from matching X#10.
    say prints one id (#42) or, for several targets, #44,45; a broadcast's range (#1..#9) has no ids to take.
    This stands in for re-reading a finding's state before its post (Orc #14051), with three limits: messages posted
    before notify logged them are not withdrawn; a drop within seconds of a post can miss its id, since notify's say
    runs in the background and may not have written the log yet; and fix-forward-sent.log is never trimmed."""
    try:
        lines = (team.dir / "fix-forward-sent.log").read_text().splitlines()
    except FileNotFoundError:
        return
    ids = list(dict.fromkeys(i for line in lines if f"FIX-FORWARD {fid} |" in line
                             for m in re.finditer(r"\| #([\d,]+) \|", line) for i in m.group(1).split(",")))
    if not ids:
        return
    tmpl = team.c("withdraw", f"{HERE.parent / 'v2' / 'bin' / 'codeteam2'} drop {{manifest}} {{ids}} --note {{note}}")
    spawn(tmpl.format(manifest=shlex.quote(str(team.manifest)), ids=" ".join(shlex.quote(i) for i in ids),
                      note=shlex.quote(f"finding {fid} dropped")))
