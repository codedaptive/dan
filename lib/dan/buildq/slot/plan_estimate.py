from dan.buildq.dependencies import SlotPorts
from dan.buildq.slot.parse_estimate import parse_estimate
from dan.model.errors import ProcessError


_PLAN_TIMEOUT = 30


def plan_estimate(ports: SlotPorts, tool: str, args: list[str]) -> float | None:
    split = args.index("--") if "--" in args else len(args)
    head = [a for a in args[:split] if a != "--json" and not a.startswith("--json=")]
    try:
        result = ports.proc.run(
            [tool, *head, "--plan", *args[split:]],
            cwd=str(ports.cwd), env=dict(ports.env), timeout=_PLAN_TIMEOUT, capture="stdout",
        )
    except ProcessError:
        return None
    return parse_estimate(result.text()) if result.returncode == 0 else None
