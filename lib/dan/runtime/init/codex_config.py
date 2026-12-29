from __future__ import annotations

import tomllib
from collections.abc import Iterable
from pathlib import Path

from dan.manifest.serialize_toml import serialize_toml


def codex_config(original: bytes, approved: bytes, team: str, projects: Iterable[Path]) -> bytes:
    config = tomllib.loads(original.decode())
    approval = tomllib.loads(approved.decode())
    plugin = f"ccdan@dan-{team}"
    trusted = {str(path): {"trust_level": "trusted"} for path in projects}
    _refuse_changes(config, approval, plugin, trusted)
    prefix = f"{plugin}:"
    state = {name: entry for name, entry in config.get("hooks", {}).get("state", {}).items()
             if not name.startswith(prefix)}
    state |= {name: entry for name, entry in approval.get("hooks", {}).get("state", {}).items()
              if name.startswith(prefix)}
    if state:
        config["hooks"] = {"state": state}
    if "tui" in approval:
        config["tui"] = config.get("tui", {}) | approval["tui"]
    config["projects"] = config.get("projects", {}) | trusted
    return serialize_toml(config)


def _refuse_changes(config: dict, approval: dict, plugin: str, trusted: dict) -> None:
    for table in (config, approval):
        if set(table.get("hooks", {})) - {"state"}:
            raise ValueError("Codex config: only hooks.state is allowed under [hooks]")
    allowed = {"plugins": {plugin: {"enabled": True}}, "projects": trusted}
    for key, value in approval.items():
        if key in ("hooks", "tui"):
            continue
        if key in allowed:
            current = config.get(key, {})
            changed = [name for name, entry in value.items()
                       if entry != current.get(name) and entry != allowed[key].get(name)]
        else:
            changed = [] if config.get(key) == value else [key]
        if changed:
            raise ValueError(f"Codex approval profile would change {key}: {', '.join(changed)}")
