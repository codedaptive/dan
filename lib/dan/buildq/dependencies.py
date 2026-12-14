"""One invocation's environment, queue policy and operating system interfaces."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from dan.ports.clock import Clock
    from dan.ports.files import Files
    from dan.ports.git import GitCheckout
    from dan.ports.launchd import Launchd
    from dan.ports.panes import Panes
    from dan.ports.proc import Proc


@dataclass
class SlotRules:
    settled_env: Callable
    labels: Callable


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
    parse_process_table: Callable
    free_gib: Callable
    runner_down_note: Callable
    order_trees: Callable
    sweep_stale_targets: Callable
    prune_reused_trees: Callable


@dataclass
class SlotPorts:
    files: Files
    clock: Clock
    proc: Proc
    launchd: Launchd
    git: GitCheckout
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


@dataclass
class Ports(SlotPorts):
    rules: Rules
    panes: Panes
    cores: int
    priority: int
