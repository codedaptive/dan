from dan.failures.append_fault import append_fault
from dan.hooks.agent_effort_guard.one_line import one_line
from dan.model.harness import BrokenRule
from dan.paths.fault_log import fault_log_path


def refuse(ctx, broken: BrokenRule, agent: str) -> int:
    """Give the caller the rule's text, write one shared fault line or say it was not written, and return 2."""
    print(broken.reason, file=ctx.stderr)
    try:
        append_fault(ctx.ports.files, ctx.ports.clock, fault_log_path(ctx.HOME), tool="hooks", version="unknown",
                     reason=f"{broken.rule}: agent {agent}, model {broken.model}, harness {broken.harness}",
                     folder=str(ctx.cwd), minutes_lost=0)
    except OSError as error:
        print(f"The fault line was not written: {one_line(error)}.", file=ctx.stderr)
    return 2
