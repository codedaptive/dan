from typing import TYPE_CHECKING

from dan.model.team import Session

from .record_end import record_end

if TYPE_CHECKING:
    from .runtime import Runtime


def end_run(rt: "Runtime", s: Session, rec: dict, ended_at: float, exit_code: int | None,
            end_reason: str | None = None) -> None:
    record_end(rec, ended_at, exit_code, end_reason)
    code = f", exit code {exit_code}" if exit_code is not None else ""
    line = (f"run end {s.display} at {rec['address']}: ended_at {ended_at}{code}"
            f", delivered {rec['delivered_count']}, redelivered {rec['redelivered_count']}")
    if end_reason is not None:
        line += f", end_reason {end_reason}"
    rt.log(line)
