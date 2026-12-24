from dan.buildq.slot.always_args import always_args
from dan.buildq.slot.always_command import always_command
from dan.buildq.slot.always_refused import AlwaysRefused
from dan.buildq.slot.job_record import job_record
from dan.buildq.slot.write_record import write_record


def always_exec(ports, args: list[str]) -> list[str]:
    """The exec arguments of `codeteam-slot --always ARGS`. A refusal comes before ARGV starts, so it writes the
    --record FILE, when one is known, with started and ran_s null before it is raised."""
    record = None
    try:
        deadline, record, argv = always_args(args)
        return always_command(ports, deadline, argv, record=record)
    except AlwaysRefused as refused:
        if path := record or refused.record:
            write_record(ports, path, job_record(ports, refused.job_file, withdrawn=True), refused.code)
        raise
