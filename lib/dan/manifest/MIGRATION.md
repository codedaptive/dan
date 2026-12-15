## Moves to W2a (files port)

W2a owns the file read. Feed its result to the pure `reader.loads` once. Keep each caller's path selection,
cache lifetime, diagnostics and failure policy. The CLI, deck and plugin readers now use the files port.
The W8 entries below remain in the landing hosts until that wave.

### Five wrappers and their direct callers

- `share/claude-hooks/zone_guard/manifest_table.py` — `manifest_table` returns an empty table even on excessive nesting.
  Its callers in that directory are `charter.py`, `check_workshop_command.py`, `designer_seat.py`, `docs_seat.py`,
  `idle_mode.py`, `integrator_session.py`, `unreadable_staff_line.py`, `workshop_refusal.py` and `workshop_word_paths.py`.
- `share/claude-hooks/zone_guard/manifest_table.py` — `cached_manifest` caches even an empty table for
  `generated_write.py` in `state._MANIFEST`. Excessive nesting propagates.
- `zone/zone_tool/configured_manifest.py` — `configured_manifest` expands the path and reports read errors once.
  Its callers are `cargo_group_tests.py`, `ccjin_selector.py`, `is_zone_target.py`, `jin_team.py` and `session_lane.py`.
- `share/codeteam_jj_manifest.py` — `codeteam_jj_manifest` converts read and parse failures to `JjError` through
  `codeteam_jj.py`. Its callers are `codeteam_jj_history.py` and `codeteam_jj_widen_request.py`.
- `lib/dan/cli/peers.py` — `peer_data` skips unreadable peers. Its callers are `peer_manifest` in that file,
  `link_target.py`, `other_team.py` and `say_hint.py`.

### Other team manifest reads

| File | Reader |
| --- | --- |
| `bin/buildq/runner/ccjin_run.py` | `ccjin_run` |
| `bin/buildq/watchdog/check_teams.py` | `check_teams` |
| `bin/buildq/watchdog/clear_incremental.py` | `_rust_root` |
| `bin/buildq/watchdog/sccache_cap.py` | `sccache_cap` (team environment only) |
| `bin/buildq/watchdog/sweep_disk.py` | `sweep_disk` |
| `bin/codeteam-question` | `main` |
| `share/claude-hooks/harness_guard/team_root.py` | `team_root` |
| `share/claude-hooks/orc_package_refusal.py` | `orc_package_refusal` |
| `share/claude-hooks/restart_refuse/seat_mark.py` | `seat_mark` |
| `share/claude-hooks/worktree-create.py` | landing decision |
| `share/claude-hooks/zone_guard/config.py` | orchestrator selection at import |
| `share/claude-hooks/zone_guard/jin_team.py` | `jin_team` |
| `share/codeteam_generated_key.py` | `generated_key` |
| `share/codeteam_prune_reused.py` | `_prune_team` |
| `share/codeteam_stale_target.py` | `_opted_in_root` |
| `share/lane_walls_load_walls.py` | `load_walls` |
| `lib/dan/deck/collect/add_landing.py` | `_landing` |
| `lib/dan/deck/collect/queue_dirs.py` | `_repo` |
| `v2/codeteam2/helpers/seat_of_sid.py` | `_state_path` |
| `lib/dan/plugin/manifest_info.py` | `manifest_info` |
| `v2/smoke/smoke_restart/run_restart_test.py` | `run_restart_test` |
| `v2/smoke/smoke_run/run_smoke.py` | `run_smoke` |
| `v2/tools/status_counts/team_counts.py` | `team_counts` |
| `scripts/interface/cli_inputs.py` | `cli_inputs` |
| `scripts/interface/fixed_paths.py` | `fixed_paths` |
| `scripts/owners_check.py` | `main` |
| `bin/land_v55/core/shared/team.py` | W8 landing `Team.__init__` |
| `bin/land_v55/session/manifest/Team.py` | W8 session `Team.__init__` |
| `bin/land_v55/session/check_manifests/main.py` | W8 `main` |
| `bin/land_v55/session/check_team/check.py` | W8 `check` |
| `bin/land_v55/session/check_team/tool_versions.py` | W8 `_named_tools` |
| `bin/land_v55/session/continue_tool/owner_refused.py` | W8 `owner_refused` |
| `bin/land_v55/session/continue_tool/teams.py` | W8 `teams` |
| `bin/land_v55/session/watch_agent/seat_of.py` | W8 `_teams` |

`bin/land_v55/manifest_at.py` parses Git output in W8. Its source belongs to the Git port.
`share/codeteam_jj_widen_state.py` reads raw bytes for a digest, so it needs the files port without TOML parsing.
