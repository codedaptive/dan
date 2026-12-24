from pathlib import Path

from dan.buildq.queue import Queue
from dan.buildq.slot.admission import ensure_runner, wait_in_queue, write_job
from dan.buildq.slot.always_refused import AlwaysRefused
from dan.buildq.slot.fault_reason import fault_reason
from dan.buildq.slot.quiet_ports import quiet_ports
from dan.buildq.slot.settle_unused import settle_unused
from dan.paths.queue import queue_path

NOT_STARTED = "; ARGV did not start"


def always_turn(ports, name: str, args: list[str], *, binary: str, deadline: float | None) -> Path:
    """A ticket for an --always command: its job file, once the runner marks it running. Strict: no twin, no join, no
    fallback. A queue fault raises AlwaysRefused(7) with a reason saying ARGV did not start, a deadline passed (or a
    grant started after it) raises AlwaysRefused(4), and the command never runs after either. A job already written
    is settled at once, queued or granted meanwhile; only when that write fails is it left for the runner to settle."""
    until = None if deadline is None else ports.clock.now() + deadline
    try:
        q = queue_path(ports.env, ports.expand, lambda: ports.root)
        jf = write_job(ports, q, name, args, binary=binary, always=True)
    except Exception as e:
        raise AlwaysRefused(7, fault_reason(e) + NOT_STARTED) from e
    try:
        wait_in_queue(quiet_ports(ports), q, jf, ensure_runner(ports, q), deadline=until)
        started = (Queue(ports, q).read(jf.stem) or {}).get("started")
        if until is not None and isinstance(started, (int, float)) and started > until:
            raise AlwaysRefused(4, "no ticket before the deadline")
    except Exception as e:
        refused = e if isinstance(e, AlwaysRefused) else AlwaysRefused(7, fault_reason(e) + NOT_STARTED)
        if not settle_unused(ports, jf, refused.reason):
            refused.reason += f"; job {jf.stem} could not be withdrawn and is left for the runner to settle"
        refused.job_file = jf
        raise refused from e
    return jf
