import os
import sys
from collections.abc import Iterable
from pathlib import Path

from dan.manifest.reader import runs_ccjin
from dan.landing.checks.proof import gate, result_ids
from dan.landing.landing.checks import zone_tests
from dan.landing.landing.steps import no_check_judge, run_steps
from dan.landing.landing.workspace import team_env
from dan.landing.queue.plan import compile_steps, repo_test_steps
from dan.landing.queue.restore import (
    LOCK_MANIFESTS,
    changed_tracked,
    made_stale,
    restore_build_changes,
)
from dan.landing.queue.timing import stage2_record
from dan.landing.reach.dependencies import reach
from dan.landing.shared.commands import GATE
from dan.manifest.landing import jin2
from dan.ports.landing import LandingPorts
from dan.testsel.kinds import kinds_by_name

# What Stage 2 prints for each infrastructure stop, after the steps it names (stage2_steps, D402 and D406).
STOP_NOTICES = {
    "disk": ("DISK: {steps} stopped on a full disk (No space left on device): the machine, not the work order, and "
             "not a test failure. Nothing was queued and there is nothing to fix or check by hand: the tools measure "
             "space and clear idle build output themselves. Run land again (Time Machine's hourly snapshot holds "
             "deleted files from :00 until its backup ends); if it fails the same way twice, tell your "
             "orchestrator."),
    "cache": ("CACHE: {steps} stopped on an error in the machine's shared Swift compile cache: "
              "the machine, not the work order, and not a test failure. Nothing was queued and there is nothing to "
              "fix. Run land again; if it fails the same way twice, tell your orchestrator."),
}


def stage2_steps(team, rec: dict, steps: list[tuple[str, str]], group: str, *, concurrent: bool=True, kind: str | None=None, zone: str | None=None, ports: LandingPorts) -> bool:
    """Persist the batch in submission order, including failures, before returning its gate result. Its rows carry
    kind, else group, as "group" (D486); the steps run in group's environment. Committed files the batch changed are
    restored as committed (restore_build_changes). A step whose output reports a full disk or
    a compile cache error is named as an infrastructure stop; the land still exits 3, as SPEC v5.4 Stage 2 step 7
    says (D402, D406). zone: the zone the steps test, when they are its zone tests; a step of its that selected no
    check fails when the zone holds an integration test file in the tree (no_check_judge)."""
    results = []
    before = changed_tracked(rec["tree"], ports=ports)
    judge = no_check_judge(ports, team, lambda name: zone, lambda: ports.tree_files(team, rec["tree"]), results.append)
    ok, lines = run_steps(ports, rec["tree"], steps, team_env(ports, team, group), concurrent=concurrent, on_result=judge)
    order = {name: i for i, (name, _) in enumerate(steps)}
    results.sort(key=lambda result: order[result["name"]])
    rec.setdefault("stage2", []).extend(stage2_record(results, kind or group))
    team.save_wo(rec)
    print("\n".join(lines))
    for stopper, notice in STOP_NOTICES.items():
        stopped = [result["name"] for result in results if result.get("stopped_by") == stopper]
        if stopped:
            print(notice.format(steps=", ".join(stopped)), flush=True)
    stale = made_stale(team, rec, restore_build_changes(rec, before, ports=ports), ports=ports)
    if stale:
        rec["stage2"].append({"step": "committed lock files current", "result": "fail", "seconds": 0.0,
                              "group": kind or group})
        team.save_wo(rec)
        print(f"FAIL {rec['wo']}: its build rewrote {', '.join(stale)}, which this work order made stale: it changes "
              f"the manifest that feeds it ({', '.join(sorted({LOCK_MANIFESTS[os.path.basename(f)] for f in stale}))}). "
              "Commit the regenerated file with this work order, or, when another zone owns it, land with that zone's "
              "work order as a set; then run land again.", flush=True)
        return False
    return ok


def test_units(team, rec: dict, zone: str | None=None, files: Iterable[str]=(), *, ports: LandingPorts) -> None:
    """The units of zone (default the record's own) in rec's tree; the results are saved in rec, whose zone stays
    its own. A set tests each member's zone in the first member's tree (Orc-Moot #4053, D382: a copy of the first
    record carrying another member's zone was saved over the first one's record). files: what the landing changed,
    for the packages below a plain owned folder (D460, D527); each caller passes them."""
    if jin2(team.m):
        answer = gate(ports, team, Path(rec["tree"]), base=rec.get("base"),
                      timing=("Stage 2", rec.get("tip", "HEAD"), rec["zone"]))
        rec["result_ids"] = result_ids(answer)
        team.save_wo(rec)
        if answer["exit"]:
            raise SystemExit(GATE)
        return
    zone = zone or rec["zone"]
    if not stage2_steps(team, rec, zone_tests(ports, team, rec["tree"], zone, "land", files=files), "unit", zone=zone, ports=ports):
        sys.exit(GATE)


def check_integration(team, rec: dict, only_docs: bool, files: list[str] | None=None, base: str | None=None, *, ports: LandingPorts) -> list[str]:
    """Stage 2 at land: compile, then run the repo's unit tests (only with CODETEAM_KINDS_BY_NAME
    off: on, units are the lead's record, D495); on a team that runs ccjin, each reached zone's `ccjin run` over its lane's
    jin_checks.unit ids (zone_tests). No integration test step runs here: queue-run
    runs it once for the batch of ready entries (rule 13, D554). Returns the zones the change reaches. files: what the check
    reaches from, default the record's own; a set passes its merged files without saving them in the first member's
    record (D382). base: the commit files were measured from, which lets reach read a changed Cargo.lock (D486)."""
    if jin2(team.m):
        test_units(team, rec, ports=ports)
        return reach(ports, team, rec["tree"], rec["files"] if files is None else files, base=base)
    if only_docs:
        return []
    files = rec["files"] if files is None else files
    zones = reach(ports, team, rec["tree"], files, base=base)
    if not stage2_steps(team, rec, compile_steps(team, rec["tree"], zones, ports=ports), "integration", concurrent=False,
                        kind="compile", ports=ports):
        sys.exit(GATE)
    if not kinds_by_name(getattr(team, "m", {}).get("env", {})):
        if runs_ccjin(team):
            steps = [step for zone in zones for step in zone_tests(ports, team, rec["tree"], zone, "land", files=files)]
        else:
            steps = repo_test_steps(rec["tree"], team.c("unit_tests", "tests/unit"), "unit", "land",
                                    str(ports.zone_tool_path), ports=ports)
        if steps and not stage2_steps(team, rec, steps, "unit", ports=ports):
            sys.exit(GATE)
    return zones
