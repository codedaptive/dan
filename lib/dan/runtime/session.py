from functools import partial
from threading import Lock

from dan.manifest.landing import land_v55, landing, landing_branch
from dan.manifest.launch import SESSION_ENV_DEFAULTS, auto_mode_environment
from dan.model.patrol import PATROL_DEAD_MIN, PATROL_IDLE_MIN, WAIT_STAGE
from dan.runtime import exclusions as _backups_jobs
from dan.runtime import git as _git_jobs
from dan.runtime import planning as _planning_jobs
from dan.runtime import policy as _policy_jobs
from dan.runtime import roles_landing as _roles_landing_jobs
from dan.runtime.api_resume import activity as _activity_jobs
from dan.runtime.api_resume import builds as _builds_jobs
from dan.runtime.api_resume import cleanup as _cleanup_jobs
from dan.runtime.api_resume import removal as _removal_jobs
from dan.runtime.api_resume import requests as _requests_jobs
from dan.runtime.api_resume import resume as _resume_jobs
from dan.runtime.api_resume import sweep as _sweep_jobs
from dan.runtime.api_resume import wake as _wake_jobs
from dan.runtime.api_resume.activity import _unit_open
from dan.runtime.api_resume.branch_sweep import swept_request_backup
from dan.runtime.api_resume.branches import branch_refs
from dan.runtime.api_resume.requests import _request_branch
from dan.runtime.doors import accept as _accept_jobs
from dan.runtime.doors import checks as _checks_jobs
from dan.runtime.doors import integration as _integration_jobs
from dan.runtime.doors import ready as _ready_jobs
from dan.runtime.doors import squash as _squash_jobs
from dan.runtime.doors.checks import check_feature, feature_rec, refuse_if_landing
from dan.runtime.doors.ready import ready_text, step_source
from dan.runtime.doors.squash import squash_message
from dan.runtime.git import flat, git_error_line, short
from dan.runtime.init import checks as _init_checks_jobs
from dan.runtime.init import plan as _plan_jobs
from dan.runtime.init import provision as _provision_jobs
from dan.runtime.init.plan import init_tiers, land_entries, lane_start
from dan.runtime.policy import approval_mode, review_mode
from dan.runtime.roles_landing import landing_note

from . import role_text
from .approvals import Approvals
from .backups import Backups
from .bundle import Bundle
from .commands import Commands
from .idle import Idle
from .lanes import Lanes
from .launch import Launch
from .ledger import Ledger
from .output import Output
from .packages import Packages
from .patrol import Patrol
from .pins import Pins
from .planning import Planning
from .preflight import preflight_lookup
from .promotion import Promotion
from .provision import SKILLS_MARK, Provision, link_team_skills
from .published import Published
from .records import Records
from .registry import Registry
from .role_values import RoleValues
from .roles import Roles
from .say import Say
from .scripts import Scripts
from .seats import Seats
from .sleep import Sleep
from .snapshots import Snapshots
from .status import Status
from .team import Team, _TeamPaths, _TeamSessions, _TeamTiers
from .teardown import Teardown
from .terminal import Terminal
from .transcript import Transcript
from .trust import Trust
from .typing_panes import TypingPanes
from .watch import Watch
from .worktrees import Worktrees


