import json, os

def ladders(ctx):
    for p in (ctx.expand(ctx.env.get("CODETEAM_EFFORT_LADDERS", "")),
              os.path.join(ctx.expand(ctx.env.get("CLAUDE_PROJECT_DIR", ctx.cwd)), ".claude", "hooks", "effort-ladders.json")):
        if p and ctx.ports.files.exists(p):
            return json.loads(ctx.ports.files.read_text(p))
    return {}
