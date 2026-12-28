from dan.model.retire_outcome import RetireOutcome
from dan.ports.cli import CommandPorts


def report_retire_outcomes(ports: CommandPorts, outcomes: list[RetireOutcome]) -> None:
    for outcome in outcomes:
        reason = f" ({outcome.reason})" if outcome.reason else ""
        ports.out(f"retire {outcome.fact_id}: {outcome.state}{reason}")
    if any(outcome.state in ("still active", "unknown") for outcome in outcomes):
        raise SystemExit(1)
