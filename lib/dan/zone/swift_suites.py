"""Plan a named Swift suite without running SwiftPM or evaluating Package.swift."""
import re
import shlex
from dataclasses import dataclass
from pathlib import Path

from dan.paths.env_name import env_name
from dan.zone.group_ran_none import tests_ran
from dan.zone.narrowed_no_run import narrowed_no_run
from dan.zone.run_planned import stream_leg
from dan.zone.selection import child_environment
from dan.zone.storage import is_file, matches
from dan.zone.swift_targets import GROUP_FOLDERS, in_folder, swift_targets

COMMENTS = re.compile(r"//[^\n]*|/\*.*?\*/", re.DOTALL)


@dataclass(frozen=True)
class SwiftRun:
    group: str
    argv: tuple[str, ...]


def swift_plan(root: Path, target: str, *, ports) -> list[SwiftRun] | None:
    """None leaves the ordinary plan alone. An empty Swift plan is a filter miss.

    A package may declare its integration targets only when GROUP is integration.
    Read both sets of declarations and qualify each match so even an unconditional
    unit target with the same suite cannot run in the integration leg.
    """
    value = ports.env.get("SWIFT_TEST_ARGS", "")
    package = root / target
    manifest = package / "Package.swift"
    if "--filter" not in value or not is_file(manifest, ports=ports):
        return None
    try:
        args = shlex.split(value)
    except ValueError:
        return []
    if len(args) == 1 and args[0].startswith("--filter="):
        args = args[0].split("=", 1)
    if len(args) != 2 or args[0] != "--filter" or not args[1].isidentifier():
        return []
    suite = re.escape(args[1])
    declaration = re.compile(rf"\b(?:class|struct|enum|actor)\s+`?{suite}\b")
    runs = []
    for name, path in swift_targets(ports.files.read_text(manifest, errors="replace")):
        if not name:
            continue
        folder = path if path is not None else f"Tests/{name}"
        if Path(folder).is_absolute() or ".." in Path(folder).parts or in_folder(folder, GROUP_FOLDERS["validation"]):
            continue
        group = "integration" if in_folder(folder, GROUP_FOLDERS["integration"]) else "unit"
        for file in matches(package / folder, "**/*.swift", ports=ports):
            if group == "unit" and any(in_folder(file.relative_to(package).as_posix(), base)
                                       for base in GROUP_FOLDERS.values()):
                continue
            source = ports.files.read_text(file, errors="replace")
            if declaration.search(COMMENTS.sub(" ", source)):
                pattern = rf"^{re.escape(name)}[./]{suite}[./]"
                argv = (str(ports.root / "bin/swift"), "test", "--package-path", target, "--filter", pattern)
                runs.append(SwiftRun(group, argv))
                break
    return list(dict.fromkeys(runs))


def run_swift(runs: list[SwiftRun], root: Path, target: str, *, ports) -> int:
    """A gated or compiled-out suite can still leave SwiftPM reporting zero tests."""
    env = child_environment(ports.env)
    ran, failed = [], False
    for run in runs:
        child = {**env, "GROUP": run.group, env_name("CODETEAM_TEST_GROUP"): run.group}
        print(f"test-one: run GROUP={run.group} {shlex.join(run.argv)}", flush=True)
        rc, lines = stream_leg(list(run.argv), root, child, ports=ports)
        failed |= rc != 0
        if tests_ran(lines, ports=ports):
            ran.append(run)
    return 1 if failed else narrowed_no_run(ran, target, ports=ports) or 0
