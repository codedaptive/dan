"""Jin 2 gates. Only the owner of a worktree may continue past the second batch."""

from pathlib import Path

from dan.landing.landing.workspace import team_env
from dan.landing.queue.followups import report_proof_time
from dan.landing.shared.commands import GATE, die
from dan.model.errors import JinError
from dan.model.jin import Proof
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam


def result_ids(proof: Proof) -> list[str]:
    return list(dict.fromkeys(row["result_id"] for row in proof["tests"] if row["result_id"]))


def failures(proof: Proof) -> set[str]:
    return {row["test"] for row in proof["tests"] if row["disputed"] or row["outcome"] == "fail"}


def live_tests(proof: Proof, failed: set[str]) -> list[dict]:
    """Translate the current store answer for finding routing. Persist only result_ids."""
    return [
        {"name": row["test"], "result": "fail" if row["test"] in failed else "pass", "result_id": row["result_id"]}
        for row in proof["tests"]
    ]


def gate(
    ports: LandingPorts,
    team: LandingTeam,
    folder: Path,
    *,
    base: str | None = None,
    timing: tuple[str, str, str] | None = None,
) -> Proof:
    """Ask Jin to prove the worktree, continuing a partial batch exactly once."""
    env = team_env(ports, team, None)
    tests = {}
    try:
        for _ in range(2):
            proof = ports.jin.prove(folder, base=base, env=env)
            for row in proof["tests"]:
                if not row["answered"]:
                    tests[row["result_id"]] = row
            if proof["exit"] != 5:
                break
    except JinError as exc:
        _cannot_run(ports, team, str(exc))
    code = proof["exit"]
    if code == 4:
        _cannot_run(ports, team, proof["refusal"] or str(proof["findings"]))
    if timing and tests:
        try:
            report_proof_time(ports, team, tests.values(), *timing)
        except Exception as error:
            ports.emit(f"Jin slow-test report failed: {error}", file=ports.stderr())
    if code == 3:
        ports.emit(f"Jin refused: {proof['refusal']}. Send this refusal to the lead with its fix.", file=ports.stderr())
    elif code == 5:
        left = proof["remaining"]
        work = (f"{left} tests in {(left + 59) // 60} batches, or " if left else "") + "discovery or builds"
        ports.emit(
            f"Work remains in {folder} ({work}). Run ccjin prove there until it no longer exits 5, then land again.",
            file=ports.stderr(),
        )
    elif code:
        for row in proof["tests"]:
            if row["outcome"] == "fail" or row["disputed"]:
                ports.emit(f"{row['test']}: result {row['result_id']}", file=ports.stderr())
    return proof


def proven(ports: LandingPorts, team: LandingTeam, folder: Path, commit: str) -> Proof:
    """A store lookup never starts a batch, including on a cold clone."""
    try:
        proof = ports.jin.proven(folder, commit, env=team_env(ports, team, None))
    except JinError as exc:
        _cannot_run(ports, team, str(exc))
    if proof["exit"] == 4:
        _cannot_run(ports, team, proof["refusal"] or f"cannot read proof for {commit}")
    return proof


def _cannot_run(ports, team, detail):
    message = f"Jin cannot run, for creator: {detail}"
    team.notify("creator", "NOTE", message)
    die(ports, message, 1)


def request_gate(ports: LandingPorts, team: LandingTeam, rec: dict, zone_tip: str) -> None:
    answer = gate(ports, team, Path(rec["tree"]), base=zone_tip)
    rec["result_ids"] = result_ids(answer)
    if answer["exit"]:
        team.save_wo(rec)
        die(ports, f"not-joined {rec['wo']}: Jin did not prove the request", GATE if answer["exit"] == 3 else 1)
