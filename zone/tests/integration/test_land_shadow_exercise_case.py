"""One landing exercise case: its land steps, the shadow-row rule and the readback."""
import json
import shutil
import subprocess
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

from test_land_shadow_exercise_env import SOURCE
from test_land_shadow_exercise_team import write_team

MAKEFILE = """land-check:
\t@test -s app/file && echo '{"exit":0,"findings":[]}'

zone-test-one:
\t@test -s app/file && echo "zone-test-one DIR=$(DIR) CLASS=$(CLASS): app/file checked"

clean:
\t@true
"""


class StepFailed(Exception):
    pass


class Exercise:
    zones = ("app",)
    makefile = MAKEFILE
    shadow_sites = {"land": 1, "publish": 1}

    def __init__(self, root: Path, out: Path, env: dict[str, str]) -> None:
        self.root, self.out, self.env = root, out, env
        self.repo, self.origin = root / "repo", root / "origin.git"
        self.folders: list[Path] = []
        self.steps: list[dict] = []

    def record(self, step: str, argv: list[str], code: int, detail: str) -> None:
        self.steps.append({"step": step, "argv": argv, "exit": code})
        at = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        with (self.out / "run.log").open("a", encoding="utf-8") as log:
            log.write(f"=== {step} at {at}\n{detail}\n")
        print(f"{step}: exit {code}", flush=True)

    def run(self, step: str, argv: list, cwd: Path) -> str:
        words = [str(word) for word in argv]
        try:
            done = subprocess.run(words, cwd=cwd, env=self.env, capture_output=True, text=True)
            code, stdout, stderr = done.returncode, done.stdout, done.stderr
        except OSError as error:
            code, stdout, stderr = -1, "", str(error)
        self.record(step, words, code, f"argv: {json.dumps(words)}\ncwd: {cwd}\nexit: {code}\n"
                                       f"--- stdout\n{stdout}\n--- stderr\n{stderr}")
        if code:
            raise StepFailed(step)
        return stdout.strip()

    def fail(self, step: str, why: str) -> None:
        self.record(f"{step}: {why}", [], 1, "exit: 1")
        raise StepFailed(step)

    def git(self, folder: Path, *args: str) -> str:
        return self.run(f"git {args[0]}", ["git", "-C", folder, *args], self.root)

    def land(self, *args: str, cwd: Path | None = None) -> str:
        argv = [SOURCE / "bin/codeteam-land", self.root / "team.toml", *args]
        return self.run(args[0], argv, cwd or self.repo)

    def setup(self) -> None:
        write_team(self.root, self.repo, self.zones, self.makefile)
        for args in (("init", "-b", "main"), ("config", "user.name", "Test"),
                     ("config", "user.email", "test@example.invalid"), ("add", "."), ("commit", "-m", "base"),
                     ("branch", "integration")):
            self.git(self.repo, *args)
        for bare in (self.origin, self.root / "zone-remote.git"):
            self.git(self.root, "init", "--bare", "-b", "main", str(bare))
        self.git(self.repo, "remote", "add", "origin", str(self.origin))
        self.git(self.repo, "push", "origin", "main")

    def require_isolated_remotes(self) -> None:
        try:
            config = json.loads((self.repo / ".git/wuji/config.json").read_text())
        except (OSError, ValueError) as error:
            self.fail("isolated remotes", f".git/wuji/config.json unreadable: {error}")
        for name in dict.fromkeys((config.get("remote") or "origin", "origin")):
            for flags in ((), ("--push",)):
                for url in self.git(self.repo, "remote", "get-url", "--all", *flags, name).splitlines():
                    if not Path(url).resolve().is_relative_to(self.root):
                        self.fail("isolated remotes", f"remote {name} is outside root: {url}")

    def squash_approved(self, zone: str, request: str) -> str:
        folder = self.root / "wo" / zone / request
        self.folders.append(folder)
        self.land("wo-cut", zone, request, "--goal", f"Change {zone}/file", "--done", "The change is published")
        self.require_isolated_remotes()
        (folder / zone / "file").write_text("changed by the landing exercise\n")
        self.run("save", [self.root / "home/.local/bin/ccwuji", "save", f"Change {zone}/file",
                          "--path", f"{zone}/file", "--json"], folder)
        self.land("tool-check", "--wo", request, zone, cwd=folder)
        self.land("join", request)
        self.land("zit", zone)
        squashed = self.land("squash", zone)
        made = next((line.split()[1:3] for line in squashed.splitlines() if line.startswith("squash ")), [])
        if len(made) != 2:
            self.fail("squash", "no 'squash <change> <commit>' line in its output")
        change, commit = made
        self.land("approve", change, commit)
        return change

    def publish(self, change: str) -> None:
        self.require_isolated_remotes()
        self.land("land-change", change)
        waiting = self.root / "land/v55-landing.json"
        if waiting.exists() and json.loads(waiting.read_text()).get("g7"):
            self.land("combined-tests-run")
        self.require_isolated_remotes()
        self.land("land-verdict", change, "pass")

    def drive(self) -> None:
        self.setup()
        self.publish(self.squash_approved("app", "EXERCISE-1"))

    def shadow_rows(self) -> list[dict]:
        path = self.root / "results/policy-shadow.jsonl"
        return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []

    def require_shadow_rows(self, sites: dict[str, int]) -> None:
        rows = self.shadow_rows()
        if not rows:
            self.fail("shadow rows", "shadow never ran: results/policy-shadow.jsonl is absent or empty")
        wrong = [json.dumps(row) for row in rows
                 if row.get("kind") != "run" or row.get("agreed") is not True or row.get("site") not in sites
                 or (row["site"] == "moved-approval" and row.get("scope") != "lib")]
        seen = Counter(row.get("site") for row in rows if row.get("kind") == "run")
        wrong += [f"{site}: {seen[site]} run rows, expected {count}" for site, count in sites.items()
                  if seen[site] < count or (seen[site] > count and site != "moved-approval")]
        if wrong:
            self.fail("shadow rows", "\n".join(wrong))
        self.record("shadow rows", [], 0, "\n".join(["exit: 0", *map(json.dumps, rows)]))

    def readback(self) -> None:
        lines = []
        for argv in (["git", "--git-dir", self.origin, "rev-parse", "refs/heads/main"],
                     ["git", "-C", self.repo, "rev-parse", "main", "integration"],
                     ["git", "--git-dir", self.origin, "log", "--oneline", "-5", "main"],
                     ["git", "ls-remote", self.origin]):
            output = self.run("readback", argv, self.root)
            lines += [f"$ {' '.join(str(word) for word in argv)}", output]
        origin, integration = lines[1], lines[3].split()[1]
        lines.append(f"{'MATCH' if origin == integration else 'MISMATCH'}: origin main {origin}, "
                     f"repo integration {integration}")
        lines += [f"request folder {folder}: {'still there' if folder.exists() else 'removed'}"
                  for folder in self.folders]
        (self.out / "readback.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
        if origin != integration or any(folder.exists() for folder in self.folders):
            self.fail("readback", "origin main differs from integration, or a request folder is still there")

    def collect(self) -> None:
        for path in sorted((self.root / "results").glob("*.jsonl")):
            name = path.name if path.name == "policy-shadow.jsonl" else f"results-{path.name}"
            shutil.copyfile(path, self.out / name)
        (self.out / "steps.json").write_text(json.dumps(self.steps, indent=2) + "\n", encoding="utf-8")
