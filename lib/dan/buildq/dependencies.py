"""One invocation's environment, queue policy and operating system interfaces."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from dan.buildq.admission import busy_teams, pool_totals
from dan.paths.env_name import env_name

if TYPE_CHECKING:
    from dan.buildq.runner.job_jin import JobJin
    from dan.buildq.slot.index_ready import IndexReady
    from dan.ports.clock import Clock
    from dan.ports.files import Files
    from dan.ports.git import GitCheckout
    from dan.ports.launchd import Launchd
    from dan.ports.panes import Panes
    from dan.ports.proc import Proc


LAUNCH_ENV = env_name("CODETEAM_BUILDQ_LAUNCH")


@dataclass
class SlotRules:
    settled_env: Callable


@dataclass
class Rules(SlotRules):
    """Existing shared rules also used by callers outside the build queue."""
    clean_settled_env: Callable
    class_pick: Callable
    pool_admits: Callable
    tree_busy: Callable
    team_slot: Callable
    team_counts: Callable
    startable: Callable
    job_port: Callable
    settings: Callable
    watch: Callable
    tree_cpu: Callable
    free_gib: Callable
    runner_down_note: Callable
    order_trees: Callable
    sweep_stale_targets: Callable
    prune_reused_trees: Callable
    pool_totals: Callable = pool_totals
    busy_teams: Callable = busy_teams


@dataclass
class SlotPorts:
    files: Files
    clock: Clock
    proc: Proc
    launchd: Launchd
    git: GitCheckout
    ting_index: IndexReady
    rules: SlotRules
    root: Path
    home: Path
    cwd: Path
    env: dict[str, str]
    pid: int
    uid: int
    python: str
    ticket_suffix: Callable[[], str]
    expand: Callable[[str | Path], Path]
    report: Callable[[str], None]
    write_stream: Callable[[int, bytes], None]
    ting_sync: Callable


@dataclass
class Ports(SlotPorts):
    rules: Rules
    jin: JobJin
    panes: Panes
    host: str
    cores: int
    priority: int
    emit: Callable[[str], None]
