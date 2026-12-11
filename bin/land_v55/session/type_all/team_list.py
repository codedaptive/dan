host: object  # set by bin/codeteam-type-all before this file runs: its globals, read at call time


def team_list(names):
    out = []
    for m in sorted((host.HOME / "teams").glob("*.toml")):
        if names and m.stem not in names:
            continue
        try:
            t = host.Team(str(m))
        except SystemExit:
            continue
        if not (t.dir / "up").exists() or (t.dir / "down").exists() or t.halted():
            continue
        out.append(t)
    return out
