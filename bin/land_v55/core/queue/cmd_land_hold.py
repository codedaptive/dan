# cmd_land_hold: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def cmd_land_hold(team, a):
    p = entry_path(team, a.wo) or die(f"{a.wo} is not queued")
    e = json.loads(p.read_text())
    e["hold"] = not e.get("hold")
    p.write_text(json.dumps(e, indent=1) + "\n")
    print(f"{a.wo}: {'held' if e['hold'] else 'released'}")
