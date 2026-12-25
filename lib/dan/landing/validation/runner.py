from __future__ import annotations

from contextlib import nullcontext

from dan.landing.review.reports import halted
from dan.landing.validation.changes import unchanged_since_pass
from dan.landing.validation.log import skip_validation
from dan.manifest.landing import jin2
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team

from .history import validate_due, validation_rows
from .install import validate_lock
from .queue import drive_buildq_restart
from .reservations import host_reserved
from .services import runner_restart
from .stages import stage_admit
from .target import stage6_target
from .tier import alpha_cfg
from .validate import validate_one


def run_validation_tick(ports: LandingPorts, team: Team, tier: dict, C: str) -> tuple[dict | None, tuple | None]:
    if not jin2(team.m) and (P := unchanged_since_pass(ports, team, validation_rows(ports, team), C)) is not None:
        return skip_validation(ports, team, C, P), None
    with (stage_admit(ports, "Stage 6", f"validation at {C[:10]}") if tier.get("local") and not jin2(team.m) else nullcontext()):
        job = (ports.clock.now(), lambda: f"Stage 6 validation at {C[:10]}")
        row = validate_one(ports, team, tier, C)
    return row, job


def due_validation(ports: LandingPorts, team: Team) -> tuple[dict, str] | None:
    """The tier and commit to validate now, or None."""
    if halted(team, ports=ports):
        return None
    C = stage6_target(ports, team)
    tier = alpha_cfg(ports, team)
    if tier and validate_due(validation_rows(ports, team), C, ports.clock.now(), float(team.c("validate_retry_min", 60)) * 60):
        if (not jin2(team.m) and not tier.get("local") and tier.get("host") and unchanged_since_pass(ports, team, validation_rows(ports, team), C) is None
                and host_reserved(ports, tier["host"], C)):
            return None
        return tier, C
    return None


def _validation_summary(row: dict) -> str:
    summary = f"validation {row['commit'][:10]} {row['result']}"
    parts = ", ".join(f"{key} {row[key]:.0f} s" for key in ("queued", "ran") if key in row)
    return f"{summary} ({parts})" if parts else summary


def cmd_validate_run(ports: LandingPorts, team: Team, a) -> dict | None:
    """Run due validations, one runner per team (validate-run.lock); return the last tick's row.
    Print each row's commit, result and available queue and run times.

    Each run holds validate_lock, so the clone stays on its commit until the run ends; the poll sleep does not hold
    it, so another command may move the clone between runs."""
    ports.line_buffered_stdout()
    token = ports.files.lock(team.dir / "validate-run.lock", timeout=0, mode=0o666, truncate=True)
    if token is None:
        ports.stdout("a validation runner is already running")
        return None
    try:
        while True:
            drive_buildq_restart(ports, team)
            if runner_restart(ports, team, "validate-run"):
                return None
            row = None
            job = None
            due = due_validation(ports, team)
            if due is not None:
                if runner_restart(ports, team, "validate-run"):
                    return None
                with validate_lock(ports, team):
                    row, job = run_validation_tick(ports, team, *due)
                if row is not None:
                    ports.stdout(_validation_summary(row))
            if runner_restart(ports, team, "validate-run", job):
                return row
            if a.once:
                return row
            ports.clock.sleep(float(team.c("validate_poll_s", 60)))
    finally:
        ports.files.unlock(token)
