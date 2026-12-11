# find_finding: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def find_finding(team, fid):
    f = fid.rsplit("#", 1)[0]
    return next((x for x in load_findings(team, f) if x["id"] == fid), None)
