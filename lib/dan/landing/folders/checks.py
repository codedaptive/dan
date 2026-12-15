from __future__ import annotations

import json
import sys
from errno import ENOENT
from pathlib import Path

from dan.landing.checks.context import tool_check_base
from dan.landing.checks.inputs import covering_checks
from dan.landing.checks.selection import zone_check_ids
from dan.landing.checks.record import append_tool_check, git_stdout, own_diff_hash, own_diff_paths
from dan.landing.folders.paths import SparseTree
from dan.manifest.reader import runs_ccjin
from dan.landing.shared.commands import GATE, die, git, now
from dan.manifest.landing import jin2
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def require_tool_check(ports: LandingPorts, team: Team, rec: dict) -> dict:
    """The newest row of the work order's tool-check record (checks/<wo>.jsonl in the team's land folder; a line that
    is not a JSON object skipped) whose tree is the request folder's HEAD^{tree}, or, on a team that runs ccjin
    (runs_ccjin), whose tree differs from it only under validation/jin/ (the receipts carry_receipts and ccjin commit
    after the check). When there is no such row, or its exit is not 0, print
    `join <wo>: no passing tool-check on its last commit's tree; run codeteam-land <manifest> tool-check --wo <wo> in
    <tree>, then join again` and exit GATE (3), nothing moved and nothing saved."""
    tree = Path(rec["tree"])
    head = git(ports, tree, "rev-parse", "HEAD^{tree}").stdout.strip()
    ccjin = not jin2(team.m) and runs_ccjin(team)
    row = next((row for row in reversed(_rows(ports, team.dir / "checks" / f"{rec['wo']}.jsonl"))
                if row.get("tree") == head or ccjin and _receipts_apart(ports, tree, row.get("tree"), head)), None)
    if row is None or row.get("exit") != 0:
        print(f"join {rec['wo']}: no passing tool-check on its last commit's tree; run codeteam-land {team.manifest} "
              f"tool-check --wo {rec['wo']} in {tree}, then join again")
        sys.exit(GATE)
    return row


def _rows(ports: LandingPorts, path: Path) -> list[dict]:
    """The JSON object lines of path, in file order; none when it is missing."""
    try:
        lines = ports.files.read_text(path).splitlines()
    except OSError as exc:
        if exc.errno != ENOENT:
            raise
        return []
    rows = []
    for line in lines:
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict):
            rows.append(row)
    return rows


def _receipts_apart(ports: LandingPorts, folder: Path, tree: object, head: str) -> bool:
    """Whether tree is a git tree that differs from head only under validation/jin/."""
    return isinstance(tree, str) and not git(ports, folder, "diff", "--quiet", tree, head, "--", ".",
                                                  ":(exclude)validation/jin", check=False).returncode


def carry_tool_check(ports: LandingPorts, team: Team, rec: dict, row: dict) -> bool:
    """After a join that moved the request folder with no conflicts and saved rec with its new zone_boundary: when
    own_diff_hash of the folder against tool_check_base, given rec's paths, equals row's own_diff, append row for the
    folder's new HEAD (tree, commit and time now, "carried_from" row's tree) to the work order's tool-check record
    (append_tool_check) and return True. Otherwise nothing is appended and it returns False: the own diff changed, or
    the row could not be read or written, which also prints one stderr line. Both join paths that rebase call it."""
    tree = Path(rec["tree"])
    try:
        if own_diff_hash(ports, team, tree, tool_check_base(ports, team, tree), rec.get("paths")) != row["own_diff"]:
            return False
        append_tool_check(ports, team, rec["wo"], {
            "tree": git_stdout(ports, tree, "rev-parse", "HEAD^{tree}"), "own_diff": row["own_diff"],
            "exit": row["exit"], "commit": git_stdout(ports, tree, "rev-parse", "HEAD"), "time": now(ports),
            "carried_from": row["tree"]})
    except (OSError, RuntimeError, KeyError) as e:
        print(f"join {rec['wo']}: tool-check not carried: {e}", file=sys.stderr)
        return False
    return True


def require_check_inputs(ports: LandingPorts, team: Team, rec: dict, verdicts: dict[str, str] | None) -> None:
    """Check the request's own changes before each Jin 1 join, including a retry on a moved tree.

    A parent directory can be present with only some of its files checked out. Check individual tracked
    inputs, including files below a run directory. Later gates own non-unit verdicts. A retry that already
    passed the rebase standing rules needs only the checkout check on its new tree.
    """
    folder = Path(rec["tree"])
    try:
        changed = own_diff_paths(ports, team, folder, rec.get("base") or rec["zone_boundary"], rec.get("paths"))
        if not changed:
            return
        tree = SparseTree(ports.history.file_list(folder, "HEAD"))
        checks = covering_checks(ports, folder, changed, tree.files, strict=True)
        # Only the joining zone's own checks gate its join. A covering check of another zone, which this lane's
        # walls do not let it run, is left to the landing run, as before (moot #72480).
        own = _own_check_ids(ports, team, folder, rec.get("zone"))
        if own is not None:
            checks = [(key, level, inputs) for key, level, inputs in checks if key in own]
        present = set()
        for key, level, inputs in checks:
            for path in tree.input_files(inputs):
                if path in present:
                    continue
                if not ports.files.exists(folder / path) and not ports.files.is_link(folder / path):
                    raise ValueError(f"{key} needs missing path {path}; widen the folder and rerun the check")
                present.add(path)
            if level == "unit" and verdicts is not None and verdicts.get(key) != "proven":
                raise ValueError(f"{key} is {verdicts.get(key) or 'unrun'}; run the check before joining")
    except (OSError, RuntimeError, ValueError) as error:
        die(ports, f"join {rec['wo']}: {error}", GATE)


def _own_check_ids(ports: LandingPorts, team: Team, folder: Path, zone: str | None) -> set[str] | None:
    """The check ids the joining zone owns at any level, or None when the zone is unknown or its ids cannot be read
    (then every covering check stays in scope, the stricter answer)."""
    if not zone:
        return None
    try:
        return {key for level in ("unit", "zone", "integration")
                for key in zone_check_ids(ports, team, folder, zone, level)}
    except (OSError, ValueError, KeyError):
        return None
