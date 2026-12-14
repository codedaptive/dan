"""A by-file test on a ccjin team: one `ccjin run -- <command>` for that file alone (ccjin_file_run)."""
from collections.abc import Mapping
from pathlib import Path
from typing import Callable

from dan.zone.cargo_test_file_command import cargo_test_file_command
from dan.zone.ccjin_exit import NO_VERDICT
from dan.zone.ccjin_run_printed import ccjin_run_printed
from dan.zone.zone_python import zone_python


def _file_command(root: Path, target: str, python: str, *, ports) -> list[str] | None:
    name = Path(target).name
    if name.endswith(".py"):
        if name.startswith("test_") or name.endswith("_test.py"):
            return [python, "-m", "pytest", "-q", "-p", "no:cacheprovider", "--rootdir=.", target]
        return [python, target]
    if name.endswith(".sh"):
        return ["bash", target]
    return cargo_test_file_command(root, Path(target), ports=ports)


def ccjin_file_run(root: Path, target: str, group: str, call: Callable[[Path, list[str]], dict],
                   environ: Mapping[str, str], *, ports) -> int:
    """The rc for the existing file target, run alone, so no check whose covers reach it runs whole. The command
    by its name: a test_*.py or *_test.py file through pytest, another .py file by the interpreter (zone_python), a
    .sh file by bash, and a crate's tests/<name>.rs by the queued cargo test --test <name>. Any other file prints
    one line and gives NO_VERDICT with no call.
    CODETEAM_TEST_GROUP (group) and PYTHONDONTWRITEBYTECODE=1 reach the command through this process's environment,
    set for the call only and restored after (unset again when they were unset): the command starts with its
    interpreter, since ccjin files a command that starts with `env` as kind command with no tests.
    Return ccjin exit 0 or 1 unchanged, except that a cargo success with zero passes and zero failures gives
    NO_VERDICT, as does any other exit code."""
    command = _file_command(root, target, zone_python(environ), ports=ports)
    if command is None:
        print(f"test-one: {target}: a by-file run takes a .py or .sh file", flush=True)
        return NO_VERDICT
    values = {"CODETEAM_TEST_GROUP": group, "PYTHONDONTWRITEBYTECODE": "1"}
    previous = {key: ports.env.get(key) for key in values}
    ports.env.update(values)
    try:
        answer = ccjin_run_printed(root, ["--", *command], call)
    finally:
        for key, value in previous.items():
            if value is None:
                ports.env.pop(key, None)
            else:
                ports.env[key] = value
    match answer:
        case {"exit": 0, "checks": [{"tests": {"passed": 0, "failed": 0}}]} if target.endswith(".rs"):
            return NO_VERDICT
    return {0: 0, 1: 1}.get(answer.get("exit"), NO_VERDICT)
