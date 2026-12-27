"""The commands that clear the whole-run guard after a whole FAIL of a DIR, or [] when the guard does not hold."""
import shlex
from pathlib import Path

from dan.paths.env_name import env_name
from dan.zone._failed_test_files import _failed_test_files
from dan.zone._key_env import _key_env
from dan.zone._key_groups import _key_groups
from dan.zone._key_parts import _key_parts
from dan.zone.cargo_runnable_paths import cargo_runnable_paths
from dan.zone.lane_whole_unlocked import lane_whole_unlocked
from dan.zone.storage import is_dir


def _key_group(key: str) -> str:
    """The test group a key runs: its test-group= value, else its group= value, else unit."""
    words = key.split()
    for prefix in ("test-group=", "group="):
        value = next((w[len(prefix):] for w in words if w.startswith(prefix)), None)
        if value is not None:
            return value
    return "unit"


def _other_kind(root: Path, p: str, group: str, kinds: bool, *, ports) -> bool:
    """Whether pytest path p (a folder or a .py file) has a named folder kind other than group (a folder's own kind
    counts). In kinds mode an unnamed .py file counts too when group is not unit: there it runs only when its markers
    keep it. Any other path (a script) is never other-kind, since a PYTEST_ARGS=-x run skips scripts and so could not
    stand in for its own run."""
    folder = is_dir(root / p, ports=ports)
    if not folder and not p.endswith(".py"):
        return False
    kind = ports.rules.folder_kind(p + "/x" if folder else p)
    if kind is None:
        return kinds and group != "unit" and not folder
    return kind != group


def _commands(root: Path, key: str, d: str, paths: set[str], nested: dict[str, tuple[str, str]], *, ports) -> list[str]:
    group = _key_group(key)
    kinds = f"env:{env_name('CODETEAM_KINDS_BY_NAME')}=1" in key.split()
    other = {p for p in paths if _other_kind(root, p, group, kinds, ports=ports)}
    prefix = f"{_key_env(key)}make zone-test-one DIR="
    lines = {prefix + p for p in (paths - other if kinds else paths)}
    for target, filt in nested.values():
        lines.add(prefix + target + (f" CARGO_TEST_ARGS={shlex.quote(filt)}" if filt else ""))
    return sorted(lines) + ([f"{prefix}{d} PYTEST_ARGS=-x"] if other else [])


def whole_rerun_clears(root: Path, key: str, d: str, rec: dict, *, ports) -> list[str]:
    """Return sorted clearing commands, or [] when no runnable failure holds the guard.
    Nested Rust failures require the root Makefile and run by target and module.
    Other-kind pytest paths add a final -x run instead of their own command in kinds mode.
    """
    d = ports.rules.lane_rel_path(d, root)
    files = rec.get("failing_files") or []
    failed = _failed_test_files(root, key, d, rec, ports=ports)
    tail = [*(rec.get("tail") or []), *files]
    named, nested = cargo_runnable_paths(
        root, d, ports.rules.lane_tail_paths(tail, root) if failed is None else failed, ports=ports
    )
    if not named:
        return []
    unlock_rec = {**rec, "tail": tail}
    if failed is not None:
        unlock_rec.update(tail=sorted(named), failing_files=[*named, *files])
    if lane_whole_unlocked(root, key, d, unlock_rec, _key_parts, _key_groups, ports=ports):
        return []
    return _commands(root, key, d, named - nested.keys(), nested, ports=ports)
