import sys

from dan.model.errors import ProcessError
from dan.paths.env_name import env_name
from dan.zone.constants import COULD_NOT_RUN
from dan.zone.run_not_started import run_not_started
from dan.zone.run_slot_argv import run_slot_argv
from dan.zone.run_slot_fault_line import run_slot_fault_line
from dan.zone.run_slot_missing import RunSlotMissing


def run_on_new_slot(test_args, *, ports):
    sys.stdout.flush()
    sys.stderr.flush()
    try:
        child = ports.proc.start_job(
            run_slot_argv([sys.executable, str(ports.root / "bin/zone-tool"), "test", *test_args], ports=ports),
            cwd=str(ports.cwd), env={**ports.env, env_name("CODETEAM_BUILD_JOBS"): str(ports.build_jobs(None))},
            watch=True)
    except (RunSlotMissing, ProcessError) as e:
        run_not_started(e)
        return 2
    errors, more = b"", True
    try:
        while more:
            more, chunks = ports.proc.pump(child, 0.5)
            errors += b"".join(data for stream, data in chunks if stream == 2)
    finally:
        ports.proc.close_output(child)
    rc = ports.proc.wait(child)
    if fault := run_slot_fault_line(rc, errors.decode("utf-8", "replace")):
        print(fault, file=sys.stderr, flush=True)
    return COULD_NOT_RUN if fault else rc
