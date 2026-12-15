from __future__ import annotations

import json
import shlex
from pathlib import Path

from dan.landing.comment_only.entries import recheck_row
from dan.landing.hook.attributes import cmd_install_hook
from dan.landing.landing.workspace import Lock, integration_holders
from dan.landing.positions.guard import record_positions
from dan.landing.reach.paths import touches_zone
from dan.landing.recheck.commands import argparse_ns
from dan.landing.recheck.journal import read_recheck
from dan.landing.shared.commands import die, git, now, out
from dan.landing.shared.records import save_record
from dan.paths.lane import safe
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def cmd_migrate_v54(ports: LandingPorts, team: Team, a) -> None:
    if team.lab:
        die(ports, "migrate-v54 is not for lab teams")
    if holders := integration_holders(ports, team):
        die(ports, "landing or integration is checked out in " + ", ".join(holders))
    path = team.dir / "v54-move.json"
    with Lock(ports, team):
        if ports.files.exists(path):
            record = json.loads(ports.files.read_text(path))
        else:
            if ports.files.exists(team.dir / "promote.json"):
                die(ports, f"finish the interrupted promotion first: codeteam-land {team.manifest} promote")
            if git(ports, team.repo, "rev-parse", "-q", "--verify", f"refs/heads/{team.landing}", check=False).returncode == 0:
                die(ports, f"{team.landing} already exists and was not created by migrate-v54")
            record = {"old_integration": out(ports, team.repo, "rev-parse", team.integration),
                      "base": out(ports, team.repo, "rev-parse", team.m.get("base", "main")), "started": now(ports), "done": []}
            save_record(ports, path, record)
        migrate_v54_steps(ports, team, path, record)
    ports.stdout("migrate-v54 complete; recorded steps are settled")


def migrate_v54_steps(ports: LandingPorts, team: Team, path: Path, record: dict) -> None:
    old, base = record["old_integration"], record["base"]
    env = dict(ports.env, **{ports.land_tool_env: "1"})
    landing = git(ports, team.repo, "rev-parse", "-q", "--verify", f"refs/heads/{team.landing}", check=False)
    if landing.returncode:
        git(ports, team.repo, "update-ref", f"refs/heads/{team.landing}", old, "", env=env)
    elif landing.stdout.strip() != old:
        die(ports, f"{team.landing} moved from the recorded move-over hash {old}")
    move_done(ports, path, record, "landing")
    cmd_install_hook(ports, team, argparse_ns())
    move_done(ports, path, record, "hook")
    if out(ports, team.repo, "rev-parse", team.integration) != base:
        adopt = Path(out(ports, team.repo, "rev-parse", "--path-format=absolute", "--git-common-dir")) / "codeteam-adopt"
        ports.files.write_text(adopt, base + "\n")
        try:
            git(ports, team.repo, "update-ref", f"refs/heads/{team.integration}", base, old, env=env)
        finally:
            ports.files.remove(adopt, missing_ok=True)
        record_positions(ports, team, {f"refs/heads/{team.integration}": base}, "migrate-v54")
    move_done(ports, path, record, "integration")
    if not any(row.get("move") for row in read_recheck(team, ports=ports)):
        ports.files.append(team.dir / "recheck.jsonl", json.dumps(recheck_row(old, "v54-move", [], team.zones, now(ports)) | {"move": True}) + "\n")
    move_done(ports, path, record, "recheck")
    move_backlog(ports, team, base, old)
    move_done(ports, path, record, "backlog")


def move_done(ports: LandingPorts, path: Path, record: dict, step: str) -> None:
    if step not in record["done"]:
        record["done"].append(step)
        save_record(ports, path, record)


def move_backlog(ports: LandingPorts, team: Team, base: str, old: str) -> None:
    files = out(ports, team.repo, "diff", "--name-only", base, old).splitlines()
    pending = []
    for zone in sorted(team.zones):
        if not touches_zone(team.zones, files, zone):
            continue
        path = team.dir / "reviews" / f"backlog-{safe(zone)}.json"
        if not ports.files.exists(path):
            save_record(ports, path, {"zone": zone, "from": base, "to": old, "state": "pending", "requested": None})
        row = json.loads(ports.files.read_text(path))
        if row.get("requested") is None:
            pending.append((path, row))
    if not pending:
        return
    commands = [f"zone {row['zone']}: " + shlex.join(["git", "-C", str(team.repo), "log", "--no-merges", "-p",
                f"{row['from']}..{row['to']}", "--", *team.zones[row["zone"]]]) +
                f"; codeteam-land {team.manifest} finding v54-backlog-{row['zone']} --zone {row['zone']} "
                "--where <file:line> --severity 1|2|3 --kind <kind> --what <text>; "
                f"codeteam-land {team.manifest} reviewed backlog-{row['zone']}" for _, row in pending]
    team.notify(team.c("kong", team.m.get("guard", "Kong")), "REQUEST", "v5.4 backlog review per zone. Per SPEC v5.5 §9 step 7: "
                "comment and doc findings join the zone's docs-only work order, which you cut and land, except a doc "
                "finding in a docs/design/ or rules/ .md, which is one fix-forward for the file's owner; severity 3 "
                "code findings join the zone's fix-forward for the day and are never a fix-forward on its own; "
                "severity 1 and 2 code findings are one fix-forward each. Per zone: " + "; ".join(commands))
    for path, row in pending:
        row["requested"] = now(ports)
        save_record(ports, path, row)
