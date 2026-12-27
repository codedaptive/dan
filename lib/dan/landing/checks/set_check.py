"""tool_check_set: one check of a landing set's composed pins, judged and recorded per source (SPEC v5.5 §17 step 4)."""

from __future__ import annotations

import json
from pathlib import Path

from dan.landing.checks.base_did_not_build import base_did_not_build
from dan.landing.checks.check_key import check_key
from dan.landing.checks.check_rules import check_rules
from dan.landing.checks.compose_pins import compose_pins
from dan.landing.checks.composition_id import composition_id
from dan.landing.checks.context import tool_check_base
from dan.landing.checks.could_not_run import ENGINE_FAILED, CouldNotRun
from dan.landing.checks.member_folder import member_folder
from dan.landing.checks.own_patch_hash import own_patch_hash
from dan.landing.checks.partner_ancestry import partner_ancestry
from dan.landing.checks.record import append_tool_check, git_stdout, own_diff_hash, own_diff_paths
from dan.landing.checks.set_pins import set_pins
from dan.landing.checks.source_findings import source_findings
from dan.landing.checks.stale_chain import stale_chain
from dan.landing.checks.tools import cctao_check_run, check_command_run, report_at_top
from dan.landing.checks.validated_report import CLEAN, validated_report
from dan.landing.findings.tools import record_tool_findings
from dan.landing.folders.member_joined import member_joined
from dan.landing.folders.retired_sets import retired_sets
from dan.landing.folders.set_lock import set_lock
from dan.landing.folders.waiting_members import waiting_members
from dan.landing.land_files import SETS_FILE
from dan.landing.shared.commands import now
from dan.landing.shared.records import read_record
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team

OWN_TREE = "set: own-tree: base did not build"


def tool_check_set(ports: LandingPorts, team: Team, name: str) -> int:
    """Check set name's composed pins once and append one row per member not joined to its checks/<wo>.jsonl, keyed
    by the composition id, with the findings on its own lines recorded under its wo; return 0. Return the exit, after
    the line `tool-check --set <name>: REFUSED: the check could not run: <why>`, with nothing recorded, when the set is
    unknown, an unjoined member has no request folder, git cannot read a pin, a member down the chain is stale (off
    the pin of a member it is built on, or built on a stale one), a source's own diff is empty, the pins do not merge
    cleanly, or the run, its report or the recording fails."""
    try:
        with set_lock(ports, team, name):
            return _check_set(ports, team, name)
    except CouldNotRun as e:
        return e.refuse(ports, f"tool-check --set {name}")
    except (RuntimeError, OSError, ValueError) as e:
        return CouldNotRun(str(e)).refuse(ports, f"tool-check --set {name}")


def _set_sources(ports: LandingPorts, team: Team, name: str) -> tuple[list[str], list[dict]]:
    landing_set = read_record(ports.files, team.dir / SETS_FILE, {}).get(name)
    if landing_set is None:
        landing_set = next(retired_sets(ports, team, name), None)
    if landing_set is None:
        raise CouldNotRun(f"no landing set {name}")
    members = landing_set["members"]
    pins = set_pins(ports, team, members)
    if text := stale_chain(ports, team, name, waiting_members(members)):
        raise CouldNotRun(text)
    sources = [_source(ports, team, name, member, pins) for member in members
               if not member_joined(ports, team, member["zone"], member["wo"])]
    if not sources:
        raise CouldNotRun(f"every member of {name} has joined; no source is left to check")
    return pins, sources


