from pathlib import Path


from dan.hooks.harness_guard.team_root import team_root


def harness_roots(ctx):
    roots = [ctx.CT_HOME, ctx.HOME / "dev_docs" / "simple-machines-docs" / "shared" / "agent_catalog",
             ctx.HOME / ".claude.json", ctx.HOME / ".claude" / "settings.json", ctx.HOME / ".claude" / "settings.local.json",
             ctx.HOME / ".claude" / "CLAUDE.md", ctx.HOME / ".claude" / "agents", ctx.HOME / ".claude" / "rules",
             ctx.HOME / ".claude" / "skills", ctx.HOME / ".claude" / "plugins", ctx.HOME / ".claude" / "hooks",
             ctx.HOME / ".config" / "herdr", ctx.HOME / ".config" / "cliproxy-home", ctx.HOME / ".local" / "bin"]
    tr = team_root(ctx)
    if tr:
        roots += [tr / "team" / "roles", tr / "team" / "claude", tr / "team" / "v2", tr / "team" / "launch",
                  tr / "team" / "HALTED", tr / "team" / "team.json"]
    out = []
    for r in roots:
        try:
            out.append(str(ctx.resolved(Path(r))))
        except OSError:
            out.append(str(r))
    return out
