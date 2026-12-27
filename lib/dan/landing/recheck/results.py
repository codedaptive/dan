import json
import re
from collections.abc import Iterable
from functools import partial
from pathlib import Path

from dan.failures.failing_test_names import failing_test_names
from dan.failures.integration import step_failed
from dan.landing.checks.g7_no_step import g7_no_step
from dan.landing.checks.proof import failures, live_tests, gate, result_ids
from dan.landing.landing.checks import TEST_TEMPLATE
from dan.landing.landing.roots import lane_rec, test_folders
from dan.landing.landing.steps import no_check_judge, step_results
from dan.landing.landing.workspace import team_env
from dan.landing.landing.zone_integration_steps import zone_integration_steps
from dan.landing.queue.plan import compile_steps, repo_integration_steps
from dan.landing.queue.timing import queue_fields, slow_tests_flag
from dan.landing.queue.units import lane_test_key
from dan.landing.reach.paths import in_scope
from dan.landing.shared.commands import GATE, die, git, now, out
from dan.manifest.landing import jin2
from dan.ports.landing import LandingPorts


class CheckoutFailed(Exception):
    def __init__(self, M: str, error: str) -> None:
        super().__init__(error)
        self.M = M
        self.error = error


def itest_checkout(team, M: str, *, ports: LandingPorts) -> Path:
    tree = team.dir / "itest"
    if ports.files.exists(tree):
        r = git(ports, tree, "checkout", "-q", "--detach", M, check=False)
        if r.returncode:
            # Restore test-modified files and overwrite obstructions without cleaning away warm build output.
            r = git(ports, tree, "checkout", "-q", "-f", "--detach", M, check=False)
    else:
        r = git(ports, team.repo, "worktree", "add", "--detach", str(tree), M, check=False)
        if r.returncode and "already registered worktree" in (r.stderr or ""):
            # The folder was deleted and git still lists it (codeteam-jj #4022): -f reuses this path's entry alone.
            r = git(ports, team.repo, "worktree", "add", "-f", "--detach", str(tree), M, check=False)
        if r.returncode == 0:
            ports.exclude([tree])     # the landing tool's own tree and its builds: none of it is backed up (Q-58)
    if r.returncode:
        raise CheckoutFailed(M, r.stderr.strip())
    return tree


def recheck_steps(team, tree: Path, zones: Iterable[str], files: Iterable[str]=(), step_zones: dict[str, str] | None=None, *, ports: LandingPorts) -> tuple[list, list]:
    if jin2(team.m):
        commit = out(ports, tree, "rev-parse", "HEAD")
        answer = gate(ports, team, tree, level="rit")
        row = {"time": now(ports), "M": commit, "result_ids": result_ids(answer)}
        ports.files.append(team.dir / "integration-results.jsonl", json.dumps(row) + "\n")
        if answer["exit"] or out(ports, tree, "rev-parse", "HEAD") != commit:
            die(ports, f"Jin did not prove the queued integration at {commit}", GATE)
        return [], []
    zones, files = list(zones), list(files)
    compile = [step for step in compile_steps(team, tree, zones, ports=ports) if step[0] != "repo gates"]
    by_command = {}

    def noted(team, tree, zone, *args, **kwargs):
        steps = zone_integration_steps(ports, team, tree, zone, *args, **kwargs)
        for _, command in steps:
            by_command.setdefault(command, zone)
        return steps
    build = partial(ports.zone_steps, team, tree, in_scope=in_scope, zone_tests=noted,
                    test_folders=partial(test_folders, ports), rit_roots=ports.rit_roots, lane_rec=lane_rec,
                    lane_test_key=lane_test_key, zone_tool=str(ports.zone_tool_path), test_template=TEST_TEMPLATE)
    tests = build(zones, files, repo_integration_steps=partial(repo_integration_steps, ports=ports))
    stepless = g7_no_step(ports, team, tree, zones, files, tests,
                          lambda zone: build([zone], files, repo_integration_steps=lambda *args, **kwargs: []))
    if step_zones is not None:
        step_zones.update((name, by_command[command]) for name, command in tests if command in by_command)
    return compile, tests + stepless


