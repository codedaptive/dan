import json
import os
import subprocess
import sys
from dataclasses import replace
from pathlib import Path
from time import time

from dan.paths.env_name import env_name
from dan.program.zone import ROOT, LocalZone, zone_ports
from dan.zone.proof import prove


_TOOL = '''import json
import os
import sys
from pathlib import Path

root = str(Path.cwd().resolve())
kind = "ting" if Path(sys.argv[0]).name == "ccting" else "jin"
event = {"kind": kind, "root": root, "pid": os.getpid(), "parent": os.getppid(),
         "handoff": os.environ.get(os.environ["RIT_HANDOFF_KEY"])}
with Path(os.environ["RIT_EVENTS"]).open("a") as stream:
    stream.write(json.dumps(event) + "\\n")
if kind == "ting":
    assert sys.argv[1:] == ["sync"]
    sys.exit(1 if root in json.loads(Path(os.environ["RIT_FAILURES"]).read_text()) else 0)
else:
    assert sys.argv[1] == "prove"
    print(json.dumps({"exit": 0, "inventory": 1, "answered": 0, "ran": 1, "remaining": 0,
                      "tests": [{"test": "unit/wrapper-result", "outcome": "pass",
                                 "result_id": "wrapper-result-pass", "seconds": 0.1,
                                 "answered": False, "disputed": False}],
                      "refusal": None, "findings": [], "feedback": []}))
'''


class WrapperSync:
    def __init__(self, folder: Path) -> None:
        self.root = folder / "first"
        self.other = folder / "second"
        self.alias = folder / "first-alias"
        self.events = folder / "events.jsonl"
        self.failures = folder / "failures.json"
        home, tools, queue = (folder / name for name in ("home", "tools", "queue"))
        for path in (self.root, self.other, home, tools, queue):
            path.mkdir()
        self.alias.symlink_to(self.root, target_is_directory=True)
        self.events.write_text("")
        self.failures.write_text("[]")
        manifest = folder / "team.toml"
        manifest.write_text("[land]\njin = 2\n")
        for name in ("ccting", "ccjin"):
            tool = tools / name
            tool.write_text(f"#!{sys.executable}\n" + _TOOL)
            tool.chmod(0o755)
        self.env = {key: value for key, value in os.environ.items()
                    if not key.startswith(("CODETEAM_", "HERDR_", "GIT_", "CCWUJI_"))}
        self.env.update(HOME=str(home), PATH=os.pathsep.join((str(tools), str(Path(sys.executable).parent),
                                                           "/usr/bin", "/bin")),
                        PYTHONPATH=os.pathsep.join((str(ROOT / "lib"), str(ROOT / "bin"))),
                        PYTHONDONTWRITEBYTECODE="1", RIT_EVENTS=str(self.events),
                        RIT_FAILURES=str(self.failures), RIT_HANDOFF_KEY=env_name("CODETEAM_TING_SYNCED"))
        self.env.update({env_name("CODETEAM_MANIFEST"): str(manifest),
                         env_name("CODETEAM_QUEUE_DIR"): str(queue),
                         env_name("CODETEAM_BUILDQ_TICKET"): "wrapper-rit",
                         env_name("CODETEAM_SLOT_NO_FALLBACK"): "1",
                         env_name("CODETEAM_CCTING"): str(tools / "ccting")})
        (queue / "wrapper-rit.json").write_text(json.dumps({
            "kind": "slot", "state": "running", "pid": os.getpid(), "submitted": time(),
            "jin2": True, "command": ["ccjin", "prove"], "worktree": str(self.root)}))
        self.home = home
        assert (ROOT / "bin" / "ccjin").is_file()
        assert (ROOT / "bin" / "codeteam-slot").is_file()

    def operation(self) -> LocalZone:
        local = replace(zone_ports(), env=dict(self.env), cwd=self.root, home=self.home)
        assert local.held_ticket(local.env) == "wrapper-rit"
        return local

    def call(self, local: LocalZone, root: Path) -> int:
        before = dict(local.env)
        result = prove(root, ports=local)
        assert local.env == before
        return result

    def fail(self, *roots: Path) -> None:
        self.failures.write_text(json.dumps([str(root.resolve()) for root in roots]))

    def calls(self) -> list[tuple[str, str]]:
        rows = [json.loads(line) for line in self.events.read_text().splitlines()]
        assert all(row["pid"] != os.getpid() for row in rows)
        assert all(row["handoff"] is None for row in rows if row["kind"] == "jin")
        return [(row["kind"], row["root"]) for row in rows]

    def bare(self) -> subprocess.CompletedProcess[str]:
        return subprocess.run([str(ROOT / "bin" / "ccjin"), "prove", "--level", "zut", "--json"],
                              cwd=self.root, env=dict(self.env), capture_output=True, text=True)
