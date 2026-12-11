# load_findings: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def load_findings(team, f):
    try:
        return json.loads(findings_path(team, f).read_text())
    except (OSError, ValueError):
        return []
