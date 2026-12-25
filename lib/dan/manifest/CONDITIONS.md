- Text and UTF-8 bytes preserve seats, lanes, paths, explicit flags and unknown tables — tests/integration/test_dan_manifest.py::test_team_tables
- Parsing adds no fields and requires no program-specific keys — tests/integration/test_dan_manifest.py::test_partial_manifest
- Invalid TOML and invalid UTF-8 remain distinct errors for the caller — tests/integration/test_dan_manifest.py::test_bad_input
- The zone and queue checks use the land root_files marker for Jin — tests/integration/test_dan_manifest.py::test_jin_marker
- Runtime defaults match a team without a v2 table — tests/integration/test_dan_manifest.py::test_runtime_defaults
- Runtime overrides preserve zeros, false flags and the conversion from hours to minutes — tests/integration/test_dan_manifest.py::test_runtime_overrides
- Invalid numeric settings raise ValueError — tests/integration/test_dan_manifest.py::test_runtime_bad_number
- The default warm interval follows the session cache lifetime — v2/tests/test_team_warm.py::WarmTests::test_warm_follows_cache_lifetime
- Landing defaults by filename and sessions by product, with different empty-root behavior — tests/integration/test_dan_manifest.py::test_worktree_defaults
- The guard propagates a malformed nonempty land table — tests/integration/test_dan_manifest.py::test_guard_marker
- CCJIN_INFO in dan.manifest.ccjin_info is the one ccjin info-form set — tests/unit/test_dan_manifest_jin2.py::test_ccjin_info
- branches.lines must be an inline array; a [branches.lines] or [[branches.lines]] header is refused in any spelling (quoted, mixed, escaped, spaced) — lib/dan/tests/test_manifest_check_branches.py::test_check_branches
- agent_name(product, key) drops a role suffix matching the product, compared without case or punctuation (Designer-Dan2x gives dan-2x-designer), else falls back to agent_name_legacy — tests/unit/test_dan_manifest_agent_name.py::test_agent_name
- agent_name_legacy(product, key) strips a literal -<product> suffix and labels the result: lowercase, [a-z0-9_-], t- added when it does not start with a letter, cut to 32 characters — tests/unit/test_dan_manifest_agent_name.py::test_agent_name_legacy
- integration_branch(m) gives land's integration branch: [land] integration, else base (default main) on a lab team, else integration (default integration) — tests/unit/test_dan_manifest_integration_branch.py::test_integration_branch
- save_push_state(flag, remote, url=None) -> (on, reason): flag off gives off with "save_push off", no remote gives off with "no remote". A remote starting with . or /, or a file:// remote, is a path: off with "local remote <remote>: <remote>" whatever url is given. A remote holding / before any : with no url is also off with "local remote <remote>: <remote>". Otherwise, with no url it is on with "network remote <remote>". An https, http, ssh:// or scp url gives on with "network remote <remote>: <url>". Any other url (an absolute path, ../x, file://) gives off with "local remote <remote>: <url>". runtime_settings(..., checkpoint_url=None) sets RuntimeSettings.save_push from it — tests/unit/test_dan_manifest_save_push_state.py::test_save_push_state
- with_keys(text, top, branches): a requested [branches] key whose existing value is an empty or whitespace-only string is replaced on its own line, where it stands. The other requested keys go right after the [branches] header, or in a new [branches] table at the end when there is none. Every other line and the order are kept. A requested key that already has a non-blank value raises ValueError — tests/unit/test_dan_manifest_with_keys.py::test_with_keys, tests/unit/test_dan_manifest_with_keys.py::test_with_keys_errors
- checkpoint_remote_reason(manifest) returns (remote, reason): local_only true gives (None, "local_only") even when heads_remote is none; heads_remote none gives (None, "heads_remote none"); otherwise the heads_remote name, or "origin" when unset or blank, with reason None. checkpoint_remote(manifest) returns the remote half of that and nothing else — lib/dan/tests/test_manifest_runtime_session.py::test_checkpoint_remote_reason


## File input

- Text and binary input keep their original newline behavior when calling loads — lib/dan/contracts/test_files.py::test_manifest
- Model errors distinguish encoding, syntax and nesting and preserve the parser diagnostic — lib/dan/contracts/test_files.py::test_manifest_errors
- Missing history defaults to ccwuji and invalid history names or tables are refused — zone/tests/test_codeteam_ccwuji.py::test_history

## Seat names

- Seat names retain defaults and coordinator suffixes — zone/tests/test_codeteam_seat_name.py::test_seat_name
- Loop lookups treat blank names as absent — v2/tests/test_team_seat_name.py::test_seat_name

## Launch

- Launch flags, settings, variable ordering and isolation follow the manifest — lib/dan/contracts/test_team.py::test_launch_order
- Pre-v5.5 launch environments preserve JJ_CONFIG — lib/dan/contracts/test_team.py::test_pre_v55_and_live_lanes
- Model selection and the compaction percentage set the exported window — lib/dan/contracts/test_team.py::test_model_override_and_empty_flags
- Landing selection preserves legacy enabled teams and the strict boolean v5.5 switch — v2/tests/test_patrol_ports.py::test_landing_settings
- Only the integer 2 enables Jin 2 in the landing table — tests/unit/test_dan_manifest_jin2.py::test_jin2
- Session plans and landing folders recognize Jin by the root file list — tests/runtime/test_plan_check.py::test_plan_walls, tests/unit/test_land_folders_setup.py::test_ensure_ccwuji_repo
