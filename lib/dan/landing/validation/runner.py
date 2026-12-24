from __future__ import annotations

from contextlib import nullcontext

from dan.landing.review.reports import halted
from dan.landing.shared.migration import move_tip, runner_unmoved, stage_rows
from dan.landing.validation.changes import unchanged_since_pass
from dan.landing.validation.log import skip_validation
from dan.manifest.landing import jin2
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team

from .history import stage6_passed, validate_due, validation_rows
from .install import validate_lock
from .promotion import stage7
from .queue import drive_buildq_restart
from .reservations import host_reserved
from .services import runner_restart
from .stages import stage_admit
from .target import PromotionRefused, stage6_target
from .tier import alpha_cfg
from .validate import validate_one


def promote_validated(ports: LandingPorts, team: Team, C: str, row: dict) -> None:
    """Stage 7 on a passing validation; never under [land] v55, where the base moves at publish (G8)."""
    if team.v55 or not stage6_passed([row], C):
        return
    try:
        stage7(ports, team, C)
    except PromotionRefused as ex:
        ports.diagnostic(f"Stage 7 refused at {C[:10]}: {ex}")


def run_validation_tick(ports: LandingPorts, team: Team, tier: dict, C: str) -> tuple[dict | None, tuple | None]:
    # Before Stage 6 admission, so a commit that needs no run neither runs nor waits, here or on a reserved host
    # (due_validation lets it through) (SPEC v5.5 Stage 7 step 1, creator #7311).
    if not jin2(team.m) and (P := unchanged_since_pass(ports, team, validation_rows(ports, team), C)) is not None:
        row = skip_validation(ports, team, C, P)
        promote_validated(ports, team, C, row)
        return row, None
    with (stage_admit(ports, "Stage 6", f"validation at {C[:10]}") if tier.get("local") and not jin2(team.m) else nullcontext()):
        job = (ports.clock.now(), lambda: f"Stage 6 validation at {C[:10]}")
        row = validate_one(ports, team, tier, C)
    # A promotion's docs stamp may need Stage 2 admission, so release Stage 6 first.
    promote_validated(ports, team, C, row)
    return row, job


def due_validation(ports: LandingPorts, team: Team) -> tuple[dict, str] | None:
    """The tier and commit to validate now, or None. The v5.4 move (runner_unmoved, move_tip) does not hold a
    [land] v55 team, whose target is the base's tip."""
    if halted(team, ports=ports) or (not team.v55 and runner_unmoved(ports, team, "validate-run")):
        return None
    C = stage6_target(ports, team)
    tier = alpha_cfg(ports, team)
    rows = stage_rows(team, validation_rows(ports, team), None if team.v55 else move_tip(ports, team))
    if tier and validate_due(rows, C, ports.clock.now(), float(team.c("validate_retry_min", 60)) * 60):
        # A reserved host holds only a run that is needed: run_validation_tick skips one that is not (SPEC v5.5
        # Stage 7 step 1, creator #7311), and a skip never touches the host.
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
