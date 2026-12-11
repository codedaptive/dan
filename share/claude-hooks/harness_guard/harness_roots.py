from pathlib import Path

from harness_guard.config import CT_HOME, HOME
from harness_guard.team_root import team_root


def harness_roots():
    roots = [CT_HOME, HOME / "dev_docs" / "simple-machines-docs" / "shared" / "agent_catalog",
             HOME / ".claude.json", HOME / ".claude" / "settings.json", HOME / ".claude" / "settings.local.json",
             HOME / ".claude" / "CLAUDE.md", HOME / ".claude" / "agents", HOME / ".claude" / "rules",
             HOME / ".claude" / "skills", HOME / ".claude" / "plugins", HOME / ".claude" / "hooks",
             HOME / ".config" / "herdr", HOME / ".config" / "cliproxy-home", HOME / ".local" / "bin"]
    tr = team_root()
    if tr:
        roots += [tr / "team" / "roles", tr / "team" / "claude", tr / "team" / "v2", tr / "team" / "launch",
                  tr / "team" / "HALTED", tr / "team" / "team.json"]
    out = []
    for r in roots:
        try:
            out.append(str(Path(r).resolve()))
        except OSError:
            out.append(str(r))
    return out
