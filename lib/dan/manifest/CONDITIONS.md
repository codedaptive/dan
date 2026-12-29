- Text and UTF-8 bytes preserve seats, lanes, paths, explicit flags and unknown tables — tests/unit/test_dan_manifest.py::test_team_tables
- Parsing adds no fields and requires no program-specific keys — tests/unit/test_dan_manifest.py::test_partial_manifest
- Invalid TOML and invalid UTF-8 remain distinct errors for the caller — tests/unit/test_dan_manifest.py::test_bad_input
- The zone and queue checks use `jin.toml` in `[land] root_files` when `jin` is not an integer — tests/unit/test_dan_manifest.py::test_jin_marker
- Runtime defaults match a team without a v2 table — tests/unit/test_dan_manifest.py::test_runtime_defaults
- Runtime overrides preserve zeros, false flags and the conversion from hours to minutes — tests/unit/test_dan_manifest.py::test_runtime_overrides
- Invalid numeric settings raise ValueError — tests/unit/test_dan_manifest.py::test_runtime_bad_number
- The default warm interval follows the session cache lifetime — v2/tests/test_team_warm.py::WarmTests::test_warm_follows_cache_lifetime
- `session_root(team, stem)` and `landing_root(team, stem)` give the same team folder: `~/devlop/team-<stem>` when `worktree_root` is absent, empty, blank or not a string, and a non-blank string as given. Sessions do not read `product` — tests/unit/test_dan_manifest.py::test_worktree_defaults
- `team_folder(files, team, manifest_path)` (dan.manifest.team_folder) is the team folder a manifest names. The manifest path is resolved through symlinks with the Files port passed in, and the stem and base folder come from the resolved file. The root is `session_root(team, stem)`; `~` is expanded once; an absolute root is returned as given and a relative root is joined onto the resolved manifest's folder, never the working directory — tests/unit/test_dan_manifest_team_folder.py::test_team_folder
- The guard propagates a malformed nonempty land table — tests/unit/test_dan_manifest.py::test_guard_marker


## File input

- Text and binary input keep their original newline behavior when calling loads — lib/dan/contracts/test_files.py::test_manifest
- Model errors distinguish encoding, syntax and nesting and preserve the parser diagnostic — lib/dan/contracts/test_files.py::test_manifest_errors
- Missing history defaults to ccwuji and invalid history names or tables are refused — zone/tests/test_codeteam_ccwuji.py::test_history

## Memory backend

- `[memory]` may name `backend` as `moot` or `files`; an absent table or key names no backend. A non-table or another value raises `JjError` naming the manifest path and value — tests/unit/test_dan_manifest_memory_backend.py::test_key
- The plugin record's `plugins` object identifies MOOT by a key whose part before `@` is `mootx01`; missing or invalid JSON and a missing entry count as absent — tests/unit/test_dan_manifest_memory_backend.py::test_plugin_present

## Staff

- `dan.manifest.staff.staff(manifest)` returns managed staff only: `orc` followed by non-external assistants, deduplicated in first-name order; the last entry for a repeated assistant decides whether it is external — tests/unit/test_dan_manifest_staff.py

## Seat names

- Seat names retain defaults and coordinator suffixes — zone/tests/test_codeteam_seat_name.py::test_seat_name
- `seat_name` and `seat_is_set` raise `ValueError` naming `[seats]` when `[seats]` is not a table — zone/tests/test_codeteam_seat_name.py::test_non_table_seats
- `tab_of(session, manifest)` (dan.manifest.tab_of) is a seat's tab, named by role (herdr-core §12.1): `Orc` for the orchestrator and the Backporter, `Leads` for the Director and the designer, the lane's key for a lane, and `Staff` for every other seat — lib/dan/tests/test_tab_of.py::test_tab_of
- `Tab` (dan.manifest.tab) gives herdr-core §12.1's four fixed tab names: `Tab.ORC` is `Orc`, `Tab.LEADS` is `Leads`, `Tab.STAFF` is `Staff`, `Tab.TEAM` is `Team`, and no other member; a lane's tab is its key, not a member — lib/dan/tests/test_tab.py::test_tab, lib/dan/tests/test_tab.py::test_tab_members
- `seat_home(m, root, key, expand)` is the seat's home folder, the one holding its ledger/ and scratchpad/: orc is `root/design/<orc display>`; a managed assistant is `root/<tier or design>/<display>`; an external assistant is `expand(home or worktree)`; any other key is `root/workcrews/<key>`. It is pure; `expand` is the caller's `~` expander and is called only for an external seat. The last entry for a repeated assistant name decides its home — tests/unit/test_dan_manifest_seat_home.py
- For an external seat with neither `home` nor `worktree`, `seat_home` raises `ValueError` naming the seat — tests/unit/test_dan_manifest_seat_home.py::test_seat_home_refuses_external_without_folder

