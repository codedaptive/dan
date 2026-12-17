# codechi:test rit
"""Run the actual entry files in a disposable team with no inherited session or queue."""
from contextlib import ExitStack
import fcntl
import json
import re
from pathlib import Path
import subprocess
import sys

import pytest

from entry_team import ROOT, entry_environment, entry_path

pytestmark = pytest.mark.program
GOLDEN = Path(__file__).with_name("golden")
HOOKS = ("agent-effort-guard.py", "effort-mode.py", "harness-guard.py", "provenance.py",
         "review-record.py", "shell-loop-guard.py", "worktree-create.py", "worktree-remove.py",
         "capture-metrics.sh", "gate-push.sh", "zone-guard.py")
COMMANDS = {
    "bin/codeteam-land": [
        "--help", *("w0.toml " + verb for verb in (
            "queue", "queue --waiting-on orc", "findings", "findings --json", "findings-count",
            "findings-count --json", "first-time --json", "layers --ref empty", "wo-hold", "docs-next",
            "drain-check --json", "show @", "would-merge @", "folder-widen absent --tree . --check",
            "backfill-wos --since 2026-01-01 --dry-run", "service status --help", "migrate plan",
        )),
    ],
    "bin/codeteam": [
        "--help", "status w0.toml", "branch-audit w0.toml", "seat-files w0.toml",
        "watch w0.toml orc --now", "plan-check w0.toml absent", "preflight-lookup", "wake w0.toml --plan",
        *(f"{verb} w0.toml --dry-run" for verb in (
            "init", "patrol", "sweep", "sweep-branches", "sweep-accepted", "teardown",
        )),
    ],
    "v2/bin/codeteam2": [
        "--help", "plugin --help", "deck --help", "status w0.toml", "watch w0.toml orc --now",
        "lists w0.toml", "lists w0.toml --milestones", "tail --help", "plugin questions", "plugin tail",
        "plugin board", "deck --json --threshold unknown=0",
    ],
    "bin/zone-tool": [
        "--help", "test-status", "covered", "jin-team", "ledger", "backlog", "changelog",
        "comment-review-due", "job status", "job wait 20260101-000000-000000 --max 0",
    ],
    "bin/codeteam-buildq": ["--once"],
    "bin/codeteam-watchdog": ["--help"],
    "bin/codeteam-statusline": ["--help", "questions.md"],
    "bin/codeteam-start": ["--help", "sample"],
    "bin/codeteam-stop": ["--help", "sample"],
    "bin/codeteam-continue": ["--help"],
    "bin/codeteam-rt": ["--help", "status", "--registry sessions.json status", "watch mail/inbox --timeout 0"],
    "bin/codeteam-mail-forward": ["--help"],
    "bin/watch-agent": ["--help", "absent --max 0"],
    "bin/codeteam-slot": ["--help"],
    **{f"share/claude-hooks/{hook}": ["--help"] for hook in HOOKS},
}
COMMANDS["share/claude-hooks/zone-guard.py"] += [
    "start", "subagent", "pretool", "stop", "context", "subagent-stop",
]


EVENTS = {
    "agent-effort-guard.py": {"tool_name": "Agent", "tool_input": {"subagent_type": "reader", "effort": "low"}},
    "shell-loop-guard.py": {"tool_name": "Bash", "tool_input": {"command": "while true; do break; done"}},
}
for hook in EVENTS:
    COMMANDS[f"share/claude-hooks/{hook}"].append("")


def run_entry(tmp_path, entry, args):
    repo = tmp_path / "design" / "sample"
    repo.mkdir(parents=True)
    env = entry_environment(tmp_path, repo, entry, args)
    payload = EVENTS[Path(entry).name] if not args else {}
    script = entry_path(tmp_path, entry)
    with script.open("rb") as source:
        interpreter = "/bin/bash" if source.readline().rstrip().endswith(b"bash") else sys.executable
    with ExitStack() as stack:
        if entry == "bin/codeteam-buildq":
            # Another runner owns this queue. The entry exits before constructing a Runner.
            queue = Path(env["CODETEAM_QUEUE_DIR"])
            queue.mkdir()
            lock = stack.enter_context((queue / ".runner.lock").open("w"))
            fcntl.flock(lock, fcntl.LOCK_EX)
        result = subprocess.run([interpreter, script, *args.split()], cwd=repo, env=env,
                                input=json.dumps(payload).encode(), capture_output=True, timeout=30)
        if entry == "bin/codeteam-buildq":
            assert not (tmp_path / "queue-runner.json").exists()

    def output(data):
        text = data.decode().replace(str(tmp_path), "<TEAM>").replace(str(ROOT), "<ROOT>")
        if args == "plugin board":
            text = re.sub(r"\b\d{2}:\d{2}:\d{2}\b", "<TIME>", text)
        if entry == "bin/codeteam-watchdog":
            text = re.sub(r"(?m)^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2} ", "<TIME> ", text)
        return text

    return {"exit": result.returncode, "stdout": output(result.stdout), "stderr": output(result.stderr)}


@pytest.mark.parametrize("entry,args", [(entry, args) for entry, verbs in COMMANDS.items() for args in verbs])
def test_entry_point(tmp_path, entry, args):
    expected = json.loads((GOLDEN / (Path(entry).name + ".json")).read_text())
    assert run_entry(tmp_path, entry, args) == expected[args]
