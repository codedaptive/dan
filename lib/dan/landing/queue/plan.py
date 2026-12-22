import fnmatch
import shlex
from collections.abc import Iterable
from pathlib import Path

from dan.landing.landing.workspace import default_check
from dan.landing.shared.commands import run
from dan.ports.landing import LandingPorts
from dan.zone.plan import REPO_TEST_NOT_SCRIPTS
from dan.zone.storage import is_file
from dan.zone.zone_python import zone_python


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


def repo_test_steps(tree: str | Path, folder: str, group: str, cls: str, zone_tool: str, files: list[str] | None=None, docs: tuple[str, ...]=('.md',), *, ports: LandingPorts) -> list[tuple[str, str]]:
    """One queued step that runs the folder's top-level .py and .sh scripts (the pytest ones through pytest). files,
    what the landing changed, keeps only the scripts that reach a changed file (reaching_tests; D491): a narrowed set
    names its pytest files instead of the folder, and its record key ends ` only=<names>`; no script reaching one, no
    step. None, or a selection of every script, runs the whole folder."""
    path = Path(tree) / folder
    if not ports.files.is_dir(path):
        return []
    scripts = sorted(p.name for p in [*ports.files.glob(path, "*.py"), *ports.files.glob(path, "*.sh")]
                     if is_file(p, ports=ports) and p.name not in REPO_TEST_NOT_SCRIPTS)
    selected = None if files is None else ports.reaching_tests(tree, folder, files, docs)
    chosen = scripts if selected is None else [name for name in scripts if str(Path(folder) / name) in selected]
    narrowed = chosen != scripts
    pytest_files = [name for name in chosen
                    if fnmatch.fnmatch(name, "test_*.py") or fnmatch.fnmatch(name, "*_test.py")]
    pytest_args = " ".join(shlex.quote(str(Path(folder) / name)) for name in pytest_files) if narrowed \
        else shlex.quote(folder)
    python = shlex.quote(zone_python(ports.environment()))
    commands = [f"{python} -m pytest -q {pytest_args}"] if pytest_files else []
    commands.extend(f"{python if name.endswith('.py') else 'sh'} {shlex.quote(str(Path(folder) / name))}"
                    for name in chosen if name not in pytest_files)
    if not commands:
        return []
    inner = "rc=0; " + "; ".join(f"{command} || rc=1" for command in commands) + "; exit $rc"
    key = f"repo {folder} test-group={group}" + (f" only={','.join(chosen)}" if narrowed else "")
    return [(f"{group} tests ({folder})", f"{shlex.quote(zone_tool)} job submit --class {cls} --wait 0 --key "
             f"{shlex.quote(key)} -- sh -c {shlex.quote(inner)}")]


def repo_integration_steps(tree: str | Path, folder: str, cls: str, zone_tool: str, files: list[str] | None=None, docs: tuple[str, ...]=('.md',), *, ports: LandingPorts) -> list[tuple[str, str]]:
    if files is None:
        return repo_test_steps(tree, folder, "integration", cls, zone_tool, ports=ports)
    return repo_test_steps(tree, folder, "integration", cls, zone_tool, files=files, docs=docs, ports=ports)
