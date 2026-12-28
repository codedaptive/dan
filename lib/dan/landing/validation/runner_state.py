from __future__ import annotations

import json
from datetime import datetime

from dan.landing.records.lines import append_row, read_rows
from dan.landing.review.reports import halted
from dan.landing.shared.commands import now
from dan.landing.shared.names_validate import names_validate
from dan.landing.shared.records import save_record
from dan.manifest.landing import jin2
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team

from .changes import unchanged_since_pass
from .history import validate_due, validation_rows
from .platform_tiers import platform_tiers
from .reservations import reservation_held
from .row_platform import row_platform
from .target import stage6_target
from .tier import alpha_cfg


def _result(row: dict) -> str:
    return row.get("result", "pass" if row.get("exit") == 0 else "fail")


def _label(row: dict) -> str:
    return row["state"] + (f" {row['commit'][:10]}" if "commit" in row else "")


class RunnerState:
    def __init__(self, ports: LandingPorts, team: Team) -> None:
        self.ports = ports
        self.team = team
        self.path = team.dir / "validate-run.state.json"
        self.results = team.dir / "validation-results.jsonl"
        self.current: tuple[str, str | None] | None = None

    def _read(self) -> dict:
        if not self.ports.files.exists(self.path):
            return {}
        return json.loads(self.ports.files.read_text(self.path))

    def report(self) -> None:
        state = self._read()
        holder = f"{state['pid']}, {_label(state)} since {state['since']}" if state else "unknown, state not recorded"
        self.ports.stdout(f"a validation runner is already running: pid {holder}")
        rows = validation_rows(self.ports, self.team)
        last = f"{rows[-1]['commit'][:10]} {_result(rows[-1])}" if rows else "none"
        self.ports.stdout(f"last validated: {last}")
        if not self.team.v55:
            self.ports.stdout("tip: not read (its target is read under the landing lock)")
            return
        tip = stage6_target(self.ports, self.team)
        if tip is None:
            self.ports.stdout("tip: none")
            return
        self.ports.stdout(f"tip {tip[:10]}: {'due' if self._due(rows, tip) else 'not due'}")

    def _due(self, rows: list[dict], tip: str) -> bool:
        if names_validate(self.team) or halted(self.team, ports=self.ports):
            return False
        tier = alpha_cfg(self.ports, self.team)
        if not tier or not validate_due(
            rows, tip, self.ports.clock.now(), float(self.team.c("validate_retry_min", 60)) * 60,
            platforms=[row_platform(t) for t in platform_tiers(self.ports, tier)],
        ):
            return False
        return not (
            not jin2(self.team.m) and not tier.get("local") and tier.get("host")
            and unchanged_since_pass(self.ports, self.team, rows, tip) is None
            and reservation_held(self.ports, tier["host"])
        )

    def recover(self) -> None:
        prior = self._read()
        if prior.get("state") != "validating":
            return
        commit = prior["commit"]
        rows = read_rows(self.ports.files, self.results, missing_ok=True)
        if not any(row.get("commit") == commit and row.get("time")
                   and datetime.fromisoformat(row["time"]) >= datetime.fromisoformat(prior["since"])
                   for row in reversed(rows)):
            when = now(self.ports)
            detail = f"validation runner pid {prior['pid']} validating since {prior['since']}"
            append_row(self.ports.files, self.results, {"time": when, "commit": commit, "result": "interrupted",
                                                        "detail": detail, "tests": []})
            self.ports.stdout(f"{when} Stage 6 validation at {commit[:10]} interrupted: {detail}")
        self.ports.files.remove(self.path)

    def change(self, state: str, commit: str | None = None) -> None:
        if self.current == (state, commit):
            return
        row = {"pid": self.ports.pid, "state": state, "since": now(self.ports)}
        if commit is not None:
            row["commit"] = commit
        save_record(self.ports, self.path, row)
        self.current = state, commit
        self.ports.stdout(f"{row['since']} validation runner: {_label(row)}")

    def ended(self, commit: str, row: dict) -> None:
        outcome = "skipped" if row.get("skipped") else f"ended {_result(row)}"
        self.ports.stdout(f"{now(self.ports)} Stage 6 validation at {commit[:10]} {outcome}")
        self.change("polling")