## Launch

- Launch flags, settings, variable ordering and isolation follow the manifest — lib/dan/contracts/test_team.py::test_launch_order
- Every launch environment unsets JJ_CONFIG, landing on or off — lib/dan/contracts/test_team.py::test_landing_off_and_live_lanes
- Model selection and the compaction percentage set the exported window — lib/dan/contracts/test_team.py::test_model_override_and_empty_flags
- `claude_config_folder(exports, env, home, cwd)` (dan.manifest.claude_config_folder) is the Claude configuration folder a seat launches with: CLAUDE_CONFIG_DIR from the manifest's exports when they name it, else from the process env; a value is joined onto `cwd` (an absolute value stays as given), and an empty or absent value gives `home/.claude`; it reads no file — tests/unit/test_dan_manifest_claude_config_folder.py::test_claude_config_folder
- `settings_files(seat_folder, config_folder, isolate, ignore_text)` (dan.manifest.settings_files) lists the settings files a seat's launch reads, in order: the seat's `.claude/settings.json`, its `.claude/settings.local.json` unless the ignore text stripped is exactly `*`, and the config folder's `settings.json` unless the seat is isolated; it reads no file — tests/unit/test_dan_manifest_settings_files.py::test_settings_files
- Landing selection preserves legacy enabled teams and the strict boolean v5.5 switch — v2/tests/test_patrol_ports.py::test_landing_settings
- An explicit `[land] jin` integer decides: 2 is true, any other integer is false. `jin.toml` in `root_files` counts only when `jin` is unset or not an integer (a bool or a string) — tests/unit/test_dan_manifest_jin2.py::test_jin2
- Session plans and landing folders use `runs_ccjin`, which follows `jin2` even when `jin = 0` and `root_files` lists `jin.toml` — tests/unit/test_dan_manifest_jin2.py::test_runs_ccjin, tests/runtime/test_plan_check.py::test_plan_walls, tests/unit/test_land_folders_setup.py::test_ensure_ccwuji_repo
- `tab_label(team, tab)` (dan.manifest.tab_label) is a terminal's herdr.tab label, `<team>.<tab>`: the team, a dot, then the bare tab name, e.g. `dan-2x.Leads` (herdr-core §16.2). The tab part is exactly the bare Tab value, which stays the display name — tests/unit/test_dan_seat_start.py::test_start_seat
- `herdr_labels(team, tab)` (dan.manifest.herdr_labels) is a terminal's two herdr labels, exactly `{"herdr.space": team, "herdr.tab": tab_label(team, tab)}` — tests/unit/test_dan_manifest_herdr_labels.py
- `seat_agents(manifest)` (dan.manifest.seat_agents) maps every seat (`[[assistants]]`, `[[lanes]]` with `lane_agent`, `orc` from `orc_agent`) to its agent; `ManifestSeatRoles` takes its roles from it — tests/unit/test_dan_manifest_seat_roles.py
- `harness_of(manifest, seat)` (dan.manifest.harness_of) gives a seat's harness: the seat's `harness`, else the team's, else `claude`; an unknown value refuses naming the seat (herdr-core §17.1) — tests/unit/test_dan_manifest_harness.py
- `check_codex_launch(team, seat, profile, config, argv, *, policy, environ, hooks_file, trusted_hooks_sha256, team_root, effort)` (dan.manifest.check_codex_launch) compares the host policy with the team config key for key, holds the team config to its allowlist (with `[marketplaces.dan-<team>]`, `features` and `agents`), admits `model_reasoning_effort` only when it equals the resolver's effort, re-checks the snapshot's name against the profile's hash, and refuses a hooks file whose hash differs from the team's recorded one, or a team with no recorded hash, with codex-trust-stale naming the approval step; every refusal raises `CodexLaunchRefused` with the seat and reason (herdr-core §17.2, §17.6) — tests/unit/test_dan_manifest_codex_launch.py
- `CodexPolicy` (dan.manifest.codex_policy) is the host policy's selected provider and its pinned settings — tests/unit/test_dan_manifest_codex_launch.py
- `codex_profile_stem(team, seat, profile)` (dan.manifest.codex_profile_stem) names a profile snapshot `dan-<team>-<seat>-<sha256 of the profile bytes>` — tests/unit/test_dan_manifest_codex_launch.py
- `install_record_write(path=None, *, files, team, hooks_sha256)` (dan.manifest.install_record_write) creates the host install record and its parent when needed, records `[harness] codex = true`, and sets or replaces one team's entry in `[codex.hooks_sha256]`, keeping every other key and team entry (herdr-core §17.6) — tests/unit/test_dan_manifest_harness.py
