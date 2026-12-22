"""Jin gates and result IDs."""

from pathlib import Path

from dan.jin.refusal_text import refusal_text
from dan.landing.folders.ting_index import forget_folder, index_folder
from dan.landing.landing.workspace import team_env
from dan.landing.queue.followups import report_proof_time
from dan.landing.shared.commands import GATE, die
from dan.model.errors import JinError
from dan.model.jin import Proof
from dan.model.prove_once import prove_once
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam


def result_ids(proof: Proof) -> list[str]:
    return list(dict.fromkeys(row["result_id"] for row in proof["tests"] if row["result_id"]))


def failures(proof: Proof) -> set[str]:
    return {row["test"] for row in proof["tests"] if row["disputed"] or row["outcome"] in ("fail", "error")}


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
    level: str,
    base: str | None = None,
    timing: tuple[str, str, str] | None = None,
) -> Proof:
    proof, remains = prove_once(
        lambda root, **kw: _prove(ports, team, Path(root), **kw), str(folder), level=level, base=base
    )
    code = proof["exit"]
    if code == 4:
        _cannot_run(ports, team, refusal_text(proof["refusal"]) or str(proof["findings"]))
    tests = [row for row in proof["tests"] if not row["answered"] and row["result_id"]]
    if timing and tests:
        try:
            report_proof_time(ports, team, tests, *timing)
        except Exception as error:
            ports.emit(f"Jin slow-test report failed: {error}", file=ports.stderr())
    if code == 3:
        ports.emit(
            f"Jin refused: {refusal_text(proof['refusal']) or str(proof['findings'])}. "
            "Send this refusal to the lead with its fix.",
            file=ports.stderr(),
        )
    elif code:
        for row in proof["tests"]:
            if row["outcome"] in ("fail", "error") or row["disputed"]:
                ports.emit(f"{row['test']}: result {row['result_id']}", file=ports.stderr())
        if remains is not None:
            ports.emit(remains, file=ports.stderr())
    return proof


def prove_commit(ports: LandingPorts, team: LandingTeam, commit: str) -> Proof:
    """Historical gates must prove the requested revision, independent of the live checkout."""
    scratch = Path(ports.files.temporary_folder(prefix="dan-proof-"))
    tree = scratch / "tree"
    try:
        ports.git_history.add_worktree(str(team.repo), str(tree), commit, detached=True)
        try:
            index_folder(ports, tree)   # Jin refuses a folder Ting has not indexed (Wuji #15485)
            return gate(ports, team, tree, level="rit", base=commit + "^")
        finally:
            forget_folder(ports, tree)
            ports.git_history.remove_worktree(str(team.repo), str(tree), force=1)
    finally:
        ports.files.discard_folder(scratch)


def _prove(ports, team, folder, level, base):
    try:
        return ports.jin.prove(folder, level=level, base=base, env=team_env(ports, team, None))
    except JinError as exc:
        _cannot_run(ports, team, str(exc))


def _cannot_run(ports, team, detail):
    message = f"Jin cannot run, for creator: {detail}"
    team.notify("creator", "NOTE", message)
    die(ports, message, 1)


def request_gate(ports: LandingPorts, team: LandingTeam, rec: dict, zone_tip: str) -> None:
    answer = gate(ports, team, Path(rec["tree"]), level="zut", base=zone_tip)
    rec["result_ids"] = result_ids(answer)
    if answer["exit"]:
        team.save_wo(rec)
        die(ports, f"not-joined {rec['wo']}: Jin did not prove the request", GATE if answer["exit"] == 3 else 1)
