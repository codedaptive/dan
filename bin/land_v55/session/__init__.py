"""land_v55.session: bin/codeteam's code, one top-level function or class per file named after it, loaded by bind into
bin/codeteam's own globals.

- <section>/<name>.py: every function and class of codeteam, in a folder per section of the code (git, manifest,
  worktrees, roles, init (cmd_init and its docs/new-team.md steps: the hand-step checks mission_missing,
  repo_access_missing, claude_settings_missing and hand_step_missing; install_catalog, make_designer_home,
  halt_new_team, run_check_team; land_entries, the codeteam-land verbs init runs, and run_land_entries, which runs
  them; add_herdr_team, the herdr plugin listing; init_plan, its --dry-run lines; trust_step, the ~/.claude.json
  trust step; add_docs_seat, the docs seat's [[assistants]] entry for a new team), trust, launch (with
  launch_flags, launch_exports and launch_settings: a session's claude flags, exported variables and --settings),
  status, say, guides, watch, doors, snapshots, pins, sleep, runtime, api_resume, teardown, main; output holds
  say_line and warn). class Team is Team.py with its methods in three private bases beside it (_TeamSessions,
  _TeamTiers, _TeamPaths). A section's module-level values shared through bind (settings, texts, caches) are in its
  _constants.py, which names them in __all__; a value private to one file stays in that file.
- <name>.py here: the [land] v55 and landing session, seat-files (the files each seat reads, by kind),
  role-text, branch-audit, teardown, init (with its tiers,
  worktree plan and refusal of a landing branch's checkout: init_tiers, init_worktrees, refuse_landing_checkout),
  status, preflight-lookup (with its plan record: plan_record_path, record_plan), G1's plan-check (receipt_path, the
  validation/jin/ and .jin/ paths at the repository top that plan_findings gives no unplanned-file row and plan_walls
  judges, plan_findings, land_module, its load of codeteam-land for its walls verdict and filing findings, cut_base
  (the commit a request's changes are read from),
  plan_walls (the zone's walls) and plan_check),
  package-ownership and branch-sweep functions (its backup read and its GitHub-copy delete).
- rt/, watch_agent/, check_team/, type_all/, question/, continue_tool/, own/, check_manifests/: the functions of
  bin/codeteam-rt, bin/watch-agent, bin/codeteam-check-team, bin/codeteam-type-all, bin/codeteam-question,
  bin/codeteam-continue, bin/codeteam-own and bin/codeteam-check-manifests, one per file; each tool loads its own
  folder by path through _tool_load.py. preflight_lookup/: the private helpers of preflight_lookup.py, which loads
  them itself. None of these is in FILES, except watch_agent/'s transcript readers (records_of through
  helper_state): the patrol judges leads by them, so FILES binds them into codeteam as well, while watch-agent
  still loads its whole folder through _tool_load.

Host rule, as in land_v55/__init__.py: every FILES file annotates a module global `host`, and its code writes each name
of bin/codeteam's namespace (functions, classes, constants, imported modules) as `host.<name>`, a call to a function
of its own file included (preflight_lookup, unowned_packages, plan_record_path, receipt_path,
retire_todo_step, runs_ccjin, ccjin_values and swept_request_backup read none; record_plan imports its own json
and sys);
annotations are never evaluated (from __future__ import annotations) and keep bare names. A
global that a function assigns is written as `host.<name> = ...`, which writes the namespace. bind sets each file's
`host` before the file runs, to an object that reads and writes the namespace it is handed at call time, so a patch on
bin/codeteam reaches these functions, and two loads of bin/codeteam never share one.

bin/codeteam loads this file by path and binds these names into its own globals; codeteam-land never binds them.
package_checks.py and record_ignore_checks.py are not in FILES: codeteam-check-team loads each by path.
package_checks.py reads no host.
"""
import importlib.util
from pathlib import Path
from types import ModuleType

