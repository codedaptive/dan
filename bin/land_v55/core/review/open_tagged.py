# open_tagged: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def open_tagged(team, f):
    return [p.stem for p, rec in open_records(team) if rec.get("feature") == f]
