from __future__ import annotations

from contextlib import nullcontext

from dan.landing.landing.documentation import comment_only_squash
from dan.landing.review.reports import halted
from dan.landing.shared.names_validate import names_validate
from dan.landing.validation.changes import unchanged_since_pass
from dan.landing.validation.log import skip_comment_only, skip_validation
from dan.manifest.landing import jin2
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team

from .history import last_pass, stage6_passed, validate_due, validation_rows
from .install import validate_lock
from .platform_tiers import platform_tiers
from .promotion import stage7
from .queue import drive_buildq_restart
from .reservations import host_reserved
from .row_platform import row_platform
from .runner_state import RunnerState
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


def run_validation_tick(ports: LandingPorts, team: Team, tier: dict, C: str) -> tuple[dict, tuple | None]:
    rows = validation_rows(ports, team)
    at_commit = [row for row in rows if row["commit"] == C]
    pending = [t for t in platform_tiers(ports, tier)
               if not stage6_passed([r for r in at_commit if row_platform(r) == row_platform(t)], C)]
    if not pending:
        return at_commit[-1] if at_commit else {}, None
    with ports.jin_operation(ports.clock.new_sid()) if jin2(team.m) else nullcontext():
        row = _skip_platforms(ports, team, C, rows, pending, "platforms" in tier)
        if row is None:
            row, job = _run_platforms(ports, team, pending, C)
        else:
            job = None
            if row["result"] == "skipped":
                return row, None
        if (job is None and "platforms" not in tier) or stage6_passed(validation_rows(ports, team), C):
            promote_validated(ports, team, C, row)
    return row, job


def _skip_platforms(ports: LandingPorts, team: Team, C: str, rows: list[dict], pending: list[dict],
                    named: bool) -> dict | None:
    base = last_pass(rows, C) if team.v55 else None
    options = [{"platform": t["platform"]} for t in pending] if named else [{}]
    if base is not None and comment_only_squash(ports, team, C, base=base):
        for kwargs in options:
            row = skip_comment_only(ports, team, C, **kwargs)
        return row
    if jin2(team.m) or (P := unchanged_since_pass(ports, team, rows, C)) is None:
        return None
    for kwargs in options:
        row = skip_validation(ports, team, C, P, **kwargs)
    return row


def _run_platforms(ports: LandingPorts, team: Team, tiers: list[dict], C: str) -> tuple[dict, tuple | None]:
    job = None
    for tier in tiers:
        local = tier.get("local") and not jin2(team.m)
        with (stage_admit(ports, "Stage 6", f"validation at {C[:10]}") if local else nullcontext()):
            if job is None:
                job = (ports.clock.now(), lambda: f"Stage 6 validation at {C[:10]}")
            row = validate_one(ports, team, tier, C)
    return row, job


def due_validation(ports: LandingPorts, team: Team) -> tuple[dict, str] | None:
    """The tier and commit to validate now, or None. None on a team whose manifest names validate (no run, no G9)."""
    if names_validate(team) or halted(team, ports=ports):
        return None
    C = stage6_target(ports, team)
    tier = alpha_cfg(ports, team)
    rows = validation_rows(ports, team)
    if tier and validate_due(
        rows, C, ports.clock.now(), float(team.c("validate_retry_min", 60)) * 60,
        platforms=[row_platform(t) for t in platform_tiers(ports, tier)],
    ):
        if (not jin2(team.m) and not tier.get("local") and tier.get("host") and unchanged_since_pass(ports, team, validation_rows(ports, team), C) is None
                and host_reserved(ports, tier["host"], C)):
            return None
        return tier, C
    return None


def cmd_validate_run(ports: LandingPorts, team: Team, a) -> dict | None:
    """Run due validations, one runner per team (validate-run.lock); return the last run's row.

    Each run holds validate_lock, so the clone stays on its commit until the run ends; the poll sleep does not hold
    it, so another command may move the clone between runs."""
    ports.line_buffered_stdout()
    state = RunnerState(ports, team)
    token = ports.files.lock(team.dir / "validate-run.lock", timeout=0, mode=0o666, truncate=True)
    if token is None:
        state.report()
        return None
    try:
        state.recover()
        while True:
            drive_buildq_restart(ports, team)
            if runner_restart(ports, team, "validate-run"):
                return None
            row = None
            job = None
            due = due_validation(ports, team)
            if due is None:
                state.change("polling")
            else:
                if runner_restart(ports, team, "validate-run"):
                    return None
                tier, commit = due
                state.change("waiting on lock", commit)
                with validate_lock(ports, team):
                    state.change("validating", commit)
                    row, job = run_validation_tick(ports, team, tier, commit)
                    state.ended(commit, row)
            if runner_restart(ports, team, "validate-run", job):
                return row
            if a.once:
                return row
            ports.clock.sleep(float(team.c("validate_poll_s", 60)))
    finally:
        ports.files.unlock(token)
