import fnmatch
import shlex
from collections.abc import Iterable
from pathlib import Path

from dan.landing.landing.workspace import default_check
from dan.landing.shared.commands import run
from dan.landing.shared.slot_run import SlotRun
from dan.landing.shared.slot_tool_until_buildq import SlotToolUntilBuildq
from dan.paths.moves import folder_kind
from dan.ports.landing import LandingPorts
from dan.zone.plan import REPO_TEST_NOT_SCRIPTS, TEST_ONE_SKIP_DIRS
from dan.zone.storage import is_file


def make_has_check(returncode: int, stderr: str) -> bool:
    return returncode == 0 or "No rule to make target" not in stderr


def has_zone_check(check_cmd: str, make_check: bool) -> bool:
    return bool(check_cmd) or make_check


def zone_check_steps(zone_dirs: dict[str, list[str]], zones: Iterable[str], zone_tool: str,
                     check_cmd: str) -> list[tuple[str, str]]:
    steps, emitted = [], set()
    for zone in zones:
        for folder in zone_dirs.get(zone, []):
            if folder in emitted:
                continue
            emitted.add(folder)
            # Enable checks despite team_env's test default and pin the command so inherited values cannot select it.
            steps.append((f"compile {zone} ({folder})",
                          f"ZONE_CHECK=1 ZONE_CHECK_CMD={shlex.quote(check_cmd)} "
                          f"{shlex.quote(zone_tool)} check {shlex.quote(folder)}"))
    return steps


def compile_steps(team, tree: str | Path, zones: Iterable[str], *, ports: LandingPorts) -> list[tuple[str, str]]:
    steps = []
    check = team.c("check", None)
    if check != "":
        slot = ports.check_slot_steps(team, tree, zones)
        if slot is not None:
            steps.extend(slot)
        else:
            check = default_check(ports, team, tree) if check is None else check
            if check:
                steps.append(("type check", check))
    gates = team.c("gates", None)
    if gates is None and run(ports, tree, "make", "-n", "check-gates", check=False).returncode == 0:
        gates = "make --no-print-directory check-gates BASE={integration}"
    if gates:
        steps.append(("repo gates", gates.replace("{integration}", team.integration).replace("{target}", team.integration)))
    return steps


def _repo_pytest_files(path: Path, ports: LandingPorts) -> Iterable[str]:
    for p in ports.files.walk_files(path):
        if not (fnmatch.fnmatch(p.name, "test_*.py") or fnmatch.fnmatch(p.name, "*_test.py")):
            continue
        rel = p.relative_to(path)
        if not any(part.startswith(".") or part in TEST_ONE_SKIP_DIRS for part in rel.parent.parts):
            yield rel.as_posix()


def _repo_candidates(path: Path, ports: LandingPorts) -> tuple[set[str], set[str]]:
    scripts = {p.name for p in [*ports.files.glob(path, "*.py"), *ports.files.glob(path, "*.sh")]
               if is_file(p, ports=ports) and p.name not in REPO_TEST_NOT_SCRIPTS}
    pytest_files = set(_repo_pytest_files(path, ports))
    return scripts | pytest_files, pytest_files


def _repo_commands(folder: str, chosen: list[str], all_pytest: set[str]) -> list[str]:
    pytest_files = [name for name in chosen if name in all_pytest]
    commands = []
    if pytest_files:
        args = shlex.quote(folder) if len(pytest_files) == len(all_pytest) else shlex.join(
            str(Path(folder) / name) for name in pytest_files)
        commands.append(f"python3 -m pytest -q {args}")
    commands.extend(f"{'python3' if name.endswith('.py') else 'sh'} {shlex.quote(str(Path(folder) / name))}"
                    for name in chosen if name not in all_pytest)
    return commands


def repo_test_steps(tree: str | Path, folder: str, group: str, cls: str, zone_tool: str, files: list[str] | None=None, docs: tuple[str, ...]=('.md',), *, ports: LandingPorts) -> list[tuple[str, str]]:
    path = Path(tree) / folder
    if not ports.files.is_dir(path):
        return []
    candidates, all_pytest = _repo_candidates(path, ports)
    scripts = sorted(name for name in candidates if (folder_kind(str(Path(folder) / name)) or "unit") == group)
    if not scripts:
        return []
    selected = None if files is None else ports.reaching_tests(tree, folder, files, docs)
    top = [name for name in scripts if "/" not in name]
    reached_top = top if selected is None else [name for name in top if str(Path(folder) / name) in selected]
    narrowed = selected is not None and (not top or reached_top != top)
    chosen = reached_top if narrowed else scripts
    if not chosen:
        return []
    commands = _repo_commands(folder, chosen, all_pytest)
    inner = "rc=0; " + "; ".join(f"{command} || rc=1" for command in commands) + "; exit $rc"
    key = f"repo {folder} test-group={group}" + (f" only={','.join(chosen)}" if narrowed else "")
    cmd = (f"{shlex.quote(zone_tool)} job submit --class {cls} --wait 0 --key "
           f"{shlex.quote(key)} -- sh -c {shlex.quote(inner)}")
    return [(f"{group} tests ({folder})", SlotRun.command(str(ports.here / SlotToolUntilBuildq.TOOL), cmd, cls))]


def repo_integration_steps(tree: str | Path, folder: str, cls: str, zone_tool: str, files: list[str] | None=None, docs: tuple[str, ...]=('.md',), *, ports: LandingPorts) -> list[tuple[str, str]]:
    if files is None:
        return repo_test_steps(tree, folder, "integration", cls, zone_tool, ports=ports)
    return repo_test_steps(tree, folder, "integration", cls, zone_tool, files=files, docs=docs, ports=ports)
