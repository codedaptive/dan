"""One landing invocation. Native services are supplied by the program at startup."""
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol, TextIO

from dan.ports.ccjin import Jin, ReceiptJin
from dan.ports.clock import Clock
from dan.ports.git import GitIndex, HistoryGit
from dan.ports.launchd import Launchd
from dan.ports.landing_review import IndexBackup, ToolCommand
from dan.ports.proc import Proc
from dan.ports.session import WorktreePorts


class LandingDocs(Protocol):
    def append_docs_job(self, team_root: Path, squash: str, commit: str, requests: list[str], files: list[str]) -> int: ...
    def pending_docs_jobs(self, team_root: Path) -> list[dict]: ...
    def docs_next(self, team_root: Path) -> dict | None: ...
    def docs_done(self, team_root: Path, number: int) -> None: ...


@dataclass(kw_only=True, repr=False, eq=False)
class LandingPorts(WorktreePorts):
    clock: Clock
    proc: Proc = field(init=False)
    git_history: HistoryGit = field(init=False)
    git_index: GitIndex = field(init=False)
    zone_tool_path: Path
    here: Path
    environment: Callable[[], dict[str, str]]
    emit: Callable
    stderr: Callable[[], TextIO]
    python: str
    uid: int
    launchd: Launchd = field(init=False)
    manifest_scope: Callable
    zone_ports: Callable = field(init=False)
    zone_tool: Callable
    find_tool: Callable
    which: Callable
    load_walls: Callable
    commit_files: Callable = field(init=False)
    exclude_build_dirs: Callable
    graph: str
    ting: str
    merged_bases: set[str] = field(default_factory=set)
    dispatch: Callable[[], tuple[Callable, Mapping[str, Callable]]] = field(init=False)

    env: Mapping[str, str] = field(init=False)
    pid: int = field(init=False)
    history: object = field(init=False)
    history_report: Callable = field(init=False)
    command_error: Callable = field(init=False)
    build_dirs: Callable = field(init=False)
    exclude: Callable = field(init=False)
    jin: Jin = field(init=False)
    receipts: ReceiptJin = field(init=False)
    ccjin_answer: Callable = field(init=False)
    ccjin_run_args: Callable = field(init=False)
    commit_receipts: Callable = field(init=False)
    ensure_zone_branch: Callable = field(init=False)
    exit_on_paused: Callable = field(init=False)
    fresh_failed_receipts: Callable = field(init=False)
    in_cover: Callable = field(init=False)
    join_base: Callable = field(init=False)
    landing_members: Callable = field(init=False)
    loose_owned_tests: Callable = field(init=False)
    not_joined: Callable = field(init=False)
    own_check_ids: Callable = field(init=False)
    own_checks_scope: Callable = field(init=False)
    record_row: Callable = field(init=False)
    request_partners: Callable = field(init=False)
    set_partners: Callable = field(init=False)
    source_mtimes: Callable = field(init=False)
    tree_files: Callable = field(init=False)
    try_exclusive: Callable = field(init=False)
    v55_zones: Callable = field(init=False)
    wuji_base: Callable = field(init=False)
    wuji_partner: Callable = field(init=False)
    zone_coordinator: Callable = field(init=False)
    zone_integration_tests: Callable = field(init=False)
    zone_set: Callable = field(init=False)
    close_published_fixes: Callable = field(init=False)
    commit_header: Callable = field(init=False)
    docs_seat_squash: Callable = field(init=False)
    file_lock: Callable = field(init=False)
    generated_key: Callable = field(init=False)
    made_after_approval: Callable = field(init=False)
    published_row: Callable = field(init=False)
    reaching_tests: Callable = field(init=False)
    save_approval: Callable = field(init=False)
    sent_back_records: Callable = field(init=False)
    run_tool: ToolCommand = field(init=False)
    backup: IndexBackup = field(init=False)
    output: Callable = field(init=False)
    error: Callable[[str], None] = field(init=False)
    local_load: Callable[[], float] = field(init=False)
    workflow: object = field(init=False)
    history_git: Callable = field(init=False)
    docs_queue: Callable[[], LandingDocs] = field(init=False)
    root: Path = field(init=False)
    entry: Path = field(init=False)
    home: Path = field(init=False)
    own: str = field(init=False)
    land_tool_env: str = field(init=False)
    stage_sequence: Iterator[int] = field(init=False)
    reservation_said: set[tuple] = field(init=False)
    capacity_driver: str = field(init=False)
    stdout: Callable = field(init=False)
    localtime: Callable = field(init=False)
    team: Callable = field(init=False)
    reservations: Callable = field(init=False)
    commit_of: Callable = field(init=False)
    program_modules: Callable = field(init=False)
    refresh_lanes: Callable = field(init=False)
    buildq_dir: Callable = field(init=False)
    ccjin_has_checks: Callable = field(init=False)
    hold_receipts: Callable = field(init=False)
    line_buffered_stdout: Callable = field(init=False)
    runner_jobs: Callable = field(init=False)
    bin_dir: Path = field(init=False)
    cwd: Callable[[], Path] = field(init=False)
    child_env: Callable[..., dict[str, str]] = field(init=False)
    runner: str = field(init=False)
    timeout_error: type[Exception] = field(init=False)
    zit_lock: Callable = field(init=False)
    merged_base: Callable = field(init=False)
    merged_landing: Callable = field(init=False)
    parallelism: int = field(init=False)
    diagnostic: Callable = field(init=False)

    carried_check: Callable = field(init=False)
    ccjin_g7_steps: Callable = field(init=False)
    ccjin_units_proven: Callable = field(init=False)
    check_slot_steps: Callable = field(init=False)
    code_package_folder: Callable = field(init=False)
    code_read_docs: Callable = field(init=False)
    cut_partners: Callable = field(init=False)
    diff_plus_lines: Callable = field(init=False)
    doc_fix_crew_docs: Callable = field(init=False)
    doc_fix_crew_refusal: Callable = field(init=False)
    held_squash_rows: Callable = field(init=False)
    hold_squash: Callable = field(init=False)
    hold_stamp: Callable = field(init=False)
    interface_blast: Callable = field(init=False)
    itest_lock: Callable = field(init=False)
    keep_stage2_records: Callable = field(init=False)
    land_one: Callable = field(init=False)
    lane_branch_head: Callable = field(init=False)
    lane_cleanup_landing: Callable = field(init=False)
    lane_entry_moved: Callable = field(init=False)
    lane_entry_refused: Callable = field(init=False)
    lane_hold_moved: Callable = field(init=False)
    lane_hold_moved_owed: Callable = field(init=False)
    moved_line: Callable = field(init=False)
    moves_after_lock: Callable = field(init=False)
    queue_batch: Callable = field(init=False)
    recheck_at: Callable = field(init=False)
    recheck_slow_report: Callable = field(init=False)
    release_squash: Callable = field(init=False)
    retry_gates_open: Callable = field(init=False)
    retry_zone_moves: Callable = field(init=False)
    rit_roots: Callable = field(init=False)
    seed_zones: Callable = field(init=False)
    sent_back_open: Callable = field(init=False)
    serial_results: Callable = field(init=False)
    term_handlers: Callable = field(init=False)
    unlanded_commits: Callable = field(init=False)
    unscoped_reach: Callable = field(init=False)
    v54_orc_refusal: Callable = field(init=False)
    warm_itest: Callable = field(init=False)
    zone_check_ids: Callable = field(init=False)
    zone_steps: Callable = field(init=False)

    @property
    def session(self):
        return self.env.get("CODETEAM_SESSION")

    @property
    def actor(self):
        return self.env.get("CODETEAM_SESSION", "?")

    @property
    def hang_window(self):
        return self.env.get("CODETEAM_HANG_WINDOW", "600")