# Every file bind runs, in bin/codeteam's order: a file's name is in the namespace before a later file's definition
# reads it (a default argument, a base class, a decorator).
FILES = ("output/say_line", "output/warn", "git/_git_env", "git/git", "git/out", "git/clean_git_locks",
         "git/common_dir", "git/branch_exists", "git/ref_exists", "git/is_dirty", "git/checkout_of",
         "git/move_branch", "git/commit_tree", "git/short", "git/flat", "git/head_branch", "git/repo_name_of",
         "manifest/_TeamSessions", "manifest/_TeamTiers", "manifest/_TeamPaths", "manifest/Team",
         "manifest/load_json", "manifest/save_json", "manifest/tool_version", "manifest/_constants",
         "manifest/release_team_lock", "manifest/load_team", "manifest/resolve_base",
         "manifest/discover_lanes", "manifest/lane_repo", "manifest/lane_branch", "manifest/lane_wt",
         "manifest/_zone_folder_lane", "manifest/zone_fallback", "launch/say_zone_fallback",
         "manifest/lane_cwd", "manifest/lane_ledger_dir",
         "worktrees/remember", "worktrees/guard_push", "worktrees/ensure_branch", "worktrees/ensure_worktree",
         "worktrees/_codegraph_exe",
         "worktrees/unregister_codegraph", "worktrees/backup", "worktrees/link", "worktrees/_constants",
         "worktrees/link_team_skills", "worktrees/ours", "worktrees/foreign_claude", "worktrees/provision_refusal",
         "worktrees/provision_claude", "worktrees/relink_claude", "worktrees/make_session_folders",
         "worktrees/fill_rule_template", "worktrees/sync_bundle_folder", "worktrees/bundle_settings",
         "worktrees/install_bundle", "worktrees/seed_claude_home", "roles/coord_name", "roles/render",
         "roles/process_owner",
         "roles/land_cmd", "roles/docs_model", "roles/history_words", "roles/common_values",
         "roles/_constants", "roles/deciders", "roles/ready_recipients", "roles/tier_recipient",
         "roles/base_recipients", "roles/branch_rows",
         "roles/lab_lands", "roles/land_role_values", "roles/approval_role_values", "roles/land_orc_bullets",
         "roles/landing_promotion",
         "roles/promotion_text", "roles/retire_todo_step", "roles/folders_section", "roles/sync_lanes",
         "roles/runs_ccjin", "roles/ccjin_values", "roles/render_roles", "init/mission_missing",
         "init/repo_access_missing", "init/claude_settings_missing", "init/hand_step_missing",
         "init/install_catalog", "init/make_designer_home", "init/halt_new_team", "init/run_check_team",
         "init/land_entries", "init/run_land_entries", "init/add_herdr_team", "init/init_plan", "init/trust_step",
         "init/add_docs_seat", "init/cmd_init", "trust/launch_dirs",
         "trust/trust_folders", "trust/cmd_trust",
         "launch/_constants", "launch/reserve_terminal_launch_slot", "launch/transcript_exists", "launch/transcript_here",
         "launch/resume_here", "launch/session_live",
         "launch/launch_target",
         "launch/launch_flags", "launch/launch_exports", "launch/launch_settings",
         "launch/write_launch_script", "launch/cmd_launch", "launch/osa", "launch/windows_mode",
         "launch/window_for", "launch/tmux", "launch/tmux_setup", "launch/tmux_attached", "launch/tmux_add",
         "launch/open_terminal", "launch/write_restart_file", "status/detached_worktrees", "status/cmd_status",
         "say/chan_key", "say/session_of", "say/peer_inbox", "say/drop", "say/deliver", "say/post",
         "say/forward_link", "say/cmd_say", "guides/cmd_link_guides", "watch/watch_channels", "watch/own_names",
         "watch/cmd_roles",
         "watch/addressed_to", "watch/_owning_session", "watch/cmd_watch", "watch/cmd_rotate",
         "doors/lane_worktree", "doors/unit_worktree", "doors/tier_worktree",
         "doors/require_clean", "doors/require_record", "doors/originals", "doors/push_range",
         "doors/_constants", "doors/carried_trailers", "doors/squash_message", "doors/check_feature",
         "doors/feature_rec", "doors/squash_onto", "doors/merge_into", "doors/cmd_unit", "doors/cmd_squash",
         "doors/cmd_backup", "doors/warm_exchange", "doors/changed_paths", "doors/walls_refusals",
         "doors/refuse_if_landing", "doors/cmd_push_up", "doors/cmd_sweep_accepted", "doors/cmd_pull_down",
         "doors/ready_text", "doors/ready_names", "doors/require_ready", "doors/step_source",
         "doors/cmd_register", "doors/cmd_ready", "doors/cmd_integrate", "doors/read_picks",
         "doors/cmd_promote", "doors/cmd_discard", "doors/cmd_approve", "doors/cmd_retire",
         "doors/_worktree_of", "doors/_in_lane", "doors/unit_provenance", "doors/cmd_accept",
         "doors/cmd_remove_worktree", "snapshots/cmd_snapshot", "snapshots/cmd_drop", "pins/cmd_repin",
         "sleep/waiting_files", "sleep/tab_of", "sleep/live_tabs", "sleep/cmd_nudge",
         "sleep/await_file", "sleep/awaited", "sleep/cmd_await", "sleep/tell_waiting_lanes",
         "sleep/waiting_for", "sleep/cmd_sleep", "runtime/_constants", "runtime/_rt", "runtime/registry_file",
         "runtime/registry_txn", "runtime/launched_claude", "runtime/settle_launching",
         "runtime/transcript_of", "runtime/cmd_procreg", "runtime/session_channel", "runtime/last_activity",
         "runtime/typed_off", "runtime/type_into", "runtime/owned_pane",
         "runtime/type_checked", "runtime/idle_reply",
         "runtime/put_to_sleep", "runtime/_order_age_min", "runtime/_landing_holds", "watch_agent/records_of",
         "watch_agent/text_of", "watch_agent/tool_calls", "watch_agent/children_of", "watch_agent/child_state",
         "watch_agent/waits_on", "watch_agent/still_running", "watch_agent/loop_module",
         "watch_agent/seat_of", "watch_agent/herdr_of", "watch_agent/session_ended", "watch_agent/dead_record",
         "watch_agent/helper_state",
         "runtime/lead_states", "runtime/_row_waits", "runtime/lane_states", "runtime/lane_work",
         "runtime/transcript_quiet_min", "runtime/done_quiet_min", "runtime/oldest_waiting",
         "runtime/swap_out", "runtime/_lead_paths", "runtime/cmd_patrol", "runtime/cmd_tick",
         "api_resume/_constants", "api_resume/api_error_stall", "api_resume/resume_api_stalled",
         "api_resume/cmd_wake", "api_resume/cmd_compact_now", "api_resume/cmd_branch_audit",
         "api_resume/kept_branches", "api_resume/approval_mode", "api_resume/review_mode",
         "api_resume/history_problem",
         "session_path_head", "session_env", "seat_files",
         "land_template", "landing_note", "landing_promotion_v55", "designer_landing",
         "v55_mirror", "branch_refs", "local_leftovers", "patrol_preamble", "remote_backup_warning",
         "detached_on_base", "v55_provision", "preflight_lookup", "codegraph_run",
         "preflight_lookup_cli", "lane_start", "status_summary", "unowned_packages",
         "refuse_unowned_packages", "sweep_backups", "delete_github_copies", "plan_record_path", "record_plan",
         "receipt_path", "plan_findings", "land_module", "cut_base", "plan_walls", "plan_check", "init_tiers", "refuse_landing_checkout",
         "init_worktrees", "read_published_rows", "published_wos", "published_times", "v55_wo_finished",
         "v55_req_finished",
         "api_resume/branch_leftovers", "api_resume/swept_request_backup",
         "api_resume/sweep_landed_branches",
         "api_resume/git_error_line", "api_resume/branches_swept_by_loop", "api_resume/run_elsewhere",
         "api_resume/cmd_sweep_branches", "api_resume/cron_lock", "api_resume/newest_mtime",
         "api_resume/remove_inside", "api_resume/_lane_process", "api_resume/sweep_scratchpads",
         "api_resume/sweep_orphan_worktrees", "api_resume/sweep_land_tmp", "api_resume/_worktrees",
         "api_resume/_unit_open", "api_resume/_someone_inside", "api_resume/refresh_live_cwds",
         "api_resume/_last_activity", "api_resume/_build_dirs", "api_resume/_landed",
         "api_resume/_has_own_change", "api_resume/sweep_landed_worktrees", "api_resume/sweep_closed_requests",
         "api_resume/_request_branch", "api_resume/_remote_heads", "api_resume/drop_request_branches",
         "api_resume/_ledger_rows_for", "api_resume/drop_approved_request_branches",
         "api_resume/retire_approved", "api_resume/_remove_wt", "api_resume/_zone_zit_free",
         "api_resume/_merged_idle_unit", "api_resume/_remove_merged_unit",
         "api_resume/sweep_builds_and_units",
         "api_resume/tm_exclude_team", "api_resume/cmd_sweep", "teardown/wait_for_exit",
         "teardown/cmd_teardown", "main/main")