def integration_result(row: dict, results: list[dict], when: str) -> dict:
    """One recheck's record; a failed step (step_failed) keeps its last lines, its log and its failing tests. A step
    keeps its batch, "compile" or "integration", as "group" when the result has one (D486). A batched recheck's row
    carries "batch", its rows' work orders, and the record keeps it (D553)."""
    return {"time": when, "M": row["M"], "wo": row["wo"], "overlapping": row["overlapping"], "zones": row["zones"],
            **({"batch": row["batch"]} if "batch" in row else {}),
            "tests": [{"name": result["name"], "result": result["outcome"].lower(),
                       "seconds": round(result["seconds"], 1)} | queue_fields(result)
                      | ({"group": result["group"]} if "group" in result else {})
                      | ({key: result[key] for key in ("failing", "log", "tail") if result.get(key)}
                         if step_failed(result["outcome"]) else {}) for result in results]}


RECHECK_LOGS_KEPT = 60


def keep_recheck_logs(team, M: str, results: list[dict], *, ports: LandingPorts) -> None:
    """Save each failed step's (step_failed) whole output to land/recheck-logs/ and name its failing tests:
    zone-tool's records in land/itest are per scope and the next recheck overwrites them (moot #3934,
    2026-11-12: a Mootx01-App failure at 730921fee0 reached the finding with no test name and no log). Drops "text"
    from every result."""
    folder = team.dir / "recheck-logs"
    for result in results:
        text = result.pop("text", None)
        if not step_failed(result["outcome"]) or text is None:
            continue
        result["failing"] = failing_test_names(text)[:20]
        try:
            ports.files.ensure_folder(folder)
            path = folder / f"{M[:10]}-{re.sub(r'[^A-Za-z0-9._-]+', '-', result['name']).strip('-')}.log"
            ports.files.write_text(path, text)
            result["log"] = str(path)
        except OSError as ex:  # A full disk must not lose the recheck's result.
            result["log_error"] = f"{type(ex).__name__}: {ex}"
    try:
        logs = sorted(ports.files.glob(folder, "*.log"), key=lambda p: ports.files.info(p).mtime, reverse=True)
        for old in logs[RECHECK_LOGS_KEPT:]:
            ports.files.remove(old)
    except OSError:
        pass


def recheck_result(team, tree: Path, row: dict, *, ports: LandingPorts) -> dict:
    """A recheck's result at its landing commit: the compile batch, then the integration tests only when every
    compile step passed or was skipped; its logs kept; R-26's slow-tests flag on it when its test steps ran over the
    limit. An integration step that selected no check for a zone holding a test file at M fails (no_check_judge); the
    tree is a git checkout of M, so its files are git's. On a team that runs ccjin, its step's exit stands as the
    tests' result and no step is judged."""
    if jin2(team.m):
        answer = gate(ports, team, tree, level="rit")
        result = integration_result(row, [], now(ports))
        result["result_ids"] = result_ids(answer)
        names = failures(answer)
        if answer["exit"] and not names:
            result["tests"] = [{"name": "Jin", "result": "fail"}]
        else:
            result["tests"] = live_tests(answer, names)
        return result
    step_zones = {}
    compile, tests = recheck_steps(team, tree, row["zones"], row.get("files", []), step_zones, ports=ports)
    env = team_env(ports, team, "integration")
    results = step_results(ports, tree, compile, env, team=team, concurrent=False, keep_text=True, group="compile")
    if not any(step_failed(result["outcome"]) for result in results):
        judge = no_check_judge(ports,
            team, step_zones.get, lambda: [f for f in git(ports, tree, "ls-files", "-z").stdout.split("\0") if f])
        results.extend(step_results(ports, tree, tests, env, team=team, keep_text=True,
                                    group="integration", on_result=judge))
    keep_recheck_logs(team, row["M"], results, ports=ports)
    result = integration_result(row, results, now(ports))
    flag = slow_tests_flag(result["tests"])
    if flag:
        result["slow_tests"] = flag
    return result
