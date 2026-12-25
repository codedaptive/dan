from __future__ import annotations

import json
import posixpath
import re
from collections.abc import Callable
from functools import partial
from pathlib import Path

from dan.manifest.landing import land_v55
from dan.paths.landing import receipt_path
from dan.ports.session import RuntimePorts
from dan.runtime.git import git
from dan.runtime.policy import history_problem

from .in_paths import in_paths
from .own_commits import own_commits
from .resources import Resources
from .team import Team


def codegraph_run(ports: RuntimePorts, argv: list[str]) -> tuple[int, str, str]:
    """Run one of the lookup's commands (codegraph, or its one git check); return (exit code, stdout, stderr).
    The lookup's pool calls it from up to 16 threads at once (preflight_lookup's _WORKERS); each call is its own
    process and shares no state, and runs to its end.
    A missing program answers 127: "<program> not found" when argv[0] is a path (it has a "/"), else
    "<program> not found on PATH". A program without execute permission answers 126, "<program> is not executable".
    Any other OSError from the run (a file with the exec bit and no shebang raises "Exec format error") answers 126,
    "<program> could not be run: <reason>", the reason being the error's strerror, else the error itself."""
    try:
        done = ports.proc.capture(argv)
    except FileNotFoundError:
        where = "" if "/" in argv[0] else " on PATH"
        return 127, "", f"{argv[0]} not found{where}"
    except PermissionError:
        return 126, "", f"{argv[0]} is not executable"
    except OSError as e:
        return 126, "", f"{argv[0]} could not be run: {e.strerror or e}"
    return done.returncode, done.stdout, done.stderr


BY = "plan-check"


# Severity 1|2|3, as roles/assistants/perkins-land.md:9 files it; 1 there is "exploitable now, or secrets exposed" (line
# 11), and a gap in the plan is not that.
SEVERITY = 2


REFUSED = "refused by plan-check at G1; sent back to the lead"


# A commit id as share/claude-hooks/zone_guard/git_changes.py's _COMMIT takes it: 40 lowercase hex, never a ref name.
COMMIT = r"[0-9a-f]{40}"


FIX = (
    "fix: rerun `codeteam preflight-lookup <every file the request changes> -p {tree}` on the full file set, "
    "then plan-check again"
)


