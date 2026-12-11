# entry_path: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def entry_path(team, wo):
    for p in entries(team):
        if wo in json.loads(p.read_text())["wos"]:
            return p
    return None
