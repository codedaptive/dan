"""binaries.txt: the gits, makes and Python interpreters observed in a run, and what the isolated env resolves."""
import hashlib
import json
import os
import shutil
import subprocess
import sys
from collections import Counter
from pathlib import Path

from test_land_shadow_exercise_env import SOURCE

HOOK = """import os, sys
with open(os.environ["PYTHON_SEEN"], "a") as log:
    real = os.path.realpath(sys.executable)
    log.write(f"{sys.version.split()[0]} | {sys.executable} | {real} | {sys.argv[0]}\\n")
"""
RESOLVE = """import os, sys
sys.path.insert(0, sys.argv[1])
from dan.paths.local_binary import local_binary
from dan.paths.wuji import GIT
for name in ("ccwuji", "ccwko"):
    print(f"local_binary({name}) = {local_binary(os.path.expanduser, os.path.exists, name)}")
print(f"dan.paths.wuji.GIT = {GIT}")
"""
NAMES = ("ccwuji", "ccwko", "git", "make", "python3", "sh")
SHEBANGS = ("codeteam-land", "codeteam-buildq", "codeteam-slot")


class Binaries:
    def __init__(self, root: Path) -> None:
        self.root = root
        hook = root / "observe/usercustomize.py"
        hook.parent.mkdir()
        hook.write_text(HOOK)
        self.env = {"GIT_TRACE2_EVENT": str(root / "git-trace2.jsonl"), "PYTHONPATH": str(hook.parent),
                    "PYTHON_SEEN": str(root / "python-seen.log")}

    def report(self, env: dict[str, str], rows: list[dict]) -> str:
        sites = Counter(row["site"] for row in rows if row.get("kind") == "run")
        temps = sorted(str(path) for path in (self.root / "tmp").rglob("ccwko-*"))
        quiet = {key: value for key, value in env.items() if key not in self.env}
        return "\n".join([
            "# OBSERVED in the run", "", *self._gits(),
            "make recipe lines (count, MAKE_VERSION, command -v $(MAKE), target):", *self._counted("make-seen.log"),
            "Python processes, seen by a usercustomize hook (count, version | sys.executable | realpath | script):",
            *self._counted("python-seen.log"),
            f"driver (outside the hook): {sys.version.split()[0]} | {sys.executable} | "
            f"{os.path.realpath(sys.executable)}",
            f"ccwko: policy-shadow run rows by site {dict(sites)}; ccwko-* left under TMPDIR: {temps or 'none'}",
            "", "# RESOLVED under the isolated env", "", *self._resolved(quiet)]) + "\n"

    def _counted(self, name: str) -> list[str]:
        path = self.root / name
        seen = Counter(path.read_text().splitlines() if path.exists() else [])
        return [f"  {count}  {line}" for line, count in sorted(seen.items())] or ["  none seen"]

    def _gits(self) -> list[str]:
        trace = self.root / "git-trace2.jsonl"
        invoked, versions, paths = {}, {}, Counter()
        for line in trace.read_text(errors="replace").splitlines() if trace.exists() else []:
            event = json.loads(line)
            if event["event"] == "version":
                versions[event["sid"]] = event["exe"]
            elif event["event"] == "start":
                invoked[event["sid"]] = event["argv"][0]
            elif event["event"] == "cmd_path":
                paths[event["path"]] += 1
        gits = Counter((invoked.get(sid, "?"), version) for sid, version in versions.items())
        return ["git cmd_path events in the trace2 log (count, path):",
                *([f"  {count}  {path}" for path, count in sorted(paths.items())] or ["  none emitted"]),
                "git processes by trace2 start argv[0] and version event (count, argv[0], version); includes the "
                "driver's own git calls:",
                *[f"  {count}  {path}  {version}" for (path, version), count in sorted(gits.items())]]

    def _probe(self, env: dict[str, str], *argv: str) -> str:
        done = subprocess.run(argv, cwd=self.root, env=env, capture_output=True, text=True)
        output = (done.stdout + done.stderr).strip().replace("\n", "\n      ")
        return output if not done.returncode else f"exit {done.returncode}: {output}"

    def _resolved(self, env: dict[str, str]) -> list[str]:
        lines = []
        for name in NAMES:
            path = shutil.which(name, path=env["PATH"])
            lines += [name, f"  command -v: {self._probe(env, '/bin/sh', '-c', f'command -v {name}')}",
                      f"  which -a: {self._probe(env, '/usr/bin/which', '-a', name)}"]
            if path:
                digest = hashlib.sha256(Path(path).read_bytes()).hexdigest()
                lines += [f"  realpath: {os.path.realpath(path)}", f"  sha256: {digest}",
                          f"  --version: {self._probe(env, path, '--version')}"]
        for script in (*(SOURCE / "bin" / name for name in SHEBANGS), self.root / "start-runner"):
            lines.append(f"shebang {script.name}: {script.read_text().splitlines()[0]}")
        resolvers = self._probe(env, sys.executable, "-B", "-c", RESOLVE, str(SOURCE / "lib"))
        return [*lines, "land code resolvers:", f"      {resolvers}"]