class Planning(Resources):
    def plan_check(self, t: Team, wo: str) -> int:
        if not land_v55(t):
            print(f"plan-check: {t.product} is not on [land] v55; nothing checked", file=self.ports.stderr())
            return 2
        if problem := history_problem(self.ports, t.manifest):
            print(f"plan-check: {problem}", file=self.ports.stderr())
            return 2
        path = Path(t.root, "land", "wo", f"{wo}.json")
        record = self._record(path, wo)
        if isinstance(record, str):
            print(f"plan-check: {record}", file=self.ports.stderr())
            return 2
        tree = record["tree"]
        changed = self._own_changes(tree, record["zone"], record["base"], wo)
        if changed is None:
            return 2
        plan = self._plan(tree)
        inside = [name for name in changed if in_paths(name, record.get("paths"))]
        if plan is not None and inside:
            deleted = self._git(
                tree, "diff", "-z", "--name-only", "--no-renames", "--no-relative", "--no-ext-diff",
                "--diff-filter=D", record["base"], "HEAD", "--",
            )
            if deleted is None:
                return 2
            plan.update(set(inside).intersection(deleted.split("\0")))
        walls = self.plan_walls(t, record, changed)
        rows = [*self.plan_findings(changed, plan, tree), *walls]
        if rows:
            land = self.ports.land_module()
            land.append_findings(land.Team(t.manifest, create=False), wo, self._builder(wo, record["zone"], rows))
        for row in rows:
            print(f"{row['kind']} {row['where']}: {row['what']}", file=self.ports.stdout())
        if rows:
            return 1
        print(f"plan-check {wo}: every changed file is in the plan ({len(changed)} files)", file=self.ports.stdout())
        return 0

    def _record(self, path: Path, wo: str) -> dict | str:
        """Request wo's folder record at path, or why it cannot be used: there is none when it is missing, not JSON, not an
        object, or lacks a str tree and a str zone; it also needs a base, the commit the request was cut at, as a 40-hex
        lowercase commit id, never a ref name, and plan-check never falls back to the zone tip alone."""
        try:
            record = json.loads(self.ports.files.read_text(path))
        except (OSError, ValueError):
            record = None
        if not isinstance(record, dict) or not all(isinstance(record.get(k), str) for k in ("tree", "zone")):
            return f"no request folder record for {wo} at {path}"
        if not isinstance(record.get("base"), str):
            return f"request folder record for {wo} at {path} has no base (the commit it was cut at); nothing checked"
        if not re.fullmatch(COMMIT, record["base"]):
            return (
                f"request folder record for {wo} at {path} has base {record['base']!r}, not a 40-hex commit id; "
                "nothing checked"
            )
        return record

    def _own_changes(self, tree: str, zone: str, base: str, wo: str) -> list[str] | None:
        log = self._git(
            tree, "log", "--reverse",
            "--format=%H%x00%(trailers:key=Wuji-Request,valueonly,separator=%x1f)"
            "%x00%(trailers:key=Worktree,valueonly,separator=%x1f)",
            "HEAD", "--not", f"refs/heads/zone/{zone}", base, "--",
        )
        if log is None:
            return None
        own, untrailered = own_commits(log, wo, zone)
        if not own and untrailered:
            print(
                f"plan-check {wo}: HEAD has no commit with Wuji-Request: rwt-{wo} or Worktree: req/{zone}/rwt-{wo}; "
                f"commits without it: {' '.join(commit[:12] for commit in untrailered)}",
                file=self.ports.stderr(),
            )
            return None
        if not own:
            return []
        out = self._git(
            tree, "show", "-z", "--name-only", "--no-renames", "--no-relative", "--no-ext-diff", "--format=", *own
        )
        if out is None:
            return None
        net = self._git(
            tree, "diff", "-z", "--name-only", "--no-renames", "--no-relative", "--no-ext-diff", base, "HEAD", "--"
        )
        if net is None:
            return None
        kept = set(net.split("\0"))
        return list(dict.fromkeys(name for name in out.split("\0") if name and name in kept))

    def _git(self, tree: str, verb: str, *args: str) -> str | None:
        """git verb args' stdout, run through the package's git (`git -C tree`, with _git_env), or None after printing
        why when it cannot start or exits non-zero."""
        try:
            run = git(self.ports, tree, verb, *args, check=False)
        except OSError as error:
            print(f"plan-check: git {verb} could not run in {tree}: {error}", file=self.ports.stderr())
            return None
        if run.returncode != 0:
            print(
                f"plan-check: git {verb} exited {run.returncode}: {(run.stderr.splitlines() or [''])[0]}",
                file=self.ports.stderr(),
            )
            return None
        return run.stdout

    def _plan(self, tree: str) -> set[str] | None:
        """The union of the files on the good lines of tree's plan record (a JSON object whose "files" is a list of str);
        None when the record is missing or unreadable or has no good line."""
        try:
            text = self.ports.files.read_text(Path(self.plan_record_path(tree)))
        except OSError:
            return None
        plan = None
        for line in text.splitlines():
            try:
                entry = json.loads(line)
            except ValueError:
                continue
            files = entry.get("files") if isinstance(entry, dict) else None
            if isinstance(files, list) and all(isinstance(f, str) for f in files):
                plan = (plan or set()) | set(files)
        return plan

    def _builder(self, wo: str, zone: str | None, rows: list[dict]) -> Callable[[list[dict]], list[dict]]:
        """append_findings' build for rows: given the filed items, the rows not already filed (no plan-check row of the
        same kind and where among the items or the rows it made before), as <wo>#<n>, refused and closed at once."""

        def build(items: list[dict]) -> list[dict]:
            time = self.local_now().astimezone().isoformat(timespec="seconds")
            new = []
            for row in rows:
                if any(
                    i.get("by") == BY and i.get("kind") == row["kind"] and i.get("where") == row["where"]
                    for i in items + new
                ):
                    continue
                new.append(
                    {
                        "id": f"{wo}#{len(items) + len(new) + 1}",
                        "time": time,
                        "by": BY,
                        "also": [],
                        "feature": wo,
                        "wos": [wo],
                        "zone": zone,
                        "where": row["where"],
                        "severity": SEVERITY,
                        "kind": row["kind"],
                        "what": row["what"],
                        "belongs": None,
                        "fixed_by": None,
                        "state": "refused",
                        "closed": time,
                        "reason": REFUSED,
                    }
                )
            return new

        return build

    def plan_findings(self, changed: list[str], plan: set[str] | None, tree: str) -> list[dict]:
        """plan-check's findings for a request folder at tree, each {"kind", "where", "what"}: one "missing-plan" row when
        no plan is recorded (plan None), else one "unplanned-file" row per changed file the plan does not name, in the
        order changed lists them, each file once. Both sides are normalised (an absolute path under tree made relative,
        then posixpath.normpath) and matched exactly: a planned directory does not cover the files in it. A changed file
        whose normalised form self.receipt_path accepts (under validation/jin/ or .jin/ at the repository top) gets no
        row."""
        fix = FIX.format(tree=tree)
        if plan is None:
            return [
                {
                    "kind": "missing-plan",
                    "where": tree,
                    "what": f"Reason: missing-plan no preflight-lookup plan is recorded for {tree}; {fix}",
                }
            ]
        planned = {self._normal(path, tree) for path in plan}
        rows, seen = [], set()
        for path in changed:
            where = self._normal(path, tree)
            if where in planned or where in seen or self.receipt_path(where):
                continue
            seen.add(where)
            rows.append(
                {
                    "kind": "unplanned-file",
                    "where": where,
                    "what": f"Reason: unplanned-file {where} changed but is not in the preflight-lookup plan for "
                    f"{tree}; {fix}",
                }
            )
        return rows

    @staticmethod
    def _normal(path: str, tree: str) -> str:
        """path relative to tree when it is an absolute path under tree, then normalised."""
        path = posixpath.normpath(path)
        root = posixpath.normpath(tree)
        if posixpath.isabs(path) and path.startswith(root.rstrip("/") + "/"):
            path = posixpath.relpath(path, root)
        return posixpath.normpath(path)

    @staticmethod
    def plan_record_path(tree: str) -> str:
        # The `.test-record` prefix puts the file under the ignore patterns test records use, and zone-tool leaves files
        # with that prefix out of its code hash; the `.jsonl` ending keeps it out of G7's `.test-record*.json` globs,
        # which read only test records.
        return f"{tree}/.test-record-preflight-plan.jsonl"

    def plan_walls(self, t: Team, record: dict, changed: list[str]) -> list[dict]:
        """Return one outside-walls finding per changed file that land's G1 refuses.

        On ccjin teams, skip every path under validation/jin/ or .jin/ at the repository top.
        Send the remaining files to G1 together, in order and once each. If none remain, do not load land.
        """
        checked = list(dict.fromkeys(changed))
        if self.runs_ccjin(t):
            checked = [f for f in checked if not self.receipt_path(f)]
        if not checked:
            return []
        land = self.ports.land_module()
        zone = record["zone"]
        return [
            {
                "kind": "outside-walls",
                "where": f,
                "what": f"Reason: outside-walls {f} changed but is outside zone {zone}'s walls (SPEC v5.5 §18 step 3); "
                "fix: take it off the request (only ccjin writes under validation/jin/; a change another lane "
                "owns goes to the orchestrator as one NOTE), then plan-check again",
            }
            for f in land.g1_outside_walls(land.Team(t.manifest, create=False), record, checked)
        ]

    def preflight_lookup_cli(self, worktree: str, files: list[str]) -> int:
        resolved = str(self.ports.files.resolve(Path(worktree)))
        recorded = self.record_plan(resolved, files) if files else False
        indexed = self.ports.files.exists(Path(resolved, ".codegraph", "codegraph.db"))
        rc, text = self.preflight_lookup(resolved, files, partial(codegraph_run, self.ports), indexed)
        print(text, end="", file=self.ports.stdout())
        if recorded and rc == 3:
            print(
                f"NOTE codegraph: {resolved} gave no codegraph result; plan recorded; check the radius with the rg fallback above",
                file=self.ports.stdout(),
            )
            return 0
        if not recorded:
            return rc or 1
        return rc

    receipt_path = staticmethod(receipt_path)

    def record_plan(self, tree: str, files: list[str]) -> bool:
        """Append one line, {"time": local time to the second, "files": files}, to tree's plan record, for G1's
        plan-check, and return True. A write that fails prints one line to stderr and returns False: the lookup goes on
        without the record."""
        path = self.plan_record_path(tree)
        try:
            self.ports.files.append(
                Path(path),
                json.dumps({"time": self.local_now().astimezone().isoformat(timespec="seconds"), "files": files})
                + "\n",
            )
        except OSError as error:
            print(f"preflight-lookup: plan not recorded at {path}: {error}", file=self.ports.stderr())
            return False
        return True
