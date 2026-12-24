"""Refuse a target that a whole-tree Jin proof cannot select."""
import re
import sys
from pathlib import Path

from dan.jin.argv import proof_level
from dan.ports.files import is_file
from dan.zone._zone_dir import _zone_dir
from dan.zone.is_repo_root import is_repo_root
from dan.zone.refused_text import refused_text


def ccjin_unselected(root: Path, target: str | None, *, ports) -> bool:
    if target is None or is_repo_root(root, target, ports=ports):
        return False
    path = ports.files.resolve(root / ports.expand(target))
    zone = root / _zone_dir(ports=ports)
    if path in (ports.files.resolve(zone), ports.files.resolve(zone / "rust")):
        return False
    level = _header_level(path, ports=ports)
    if level is None:
        base = ports.files.resolve(root)
        if path.is_relative_to(base) and "integration" in path.relative_to(base).parts:
            level = "zit"
        else:
            level = proof_level(root, ports.env)
    print(refused_text(f"ccjin prove selects no single file or folder, so it would not run {target}; "
                       f"run ccjin prove --level {level}"), file=sys.stderr)
    return True


def _header_level(path: Path, *, ports) -> str | None:
    if not is_file(ports.files, path):
        return None
    try:
        first = next(ports.files.lines(path, errors="replace"), "")
    except OSError:
        return None
    match = re.fullmatch(r"# codechi:test (\w+)\s*", first)
    return match[1] if match else None
