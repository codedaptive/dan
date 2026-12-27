"""Validation for landing reviews."""
import fnmatch
import json
import shlex
import sys
import threading
from pathlib import Path

from dan.landing.checks.proof import gate
from dan.landing.landing.outcomes import step_lines
from dan.landing.landing.steps import run_steps
from dan.landing.landing.workspace import team_env
from dan.manifest.landing import jin2
from dan.paths.env_name import env_name
from dan.ports.files import Files
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.zone.zone_python import zone_python


def folder_at_once(tree: str | Path, folder: str, group: str, *, ports: LandingPorts) -> list[tuple[str, str]]:
    """One step running the folder's top-level .py and .sh scripts (not conftest.py or __init__.py), each as its own
    process, at most the configured CPU count at a time, with CCDAN_TEST_GROUP and GROUP set to group; none, no step (SPEC-tatertot-stage6 6.3)."""
    path = Path(tree) / folder
    if not ports.files.is_dir(path):
        return []
    names = sorted(p.name for p in [*ports.files.glob(path, "*.py"), *ports.files.glob(path, "*.sh")]
                   if regular_file(ports.files, p) and p.name not in ("conftest.py", "__init__.py"))
    if not names:
        return []

    python = zone_python(ports.environment())

    def argv(name: str) -> list[str]:
        script = str(Path(folder) / name)
        if fnmatch.fnmatch(name, "test_*.py") or fnmatch.fnmatch(name, "*_test.py"):
            return [python, "-m", "pytest", "-q", script]
        return [python if name.endswith(".py") else "sh", script]

    runs = json.dumps([[str(Path(folder) / name), argv(name)] for name in names])
    command = f"{shlex.quote(python)} -c {shlex.quote(ports.runner)} {ports.parallelism} {shlex.quote(runs)}"
    return [(f"{group} tests ({folder})",
             (f"{env_name('CODETEAM_TEST_GROUP')}={shlex.quote(group)} GROUP={shlex.quote(group)} "
             f"{shlex.quote(str(ports.bin_dir / 'zone-tool'))} test --key {shlex.quote(f'validate {folder} test-group={group}')}"
             f" -- sh -c {shlex.quote(command)}"))]


def run_with_heartbeat(tree: Path, steps: list[tuple[str, str]], env: dict[str, str], interval: float,
                       stop: threading.Event, *, ports: LandingPorts, team: Team | None = None) -> bool:
    """Run the steps, flushing each one's summary as it ends and a `waiting:` line every interval while any is pending.

    land-check kills the suite when its log stops growing for CCDAN_HANG_WINDOW and its process tree is idle. A
    step (one `zone-tool test` run, in the suite's process tree) prints only `done:` lines until its scripts end, and
    its output reaches the log only when the step ends, so a long step would look hung without the heartbeat. Its lines
    start with `waiting:` and so never match validation_tests' step pattern."""
    pending = [name for name, _ in steps]
    lock = threading.Lock()

    def finished(result: dict) -> None:
        with lock:
            pending.remove(result["name"])
            print("\n".join(step_lines(result)), flush=True)

    started = ports.clock.monotonic()
    initial = True

    def beat() -> None:
        nonlocal initial
        if initial:
            initial = False
            return
        with lock:
            if pending and not stop.is_set():
                elapsed = ports.clock.monotonic() - started
                print(f"waiting: {', '.join(pending)} ({elapsed:.0f} s)", flush=True)

    with ports.clock.periodic(interval, beat):
        try:
            ok, _ = run_steps(ports, tree, steps, env, on_result=finished,
                              **({"team": team} if team is not None else {}))
        finally:
            stop.set()
    return ok


def cmd_validate_suite(team, a, *, ports: LandingPorts) -> None:
    """Run the repo's integration (RIT) and validation folders side by side: SPEC-tatertot-stage6 6.3, the RITs and the
    drive, not each zone's own tests. With --only, run just the named steps (a load failure's rerun alone,
    rerun_alone; SPEC v5.5 Stage 7 step 5, creator #7311); exit 1 before running anything when a name matches no
    step."""
    if jin2(team.m):
        raise SystemExit(1 if gate(ports, team, ports.cwd(), level="rit")["exit"] else 0)
    tree = ports.cwd()
    integration = team.c("integration_tests", "tests/integration")
    validation = team.c("validation_tests", "tests/validation")
    steps = folder_at_once(tree, integration, "integration", ports=ports) + folder_at_once(tree, validation, "validation", ports=ports)
    if only := getattr(a, "only", None):
        if missing := [name for name in only if name not in {step[0] for step in steps}]:
            print(f"validate-suite: no step named {', '.join(missing)}")
            sys.exit(1)
        steps = [step for step in steps if step[0] in only]
    if not steps:
        print(f"validate-suite: nothing selected: no .py or .sh script in {integration} or {validation}")
        sys.exit(8)
    window = float(ports.hang_window)
    ok = run_with_heartbeat(tree, steps, team_env(ports, team, "validation"), window / 4, threading.Event(),
                            ports=ports, team=team)
    sys.exit(0 if ok else 1)


def regular_file(files: Files, path: Path) -> bool:
    try:
        return files.info(path).is_file
    except OSError:
        return False
