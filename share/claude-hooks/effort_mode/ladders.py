import json, os

def ladders():
    for p in (os.environ.get("CODETEAM_EFFORT_LADDERS"),
              os.path.join(os.environ.get("CLAUDE_PROJECT_DIR", "."), ".claude", "hooks", "effort-ladders.json")):
        if p and os.path.exists(p):
            return json.load(open(p))
    return {}
