host: object  # set by bin/codeteam-check-manifests before this file runs: its globals, read at call time


def main(argv):
    teams = host.Path(argv[0]) if argv else host.HERE.parent / "teams"
    ct, cl = host.load("ct_check", host.HERE / "codeteam"), host.load("cl_check", host.HERE / "codeteam-land")
    bad = []
    for m in sorted(teams.glob("*.toml")):
        # history before both Teams: codeteam-land's Team reads `land` as a table, so `land = "x"` would trip it first.
        for what, read in (("TOML", lambda: host.tomllib.loads(m.read_text())),
                           ("history", lambda: _history(ct, cl, m)),
                           ("codeteam", lambda: ct.Team(str(m))),
                           ("codeteam-land", lambda: cl.Team(str(m), create=False))):
            try:
                read()
            except SystemExit as e:
                bad.append(f"{m.name} ({what}): {e}")
                break
            except Exception as e:
                bad.append(f"{m.name} ({what}): {type(e).__name__}: {e}")
                break
    for line in bad:
        print(f"FAIL {line}")
    print(f"manifests: {len(list(teams.glob('*.toml'))) - len(bad)} load, {len(bad)} do not")
    return 1 if bad else 0


def _history(ct, cl, m):
    """Raise shared's JjError carrying codeteam's history_problem text for manifest m, if it has one, so it prints as
    shared's refusal does."""
    if problem := ct.history_problem(m):
        raise cl.codeteam_jj.JjError(problem)