class Session(
    Approvals,
    Backups,
    Bundle,
    Commands,
    Idle,
    Lanes,
    Launch,
    Ledger,
    Output,
    Packages,
    Patrol,
    Pins,
    Planning,
    Promotion,
    Provision,
    Published,
    Records,
    Registry,
    RoleValues,
    Roles,
    Say,
    Scripts,
    Seats,
    Sleep,
    Snapshots,
    Status,
    Teardown,
    Terminal,
    Transcript,
    Trust,
    TypingPanes,
    Watch,
    Worktrees,
):
    """One team session. Runtime jobs share the same effects and per-load state."""

    from dan.runtime.api_resume.accepted import retire_approved, sweep_landed_worktrees
    from dan.runtime.api_resume.branch_sweep import (
        delete_github_copies,
        sweep_landed_branches,
    )
    from dan.runtime.api_resume.branches import (
        branch_leftovers,
        cmd_branch_audit,
        kept_branches,
    )
    from dan.runtime.api_resume.builds import (
        _merged_idle_unit,
        _remove_merged_unit,
        sweep_builds_and_units,
    )
    from dan.runtime.api_resume.cleanup import (
        sweep_land_tmp,
        sweep_orphan_worktrees,
        sweep_scratchpads,
    )
    from dan.runtime.api_resume.removal import _remove_wt
    from dan.runtime.api_resume.requests import (
        _ledger_rows_for,
        drop_approved_request_branches,
        drop_request_branches,
        sweep_closed_requests,
    )
    from dan.runtime.api_resume.resume import cmd_compact_now, resume_api_stalled
    from dan.runtime.api_resume.settings import (
        API_RESUME_LINE,
        BUILD_DIRS,
        BUILD_IDLE_HOURS,
        CRON_JOBS,
        LAND_TMP_AGE_HOURS,
        REQUEST_BUILD_IDLE_HOURS,
        SCRATCH_AGE_HOURS,
        SWEEP_BRANCH_KINDS,
    )
    from dan.runtime.api_resume.sweep import cmd_sweep, cmd_sweep_branches
    from dan.runtime.api_resume.wake import cmd_wake, cron_lock
    from dan.runtime.doors.accept import (
        cmd_accept,
        cmd_remove_worktree,
        cmd_sweep_accepted,
    )
    from dan.runtime.doors.checks import (
        FEATURE_RE,
        FEATURE_SUBJECT,
        FEATURE_TRAILER,
        LANE_TRAILER,
        OWN_TRAILERS,
        lane_worktree,
        unit_worktree,
    )
    from dan.runtime.doors.cmd_pull_down import cmd_pull_down
    from dan.runtime.doors.features import (
        cmd_approve,
        cmd_backup,
        cmd_retire,
        cmd_squash,
        cmd_unit,
    )
    from dan.runtime.doors.integration import cmd_discard, cmd_integrate, cmd_promote
    from dan.runtime.doors.push import cmd_push_up
    from dan.runtime.doors.ready import cmd_ready, cmd_register, require_ready
    from dan.runtime.doors.squash import merge_into
    from dan.runtime.doors.warm_exchange import warm_exchange
    from dan.runtime.git import clean_git_locks
    from dan.runtime.guides import cmd_link_guides
    from dan.runtime.init.create import cmd_init
    from dan.runtime.init.plan import init_plan, init_worktrees
    from dan.runtime.init.provision import (
        add_herdr_team,
        halt_new_team,
        install_catalog,
        make_designer_home,
        run_land_entries,
        trust_step,
    )
    from dan.runtime.roles_landing import designer_landing, landing_promotion_v55

    _unit_open = staticmethod(_unit_open)
    swept_request_backup = staticmethod(swept_request_backup)
    branch_refs = staticmethod(branch_refs)
    git_error_line = staticmethod(git_error_line)
    _request_branch = staticmethod(_request_branch)
    check_feature = staticmethod(check_feature)
    feature_rec = staticmethod(feature_rec)
    refuse_if_landing = staticmethod(refuse_if_landing)
    ready_text = staticmethod(ready_text)
    step_source = staticmethod(step_source)
    squash_message = staticmethod(squash_message)
    short = staticmethod(short)
    flat = staticmethod(flat)
    land_entries = staticmethod(land_entries)
    lane_start = staticmethod(lane_start)
    init_tiers = staticmethod(init_tiers)
    approval_mode = staticmethod(approval_mode)
    review_mode = staticmethod(review_mode)
    landing_note = staticmethod(landing_note)

    landing = staticmethod(landing)
    landing_branch = staticmethod(landing_branch)
    land_v55 = staticmethod(land_v55)
    SESSION_ENV_DEFAULTS = SESSION_ENV_DEFAULTS
    _TeamSessions = _TeamSessions
    _TeamPaths = _TeamPaths
    _TeamTiers = _TeamTiers
    TMUX_START_WAIT_S = 60  # 10 seconds missed at load 54.6.
    CLAUDE_ENTRIES = ("agents", "skills", "rules", "hooks", "commands", "settings.json")
    MESSAGE_TYPES = ("REQUEST", "ANSWER", "NOTE", "STATUS", "BUG", "PUSHED", "DONE", "READY")
    TERMINAL_APP = "Terminal"
    _TEAM_LOCK = None
    _RT = None
    LAUNCH_GRACE_MIN = 10
    PATROL_DEAD_MIN = PATROL_DEAD_MIN
    PATROL_IDLE_MIN = PATROL_IDLE_MIN
    WAIT_STAGE = WAIT_STAGE
    SKILLS_MARK = SKILLS_MARK
    # LIFTED (micro-wormhole): rapid launches used to fail silently under
    # Ghostty 1.3.1 despite successful spawn. Keep pacing with Terminal.app.
    TERMINAL_LAUNCH_MIN_INTERVAL_SECONDS = 10
    _last_terminal_launch = 0.0
    PROCESS_RULE = role_text.PROCESS_RULE
    PROCESS_RULE_NO_OWNER = role_text.PROCESS_RULE_NO_OWNER
    PROCESS_RULE_CODETEAM = role_text.PROCESS_RULE_CODETEAM
    LAND_ORC_BULLETS = role_text.LAND_ORC_BULLETS
    LAND_ORC_BULLETS_V55 = role_text.LAND_ORC_BULLETS_V55
    LAND_ORC_APPROVAL_V55 = role_text.LAND_ORC_APPROVAL_V55
    LAND_ORC_FINDINGS_V55 = role_text.LAND_ORC_FINDINGS_V55
    LAB_LAND_ORC_BULLETS = role_text.LAB_LAND_ORC_BULLETS
    CCJIN = role_text.CCJIN

    def __init__(self, ports):
        super().__init__(ports)

        # The v2 manifest subclasses the actual Team class. Each program owns
        # its callbacks and its own bound subclass, even across repeated loads.
        class SessionTeam(Team):
            session = self

        self.Team = SessionTeam
        self.link_team_skills = partial(link_team_skills, ports)
        self.TOOL_DIR = ports.checkout
        self.TOOL = self.TOOL_DIR / "bin" / "codeteam"
        self.COMPACT_AFTER_H = float(ports.env.get("CT_COMPACT_HOURS", "3"))
        self.EXIT_AFTER_H = float(ports.env.get("CT_EXIT_HOURS", "1"))
        self.SWAP_IDLE_MIN = float(ports.env.get("CT_SWAP_IDLE_MIN", PATROL_IDLE_MIN))
        self._terminal_launch_lock = Lock()
        self.preflight_lookup = partial(preflight_lookup, progress=lambda: ports.stderr())
        self.usage = None
        self._lane_process = partial(_activity_jobs._lane_process, ports)
        self._worktrees = partial(_activity_jobs._worktrees, ports)
        self._someone_inside = partial(_activity_jobs._someone_inside, ports)
        self.refresh_live_cwds = partial(_activity_jobs.refresh_live_cwds, ports)
        self._last_activity = partial(_activity_jobs._last_activity, ports)
        self._build_dirs = partial(_activity_jobs._build_dirs, ports)
        self._zone_zit_free = partial(_builds_jobs._zone_zit_free, ports)
        self.newest_mtime = partial(_cleanup_jobs.newest_mtime, ports)
        self.remove_inside = partial(_cleanup_jobs.remove_inside, ports)
        self._landed = partial(_removal_jobs._landed, ports)
        self._has_own_change = partial(_removal_jobs._has_own_change, ports)
        self._remote_heads = partial(_requests_jobs._remote_heads, ports)
        self.api_error_stall = partial(_resume_jobs.api_error_stall, ports)
        self.branches_swept_by_loop = partial(_sweep_jobs.branches_swept_by_loop, ports)
        self.run_elsewhere = partial(_wake_jobs.run_elsewhere, ports)
        self.tm_exclude_team = partial(_backups_jobs.tm_exclude_team, ports)
        self._worktree_of = partial(_accept_jobs._worktree_of, ports)
        self._in_lane = partial(_accept_jobs._in_lane, ports)
        self.tier_worktree = partial(_checks_jobs.tier_worktree, ports)
        self.require_clean = partial(_checks_jobs.require_clean, ports)
        self.require_record = partial(_checks_jobs.require_record, ports)
        self.changed_paths = partial(_checks_jobs.changed_paths, ports)
        self.walls_refusals = partial(_checks_jobs.walls_refusals, ports)
        self.read_picks = partial(_integration_jobs.read_picks, ports)
        self.ready_names = partial(_ready_jobs.ready_names, ports)
        self.originals = partial(_squash_jobs.originals, ports)
        self.push_range = partial(_squash_jobs.push_range, ports)
        self.carried_trailers = partial(_squash_jobs.carried_trailers, ports)
        self.squash_onto = partial(_squash_jobs.squash_onto, ports)
        self.unit_provenance = partial(_squash_jobs.unit_provenance, ports)
        self._git_env = partial(_git_jobs._git_env, ports)
        self.git = partial(_git_jobs.git, ports)
        self.out = partial(_git_jobs.out, ports)
        self.common_dir = partial(_git_jobs.common_dir, ports)
        self.branch_exists = partial(_git_jobs.branch_exists, ports)
        self.ref_exists = partial(_git_jobs.ref_exists, ports)
        self.is_dirty = partial(_git_jobs.is_dirty, ports)
        self.checkout_of = partial(_git_jobs.checkout_of, ports)
        self.move_branch = partial(_git_jobs.move_branch, ports)
        self.commit_tree = partial(_git_jobs.commit_tree, ports)
        self.head_branch = partial(_git_jobs.head_branch, ports)
        self.repo_name_of = partial(_git_jobs.repo_name_of, ports)
        self.mission_missing = partial(_init_checks_jobs.mission_missing, ports)
        self.repo_access_missing = partial(_init_checks_jobs.repo_access_missing, ports)
        self.claude_settings_missing = partial(_init_checks_jobs.claude_settings_missing, ports)
        self.hand_step_missing = partial(_init_checks_jobs.hand_step_missing, ports)
        self.detached_on_base = partial(_plan_jobs.detached_on_base, ports)
        self.run_check_team = partial(_provision_jobs.run_check_team, ports)
        self.add_docs_seat = partial(_provision_jobs.add_docs_seat, ports)
        self.cut_base = partial(_planning_jobs.cut_base, ports)
        self.codegraph_run = partial(_planning_jobs.codegraph_run, ports)
        self.history_problem = partial(_policy_jobs.history_problem, ports)
        self.land_template = partial(_roles_landing_jobs.land_template, ports)

    def launch_environment(self):
        return auto_mode_environment(self.home(), self.TOOL_DIR)

    @property
    def _CWDS(self):
        return self.ports.state.cwds

    @_CWDS.setter
    def _CWDS(self, value):
        self.ports.state.cwds = value

    @property
    def _REMOTE_HEADS(self):
        return self.ports.state.remote_heads
