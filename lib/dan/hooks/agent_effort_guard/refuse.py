from dan.failures.append_fault import append_fault
from dan.failures.raise_repeated_fault import raise_repeated_fault
from dan.hooks.agent_effort_guard.one_line import one_line
from dan.hooks.session import Session
from dan.model.harness import BrokenRule
from dan.model.new_stored_names import NEW_STORED
from dan.model.worktree_team import worktree_team
from dan.paths.fault_log import fault_log_path


def refuse(ctx: Session, broken: BrokenRule, agent: str) -> int:
    """Give the caller the rule's text, write one shared fault line or say it was not written, and return 2."""
    def send(target: str, text: str) -> None:
        ctx.ports.proc.spawn_detached([
            str(ctx.CT_HOME / "v2" / "bin" / "codeteam2"), "say", str(ctx.manifest), "general", NEW_STORED.sender,
            "NOTE", target, text])

    print(broken.reason, file=ctx.stderr)
    log = fault_log_path(ctx.HOME)
    reason = f"{broken.rule}: agent {agent}, model {broken.model}, harness {broken.harness}"
    try:
        append_fault(ctx.ports.files, ctx.ports.clock, log, tool="hooks", version="unknown",
                     reason=reason, folder=str(ctx.cwd), minutes_lost=0)
    except OSError as error:
        print(f"The fault line was not written: {one_line(error)}.", file=ctx.stderr)
    else:
        try:
            raise_repeated_fault(ctx.ports.files, ctx.ports.clock, log, reason, ctx.ORC, send,
                                 tool="hooks", team=worktree_team(ctx.cwd))
        except Exception as error:
            print(f"Could not send the NOTE about a repeated fault: {one_line(error)}.", file=ctx.stderr)
    return 2