class _Host:
    """bin/codeteam's namespace as attributes, read and written at each access. Every name is the namespace's, dunders
    included: host.__doc__ is codeteam's usage text (main's argparse description), not this docstring."""

    def __init__(self, namespace: dict) -> None:
        object.__setattr__(self, "_namespace", namespace)

    def __getattribute__(self, name: str) -> object:
        try:
            return object.__getattribute__(self, "_namespace")[name]
        except KeyError:
            raise AttributeError(name) from None

    def __setattr__(self, name: str, value: object) -> None:
        object.__getattribute__(self, "_namespace")[name] = value


def bind(namespace: dict) -> dict:
    """Run each file of FILES, in order, as a fresh module whose host reads namespace, and write its names into
    namespace as it goes: a _constants file's __all__, else the one named after the file. Return {name: value}."""
    host = _Host(namespace)
    from dan.manifest.landing import land_v55, landing, landing_branch
    bound = dict(land_v55=land_v55, landing=landing, landing_branch=landing_branch)
    namespace.update(bound)
    for entry in FILES:
        module = _fresh(entry)
        module.host = host
        module.__spec__.loader.exec_module(module)
        for name in getattr(module, "__all__", (entry.rpartition("/")[2],)):
            namespace[name] = bound[name] = getattr(module, name)
    return bound


def _fresh(entry: str) -> ModuleType:
    """A new, unrun module for <this folder>/<entry>.py, not registered in sys.modules."""
    spec = importlib.util.spec_from_file_location(f"land_v55_session.{entry.replace('/', '.')}",
                                                  Path(__file__).resolve().parent / f"{entry}.py")
    return importlib.util.module_from_spec(spec)
