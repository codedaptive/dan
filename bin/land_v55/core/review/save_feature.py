# save_feature: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def save_feature(team, fr):
    p = feature_path(team, fr["feature"])
    p.parent.mkdir(exist_ok=True)
    p.write_text(json.dumps(fr, indent=1) + "\n")
