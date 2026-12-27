from pathlib import Path

from dan.failures.append_fault import append_fault
from dan.landing.folders.changes import own_work_tree, uncommitted, uncontained_tip
from dan.landing.folders.save_push_remote import save_push_remote
from dan.landing.shared.fault_notice import fault_notice
from dan.manifest.reader import runs_ccjin
from dan.model.errors import JjError, WujiRefused
from dan.model.text_without_credentials import text_without_credentials
from dan.paths.fault_log import fault_log_path
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.zone.storage import is_file

NOT_PUSHED = 7
HARNESS_FILES = (".lead-keep", "wait-pid.sh")


def _dirty(ports: LandingPorts, team: Team, rec: dict, tree: Path) -> str:
    lines = uncommitted(ports, rec, except_records=not runs_ccjin(team)).split("\n")
    for name in HARNESS_FILES:
        path = tree / name
        if f"?? {name}" in lines and not ports.files.is_link(path) and is_file(path, ports=ports):
            lines.remove(f"?? {name}")
    return "\n".join(lines)


def _failure(ports: LandingPorts, team: Team, tree: Path, label: str, error: JjError) -> int:
    answer = error.answer if isinstance(error, WujiRefused) else {}
    outcome = answer.get("outcome", "push-failed")
    ports.output(f"{label}: not pushed: ccwuji save-push {outcome}")
    for line in answer.get("lines", [str(error)]):
        ports.output(text_without_credentials(line))
    record = append_fault(ports.files, ports.clock, fault_log_path(ports.home), tool="ccwuji", version="unknown",
                          reason=f"save-push-{outcome} {label}", folder=str(tree), minutes_lost=0)
    fault_notice(ports, team, record)
    return NOT_PUSHED


def save_push_checkpoint(ports: LandingPorts, team: Team, rec: dict, step: str, *, removal: bool = False) -> int:
    if save_push_remote(ports, team) is None:
        return 0
    tree = Path(rec["tree"])
    if removal and not (ports.files.is_dir(tree) and own_work_tree(ports, tree)):
        return 0
    label = f"{step} {rec['wo']}"
    if dirty := _dirty(ports, team, rec, tree):
        ports.output(f"{label}: uncommitted changes in {tree}; commit them (ccwuji save) first\n{dirty}")
        return NOT_PUSHED
    if removal and uncontained_tip(ports.git_history, str(tree), rec["zone"]) is None:
        return 0
    if ports.git_history.resolve(str(tree)) == rec.get("checkpoint"):
        return 0
    try:
        answer = ports.history.wuji.save_push(tree)
    except JjError as error:
        return _failure(ports, team, tree, label, error)
    if removal and answer.get("unsaved"):
        ports.output(f"{label}: kept {tree}; unsaved paths: {', '.join(answer['unsaved'])}")
        return NOT_PUSHED
    rec["checkpoint"] = ports.git_history.resolve(str(tree))
    if ports.files.exists(team.wo_file(rec["wo"])):
        team.save_wo(rec)
    return 0
