"""Squash-withdraw joins real jj/Git retirement to fixes and findings files.

The shared sandbox keeps repositories and tool configuration inside the team
folder and checks that the user's jj configuration remains unchanged.
"""

import json

from test_land_v55_real import (
    TeamSandbox, commit_request, initial_squash, pytestmark, repository_seed, sandbox,
)


def test_withdraw_joins_fixes_carry_to_open_findings_and_next_squash(sandbox: TeamSandbox) -> None:
    box = sandbox
    change, commit = initial_squash(box)
    other = box.jj("log", "--no-graph", "-r", box.seed, "-T", "change_id").stdout.strip()
    assert other != change
    fixes = box.land_dir / "v55-fixes.json"
    fixes.write_text(json.dumps({change: ["tidy#1"], other: ["tidy#2"]}))
    findings_dir = box.land_dir / "findings"
    findings_dir.mkdir(exist_ok=True)
    findings = findings_dir / "tidy.json"
    findings.write_text(json.dumps([
        {"id": "tidy#1", "state": "open", "what": "withdrawn work has not fixed this"},
        {"id": "tidy#2", "state": "open", "what": "unrelated work remains open"},
    ]))

    result = box.land("squash-withdraw", "app", "--reason", "replace the proposed fix")

    assert result.stdout == f"withdrew {change} {commit}; kept as refs/archive/squash/{change}\n"
    assert result.stderr == ""
    assert json.loads(fixes.read_text()) == {other: ["tidy#2"], "zone/app": ["tidy#1"]}
    assert json.loads(findings.read_text()) == [
        {"id": "tidy#1", "state": "open", "what": "withdrawn work has not fixed this"},
        {"id": "tidy#2", "state": "open", "what": "unrelated work remains open"},
    ]
    assert box.git("rev-parse", f"refs/archive/squash/{change}").stdout.strip() == commit
    assert box.jj("file", "show", "-r", "zone/app", "app/a.txt").stdout == "reviewed feature\n"
    assert box.commit_id("zone/app-") == box.seed
    # The withdrawn work stays on the zone, so the zone's next squash takes the carried finding.
    commit_request(box, "next-fix", "app/b.txt", "next squash\n")
    box.land("join", "next-fix")
    box.land("folder-remove", "next-fix")
    _, next_change, _ = box.land("squash", "app", "-m", "next squash").stdout.split()
    assert json.loads(fixes.read_text()) == {other: ["tidy#2"], next_change: ["tidy#1"]}


def test_withdraw_joins_corrupt_fixes_to_successful_retirement_and_one_warning(sandbox: TeamSandbox) -> None:
    box = sandbox
    change, commit = initial_squash(box)
    fixes = box.land_dir / "v55-fixes.json"
    fixes.write_text("{broken fixes record\n")

    result = box.land("squash-withdraw", "app", "--reason", "replace despite damaged bookkeeping")

    assert result.returncode == 0
    assert result.stdout == f"withdrew {change} {commit}; kept as refs/archive/squash/{change}\n"
    assert result.stderr == (
        f"squash-withdraw app: {change} withdrawn, but its fixes entry was not carried to the zone's next squash: "
        "Expecting property name enclosed in double quotes: line 1 column 2 (char 1)\n"
    )
    assert fixes.read_text() == "{broken fixes record\n"
    record = json.loads((box.land_dir / "withdrawn" / f"{change}.json").read_text())
    assert record["change_id"] == change
    assert record["commit_id"] == commit
    assert box.git("rev-parse", f"refs/archive/squash/{change}").stdout.strip() == commit
    assert box.jj("log", "--no-graph", "-r", f"present({change})", "-T", "change_id").stdout == ""
    assert box.jj("file", "show", "-r", "zone/app", "app/a.txt").stdout == "reviewed feature\n"
    assert box.commit_id("zone/app-") == box.seed
