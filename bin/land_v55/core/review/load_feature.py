# load_feature: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def load_feature(team, f):
    try:
        return json.loads(feature_path(team, f).read_text())
    except (OSError, ValueError):
        return {"feature": f, "tagged": False, "done": False, "landed": [], "rounds": []}
