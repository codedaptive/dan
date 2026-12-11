"""require_tool_check: join's gate on the tool check, "The Tao check comes first" (SPEC v5.5 §5 step 1)."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def require_tool_check(team: Team, rec: dict) -> dict:
    """The newest row of the work order's tool-check record (checks/<wo>.jsonl in the team's land folder; a line that
    is not a JSON object skipped) whose tree is the request folder's HEAD^{tree}, or, on a team that runs ccjin
    (runs_ccjin), whose tree differs from it only under validation/jin/ (the receipts carry_receipts and ccjin commit
    after the check). When there is no such row, or its exit is not 0, print
    `join <wo>: no passing tool-check on its last commit's tree; run codeteam-land <manifest> tool-check --wo <wo> in
    <tree>, then join again` and exit GATE (3), nothing moved and nothing saved."""
    tree = host.Path(rec["tree"])
    head = host.git(tree, "rev-parse", "HEAD^{tree}").stdout.strip()
    ccjin = host.runs_ccjin(team)
    row = next((row for row in reversed(_rows(team.dir / "checks" / f"{rec['wo']}.jsonl"))
                if row.get("tree") == head or ccjin and _receipts_apart(tree, row.get("tree"), head)), None)
    if row is None or row.get("exit") != 0:
        print(f"join {rec['wo']}: no passing tool-check on its last commit's tree; run codeteam-land {team.manifest} "
              f"tool-check --wo {rec['wo']} in {tree}, then join again")
        host.sys.exit(host.GATE)
    return row


def _rows(path: Path) -> list[dict]:
    """The JSON object lines of path, in file order; none when it is missing."""
    try:
        lines = path.read_text().splitlines()
    except FileNotFoundError:
        return []
    rows = []
    for line in lines:
        try:
            row = host.json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict):
            rows.append(row)
    return rows


def _receipts_apart(folder: Path, tree: object, head: str) -> bool:
    """Whether tree is a git tree that differs from head only under validation/jin/."""
    return isinstance(tree, str) and not host.git(folder, "diff", "--quiet", tree, head, "--", ".",
                                                  ":(exclude)validation/jin", check=False).returncode
