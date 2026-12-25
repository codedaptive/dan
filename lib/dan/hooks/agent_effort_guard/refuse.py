from dan.failures.append_fault import append_fault
from dan.model.harness import BrokenRule
from dan.paths.fault_log import fault_log_path


def refuse(ctx, broken: BrokenRule, agent: str) -> int:
    """Give the caller the rule's text, write one shared fault line, and return the refusing exit status."""
    print(broken.reason, file=ctx.stderr)
    try:
        append_fault(ctx.ports.files, ctx.ports.clock, fault_log_path(ctx.HOME), tool="hooks", version="unknown",
                     reason=f"{broken.rule}: agent {agent}, model {broken.model}, harness {broken.harness}",
                     folder=str(ctx.cwd), minutes_lost=0)
    except OSError:
        pass
    return 2
