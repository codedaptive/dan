"""A private executable search path for an entry and its descendants."""
import ast
import os
from pathlib import Path
import sys


def tool_environment(home, *, history=False, plugin=False):
    tools = home / "tools"
    tools.mkdir()
    for name in ("python3", "bash"):
        (tools / name).symlink_to(sys.executable if name == "python3" else "/bin/bash")
    script = Path(__file__).with_name("tool_script.py").read_text()
    executable = tools / "tool"
    executable.write_text(f"#!{sys.executable} -S\n" + script)
    executable.chmod(0o700)
    for name in ("ps", "osascript", "git", "make", "xcodebuild", "swift", "launchctl", "herdr", "codegraph", "ccwuji",
                 "cat", "date", "dirname", "grep", "jq", "mkdir"):
        (tools / name).symlink_to(executable)
    # Cron and worktree entries prepend system directories. Keep their subprocess
    # searches inside the same PATH even when the entry builds a fresh environment.
    search = [str(tools)]
    setup = (
        "import os\n"
        "tools = os.path.dirname(__file__)\n"
        "os.get_exec_path = lambda env=None: [tools]\n")
    root = Path(__file__).resolve().parents[3]
    if history:
        # Wuji pins an absolute Git. Pin the disposable one before importing the entry.
        search.append(str(root / "lib"))
        setup += "from dan.paths import wuji\nwuji.GIT = os.path.join(tools, 'git')\n"
    if plugin:
        # The no-workspace message remains on the terminal for three seconds.
        search.append(str(root / "v2"))
        setup += ("from codeteam2.machine import machine\n"
                  "from dan.fakes.clock import FakeClock\n"
                  "machine.clock = FakeClock()\n")
    (tools / "sitecustomize.py").write_text(setup)
    return dict(PATH=str(tools), PYTHONPATH=os.pathsep.join(search), PYTHONPYCACHEPREFIX=sys.pycache_prefix,
                CODETEAM_HERDR_BIN=str(tools / "herdr"), HERDR_BIN_PATH=str(tools / "herdr"),
                CODETEAM_CODEGRAPH=str(tools / "codegraph"))


def calls(home, name):
    log = home / "tools" / (name + ".calls")
    return [ast.literal_eval(line) for line in log.read_text().splitlines()] if log.exists() else []
