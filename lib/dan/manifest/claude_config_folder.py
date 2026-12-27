from __future__ import annotations

from pathlib import Path


def claude_config_folder(exports, env, home, cwd) -> Path:
    value = (exports if "CLAUDE_CONFIG_DIR" in exports else env).get("CLAUDE_CONFIG_DIR")
    return Path(cwd) / value if value else Path(home) / ".claude"