def _check_set(ports: LandingPorts, team: Team, name: str) -> int:
    pins, sources = _set_sources(ports, team, name)
    rules = check_rules(ports, team)
    with compose_pins(ports, team, [pin.rpartition("@")[2] for pin in pins]) as checkout:
        composed = git_stdout(ports, checkout, "rev-parse", "HEAD^{tree}")
        code, mode, key, report = _run(ports, team, checkout, sources, rules)
        found = [source_findings(ports, checkout, report, source) if code != CLEAN else [] for source in sources]
    patches = sorted(f"{source['zone']}:{source['wo']}@{source['row']['own_patch']}" for source in sources)
    composition = composition_id(patches, composed)
    ids = [_record_findings(ports, team, source["wo"], findings, report if i == 0 else {}, rules)
           for i, (source, findings) in enumerate(zip(sources, found))]
    for source, findings, recorded in zip(sources, found, ids):
        append_tool_check(ports, team, source["wo"], {
            "set": name, "composition": composition, "patches": patches, "pins": pins,
            "composed_tree": composed, **source["row"],
            "exit": 0, "mode": mode, **key, "findings": recorded, "time": now(ports)})
        verdict = f"passes; rule findings warn (recorded: {', '.join(recorded) or 'none new'})" if findings else "clean"
        ports.output(f"tool-check --set {name}: {source['zone']}:{source['wo']}: {verdict}")
    ports.output(f"tool-check --set {name}: composition {composition}")
    return 0


def _source(ports: LandingPorts, team: Team, name: str, member: dict, pins: list[str]) -> dict:
    zone, wo = member["zone"], member["wo"]
    label = f"{zone}:{wo}"
    rec = read_record(ports.files, team.wo_file(wo), {})
    tree = member_folder(ports, zone, rec)
    if tree is None:
        raise CouldNotRun(f"{label} has not joined and has no request folder, so it has no tree to check; "
                          f"cut it (codeteam-land {team.manifest} wo-cut {zone} {wo}) or join it first")
    base = tool_check_base(ports, team, tree)
    paths = own_diff_paths(ports, team, tree, base, rec.get("paths"))
    if not paths:
        raise CouldNotRun(f"{label} has an empty own diff (no own file added, changed or deleted)"
                          + partner_ancestry(ports, team, rec, base, name))
    pin = next(pin for pin in pins if pin.rpartition("@")[0] == label)
    commit = pin.rpartition("@")[2]
    return {
        "zone": member["zone"], "wo": member["wo"], "tree": str(tree), "commit": commit, "base": base, "paths": paths,
        "checked": own_diff_paths(ports, team, tree, base, rec.get("paths"), include_deleted=False),
        "row": {"pin": pin, "commit": commit, "tree": git_stdout(ports, tree, "rev-parse", f"{commit}^{{tree}}"),
                "folder": str(tree), "own_diff": own_diff_hash(ports, team, tree, base, rec.get("paths")),
                "own_patch": own_patch_hash(ports, team, tree, base)},
    }


def _run(ports: LandingPorts, team: Team, checkout: Path, sources: list[dict], rules: str) -> tuple[int, str, dict, dict]:
    base = git_stdout(ports, checkout, "merge-base", "--octopus", *sorted({source["base"] for source in sources}))
    command = team.c("check_command", None)
    if command is not None:
        r = check_command_run(ports, checkout, command, base)
        return r.returncode, "set", {}, validated_report(r)
    key = check_key(ports, checkout, rules)
    paths = sorted({str(checkout / path) for source in sources for path in source["checked"]})
    mode = "set"
    r = cctao_check_run(ports, checkout, paths, rules, base)
    if r.returncode == ENGINE_FAILED and base_did_not_build(r.stdout):
        mode = OWN_TREE
        r = cctao_check_run(ports, checkout, paths, rules, base, added_lines=True)
    report, _stdout = report_at_top(validated_report(r), r.stdout, rules)
    return r.returncode, mode, key | {"added_lines": mode == OWN_TREE}, report


def _record_findings(ports: LandingPorts, team: Team, wo: str, findings: list[dict], report: dict, rules: str) -> list[str]:
    covers_nothing = report.get("covers_nothing")
    if not findings and not covers_nothing:
        return []
    return record_tool_findings(ports, team, json.dumps({"findings": findings, "covers_nothing": covers_nothing}),
                                wo, rules=rules)
