import json
import signal
from collections.abc import Callable
from pathlib import Path

from dan.jin.argv import proof_level
from dan.jin.proof import read_proof
from dan.model.errors import GitError, JinError, ProcessError
from dan.paths.env_name import env_name
from dan.timefmt.env_seconds import env_seconds
from dan.zone.ccjin_exit import NO_VERDICT
from dan.zone.jin_proof_base import jin_proof_base
from dan.zone.ports import Ports
from dan.zone.print_proof import print_proof
from dan.zone.run_stop_tree import stop_tree


def run_proof(root: Path, stopped: Callable[[], bool], *, ports: Ports) -> int:
    level = proof_level(root, ports.env)
    print(f"ccjin prove --level {level}", flush=True)
    tick = env_seconds(env_name("CODETEAM_BUILDQ_TICK"), 1, env=ports.env)
    try:
        base = jin_proof_base(root, ports=ports)
    except (GitError, OSError, ValueError) as error:
        print(f"ccjin comparison base unavailable: {error}")
        return NO_VERDICT
    folder = Path(ports.files.temporary_folder(prefix="zt-"))
    try:
        for attempt in range(2):
            log = folder / f"answer-{attempt}"
            try:
                pid = ports.jin.start_prove(root, level=level, env=ports.env, log=str(log), nice=None,
                                            **({"base": base} if base else {}))
            except (ProcessError, JinError) as error:
                print(f"ccjin prove cannot run: {error}")
                return NO_VERDICT
            try:
                while (rc := ports.proc.wait(pid, timeout=tick)) is None:
                    if stopped():
                        return stop_tree(pid, 10, ports=ports)
            except KeyboardInterrupt:
                ports.proc.kill_tree(pid, signal.SIGTERM)
                raise
            answer = _read_answer(log, ports=ports)
            if rc != 5 or stopped():
                break
        return _verdict(answer, rc)
    finally:
        ports.files.remove_tree(folder)


def _read_answer(log: Path, *, ports: Ports) -> dict:
    """The last JSON object line of the merged output, or {}. Every other non-empty line is printed."""
    try:
        lines = ports.files.read_text(log, errors="replace").split("\n")
    except OSError:
        return {}
    answer = {}
    for at in reversed(range(len(lines))):
        try:
            value = json.loads(lines[at])
        except ValueError:
            continue
        if isinstance(value, dict):
            answer = value
            del lines[at]
            break
    for line in lines:
        if line.strip():
            print(line)
    return answer


def _verdict(answer: dict, rc: int) -> int:
    try:
        proof = read_proof(answer)
    except JinError:
        proof = None
    if proof is None or proof["exit"] != rc:
        print(f"ccjin prove cannot run: ccjin prove exited {rc}: invalid answer")
        return NO_VERDICT
    return print_proof(proof)
