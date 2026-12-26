import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from dan.ports.clock import Clock
from dan.ports.files import Files

_FLAG = "hasClaudeMdExternalIncludesApproved"


def _read_config(files: Files, config: Path) -> dict[str, Any] | None:
    if not files.exists(config):
        return {}
    try:
        cfg = json.loads(files.read_text(config))
    except ValueError:
        return None
    return cfg if isinstance(cfg, dict) else None


def _unset(cfg: dict[str, Any], approved: Sequence[str], withheld: Sequence[str]) -> tuple[list[str], list[str]]:
    projects = cfg.get("projects", {})
    return ([folder for folder in approved if not projects.get(folder, {}).get(_FLAG)],
            [folder for folder in withheld if _FLAG in projects.get(folder, {})])


def write_include_flag(files: Files, clock: Clock, config: Path, approved: Sequence[str],
                       withheld: Sequence[str]) -> list[str]:
    lines = []
    untouched = f"{config} is not a JSON object; left it untouched, so no include flags were written"
    missing = not files.exists(config)
    for _ in range(5):
        cfg = _read_config(files, config)
        if cfg is None:
            return [*lines, untouched]
        to_set, to_clear = _unset(cfg, approved, withheld)
        if not to_set and not to_clear:
            return lines
        projects = cfg.setdefault("projects", {})
        for folder in to_set:
            projects.setdefault(folder, {})[_FLAG] = True
        for folder in to_clear:
            projects[folder].pop(_FLAG, None)
        tmp = config.with_name(config.name + ".codeteam-tmp")
        files.write_text(tmp, json.dumps(cfg, indent=2))
        files.move_atomic(tmp, config)
        if missing:
            lines.append(f"created {config} with the include flag for {len(to_set)} folders")
            missing = False
        clock.sleep(1.5)
    cfg = _read_config(files, config)
    if cfg is None:
        return [*lines, untouched]
    to_set, to_clear = _unset(cfg, approved, withheld)
    if to_set or to_clear:
        lines.append(f"{len(to_set) + len(to_clear)} include flags still unset at {config} after retries")
    return lines
