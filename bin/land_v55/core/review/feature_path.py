# feature_path: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

# features: land/features/<feature>.json

def feature_path(team, f):
    return team.dir / "features" / f"{safe(f)}.json"
