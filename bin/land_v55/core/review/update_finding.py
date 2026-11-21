# update_finding: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def update_finding(team, fid, **fields):
    f = fid.rsplit("#", 1)[0]
    with FindingsLock(team):
        items = load_findings(team, f)
        for x in items:
            if x["id"] == fid:
                x.update(fields)
        save_findings(team, f, items)
