# save_findings: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def save_findings(team, f, items):
    p = findings_path(team, f)
    tmp = p.with_name(f".{p.name}.tmp")
    tmp.write_text(json.dumps(items, indent=1) + "\n")
    os.replace(tmp, p)
