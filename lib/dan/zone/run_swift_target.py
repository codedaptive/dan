import re
import shlex
from pathlib import Path

from dan.paths.env_name import env_name
from dan.zone.group_ran_none import tests_ran
from dan.zone.run_planned import NO_RUN
from dan.zone.run_stream_leg import stream_leg
from dan.zone.selection import child_environment


def run_swift_target(root: Path, target: str, package: str, names: tuple[str, ...], group: str, *, ports) -> int:
    """Run the named Swift test targets as one leg of their group; a run that executed no test is NO_RUN."""
    argv = [str(ports.root / "bin/swift"), "test", "--package-path", package, "--filter",
            rf"^(?:{'|'.join(map(re.escape, names))})[./]"]
    print(f"test-one: run GROUP={group} {shlex.join(argv)}", flush=True)
    rc, lines = stream_leg(argv, root, {**child_environment(ports.env), "GROUP": group, env_name("CODETEAM_TEST_GROUP"): group},
                           ports=ports)
    if rc:
        return 1
    if tests_ran(lines, ports=ports):
        return 0
    print(f"test-one: {target}: the {', '.join(names)} test target{'s' if len(names) > 1 else ''} ran no test", flush=True)
    return NO_RUN
