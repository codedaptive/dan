import shlex
from collections.abc import Iterable
from pathlib import Path

from dan.landing.shared.group_of_path import group_of_path
from dan.landing.shared.slot_run import SlotRun
from dan.landing.shared.slot_tool_until_buildq import SlotToolUntilBuildq
from dan.paths.is_test_name import is_test_name
from dan.paths.nested_test_file import is_nested_test
from dan.ports.landing import LandingPorts
from dan.zone.plan import TEST_ONE_SKIP_DIRS
from dan.zone.storage import is_file


def make_has_check(returncode: int, stderr: str) -> bool:
    return returncode == 0 or "No rule to make target" not in stderr


def has_zone_check(check_cmd: str, make_check: bool) -> bool:
    return bool(check_cmd) or make_check


def _repo_pytest_files(path: Path, ports: LandingPorts) -> Iterable[str]:
    for p in ports.files.walk_files(path):
        rel = p.relative_to(path)
        if is_test_name(p.name) and (not rel.parent.parts or is_nested_test(rel.as_posix(), TEST_ONE_SKIP_DIRS)):
            yield rel.as_posix()


def _planned_files(path: Path, folder: str, group: str, ports: LandingPorts) -> tuple[set[str], set[str]]:
    scripts, pytest_scripts = set(), set()
    for kind, rel in ports.zone_tool().plan_legs(path, folder, False, group, False)[0]:
        name = Path(rel).relative_to(folder).as_posix()
        if kind != "py":
            scripts.add(name)
        elif is_file(path / name, ports=ports):
            pytest_scripts.add(name)
    return scripts, pytest_scripts


def _repo_commands(folder: str, chosen: list[str], all_pytest: set[str], pytest_scripts: set[str]) -> list[str]:
    named = [name for name in chosen if name in all_pytest]
    whole = named and len(named) == len(all_pytest) and not pytest_scripts.intersection(chosen)
    explicit = [name for name in chosen if name in pytest_scripts or (not whole and name in all_pytest)]
    args = [folder] * bool(whole) + [str(Path(folder) / name) for name in explicit]
    commands = [f"python3 -m pytest -q {shlex.join(args)}"] if args else []
    commands.extend(f"{'python3' if name.endswith('.py') else 'sh'} {shlex.quote(str(Path(folder) / name))}"
                    for name in chosen if name not in all_pytest | pytest_scripts)
    return commands


def repo_test_steps(tree: str | Path, folder: str, group: str, cls: str, zone_tool: str, files: list[str] | None=None, docs: tuple[str, ...]=('.md',), *, ports: LandingPorts) -> list[tuple[str, str]]:
    path = Path(tree) / folder
    if not ports.files.is_dir(path):
        return []
    planned, pytest_scripts = _planned_files(path, folder, group, ports)
    all_pytest = set(_repo_pytest_files(path, ports))
    scripts = sorted(name for name in planned | pytest_scripts | all_pytest
                     if group_of_path(str(Path(folder) / name)) == group)
    if not scripts:
        return []
    selected = None if files is None else ports.reaching_tests(tree, folder, files, docs)
    reached = scripts if selected is None else [name for name in scripts if str(Path(folder) / name) in selected]
    narrowed = reached != scripts
    chosen = reached if narrowed else scripts
    if not chosen:
        return []
    commands = _repo_commands(folder, chosen, all_pytest, pytest_scripts)
    inner = "rc=0; " + "; ".join(f"{command} || rc=1" for command in commands) + "; exit $rc"
    key = f"repo {folder} test-group={group}" + (f" only={','.join(chosen)}" if narrowed else "")
    cmd = (f"{shlex.quote(zone_tool)} job submit --class {cls} --wait 0 --key "
           f"{shlex.quote(key)} -- sh -c {shlex.quote(inner)}")
    return [(f"{group} tests ({folder})", SlotRun.command(str(ports.here / SlotToolUntilBuildq.TOOL), cmd, cls))]


def repo_integration_steps(tree: str | Path, folder: str, cls: str, zone_tool: str, files: list[str] | None=None, docs: tuple[str, ...]=('.md',), *, ports: LandingPorts) -> list[tuple[str, str]]:
    if files is None:
        return repo_test_steps(tree, folder, "integration", cls, zone_tool, ports=ports)
    return repo_test_steps(tree, folder, "integration", cls, zone_tool, files=files, docs=docs, ports=ports)
