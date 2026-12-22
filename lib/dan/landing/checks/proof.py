"""Jin gates and result IDs."""

from pathlib import Path

from dan.landing.checks.proof_cause import proof_cause
from dan.landing.checks.tool_fault import ToolFault
from dan.landing.folders.ting_index import forget_folder, index_folder
from dan.landing.landing.workspace import team_env
from dan.landing.queue.followups import report_proof_time
from dan.landing.shared.commands import GATE, die
from dan.model.errors import GitError, JinError
from dan.model.jin import Proof, TestResult
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam


def result_ids(proof: Proof) -> list[str]:
    return list(dict.fromkeys(row["result_id"] for row in proof["tests"] if row["result_id"]))


def _failed_rows(proof: Proof) -> list[TestResult]:
    return [row for row in proof["tests"] if row["disputed"] or row["outcome"] in ("fail", "error")]


def failures(proof: Proof) -> set[str]:
    return {row["test"] for row in _failed_rows(proof)}


def live_tests(proof: Proof, failed: set[str]) -> list[dict]:
    """Translate the current store answer for finding routing. Persist only result_ids."""
    return [
        {"name": row["test"], "result": "fail" if row["test"] in failed else "pass", "result_id": row["result_id"]}
        for row in proof["tests"]
    ]


def _emit_failure(ports: LandingPorts, proof: Proof) -> None:
    if proof["exit"] == 3:
        ports.emit(f"{proof_cause(proof)}. Send this refusal to the lead with its fix.", file=ports.stderr())
        return
    rows = _failed_rows(proof)
    for row in rows:
        message = f": {row['message']}" if row.get("message") else ""
        ports.emit(f"{row['test']}: result {row['result_id']}{message}", file=ports.stderr())
    if not rows:
        ports.emit(proof_cause(proof), file=ports.stderr())
    for finding in proof["findings"][0 if rows else 1:]:
        ports.emit(str(finding), file=ports.stderr())


def gate(
    ports: LandingPorts,
    team: LandingTeam,
    folder: Path,
    *,
    level: str,
    base: str | None = None,
    faults: bool = False,
    timing: tuple[str, str, str] | None = None,
) -> Proof:
    try:
        proof = ports.jin.prove(folder, level=level, base=base, env=team_env(ports, team, None))
    except JinError as exc:
        if faults:
            raise ToolFault(str(exc)) from exc
        _cannot_run(ports, team, str(exc))
    code = proof["exit"]
    if code == 5:
        die(ports, f"Jin could not answer: {proof['refusal'] or proof_cause(proof)}", GATE)
    if code == 4:
        reason = proof["refusal"] or str(proof["findings"])
        if faults:
            raise ToolFault(reason)
        _cannot_run(ports, team, reason)
    tests = [row for row in proof["tests"] if not row["answered"] and row["result_id"]]
    if timing and tests:
        try:
            report_proof_time(ports, team, tests, *timing)
        except Exception as error:
            ports.emit(f"Jin slow-test report failed: {error}", file=ports.stderr())
    if code:
        _emit_failure(ports, proof)
    return proof


def prove_commit(ports: LandingPorts, team: LandingTeam, commit: str, *, faults: bool = False) -> Proof:
    """Prove the requested revision in isolation. With faults=True, raise ToolFault if Jin cannot run."""
    return prove_at(ports, team, commit, level="rit", base=commit + "^", faults=faults)


def prove_at(
    ports: LandingPorts, team: LandingTeam, commit: str, *, level: str, base: str | None, faults: bool = False
) -> Proof:
    repo = str(team.repo)
    ports.git_history.prune_worktrees(repo)
    scratch = Path(ports.files.temporary_folder(prefix="dan-proof-"))
    tree = scratch / "tree"
    try:
        ports.git_history.add_worktree(repo, str(tree), commit, detached=True)
        try:
            index_folder(ports, tree)
            return gate(ports, team, tree, level=level, base=base, faults=faults)
        finally:
            forget_folder(ports, tree)
            _remove_proof_tree(ports, repo, tree)
    finally:
        ports.files.discard_folder(scratch)


def _remove_proof_tree(ports: LandingPorts, repo: str, tree: Path) -> None:
    try:
        ports.git_history.remove_worktree(repo, str(tree), force=1)
    except GitError as error:
        warning = f"Proof worktree cleanup failed: {error}"
        try:
            ports.git_history.prune_worktrees(repo)
        except GitError as prune_error:
            warning += f"; prune failed: {prune_error}"
        ports.emit(" ".join(warning.splitlines()), file=ports.stderr())


def _cannot_run(ports, team, detail):
    message = f"Jin cannot run, for creator: {detail}"
    team.notify("creator", "NOTE", message)
    die(ports, message, 1)


def request_gate(ports: LandingPorts, team: LandingTeam, rec: dict, zone_tip: str) -> None:
    answer = gate(ports, team, Path(rec["tree"]), level="zut", base=zone_tip)
    rec["result_ids"] = result_ids(answer)
    if not answer["exit"]:
        return
    team.save_wo(rec)
    message = (f"not-joined {rec['wo']}: Jin did not prove the request "
               f"(level zut, --base {zone_tip}, Jin exit {answer['exit']}): {proof_cause(answer)}")
    if answer["exit"] == 3:
        die(ports, message, GATE)
    failed = failures(answer)
    if not failed:
        die(ports, message, 1)
    from dan.landing.checks.base_reds import base_reds

    brought = base_reds(ports, team, failed, key=rec["wo"], commit=zone_tip, request_tree=str(rec["tree"]))
    if brought:
        die(ports, f"{message}; brought by this change: {', '.join(sorted(brought))}", 1)
