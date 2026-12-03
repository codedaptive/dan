"""A by-file test on a ccjin team: one `ccjin run -- <command>` for that file alone (ccjin_file_run)."""
from collections.abc import Mapping
import os
from pathlib import Path
from typing import Callable

from zone_tool.ccjin_exit import NO_VERDICT
from zone_tool.ccjin_run_printed import ccjin_run_printed
from zone_tool.zone_python import zone_python


def ccjin_file_run(root: Path, target: str, group: str, call: Callable[[Path, list[str]], dict],
                   environ: Mapping[str, str]) -> tuple[int, bool]:
    """(rc, made) for the existing file target, run alone, so no check whose covers reach it runs whole. The command
    by its name: a test_*.py or *_test.py file through pytest, another .py file by the interpreter (zone_python), a
    .sh file by bash; any other file prints one line and gives NO_VERDICT with no call.
    CODETEAM_TEST_GROUP (group) and PYTHONDONTWRITEBYTECODE=1 reach the command through this process's environment,
    set for the call only and restored after (unset again when they were unset): the command starts with its
    interpreter, since ccjin files a command that starts with `env` as kind command with no tests.
    ccjin_run_printed prints and makes the one `ccjin run -- <command>` call. rc: exit 0 is 0, 1 is 1, any other
    exit NO_VERDICT; made: the check ran (`"answered": false`)."""
    name = Path(target).name
    python = zone_python(environ)
    if name.endswith(".py") and (name.startswith("test_") or name.endswith("_test.py")):
        command = [python, "-m", "pytest", "-q", "-p", "no:cacheprovider", "--rootdir=.", target]
    elif name.endswith(".py"):
        command = [python, target]
    elif name.endswith(".sh"):
        command = ["bash", target]
    else:
        print(f"test-one: {target}: a by-file run takes a .py or .sh file", flush=True)
        return NO_VERDICT, False
    values = {"CODETEAM_TEST_GROUP": group, "PYTHONDONTWRITEBYTECODE": "1"}
    previous = {key: os.environ.get(key) for key in values}
    os.environ.update(values)
    try:
        answer = ccjin_run_printed(root, ["--", *command], call)
    finally:
        for key, value in previous.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
    return {0: 0, 1: 1}.get(answer.get("exit"), NO_VERDICT), any(not c.get("answered") for c in answer.get("checks", []))
