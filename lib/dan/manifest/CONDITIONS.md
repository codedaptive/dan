- Text and UTF-8 bytes preserve seats, lanes, paths, explicit flags and unknown tables — tests/unit/test_dan_manifest.py::test_team_tables
- Parsing adds no fields and requires no program-specific keys — tests/unit/test_dan_manifest.py::test_partial_manifest
- Invalid TOML and invalid UTF-8 remain distinct errors for the caller — tests/unit/test_dan_manifest.py::test_bad_input
- The zone and queue checks use the land root_files marker for Jin — tests/unit/test_dan_manifest.py::test_jin_marker
- Runtime defaults match a team without a v2 table — tests/unit/test_dan_manifest.py::test_runtime_defaults
- Runtime overrides preserve zeros, false flags and the conversion from hours to minutes — tests/unit/test_dan_manifest.py::test_runtime_overrides
- Invalid numeric settings raise ValueError — tests/unit/test_dan_manifest.py::test_runtime_bad_number
- The default warm interval follows the session cache lifetime — v2/tests/test_team_warm.py::WarmTests::test_warm_follows_cache_lifetime
- Landing defaults by filename and sessions by product, with different empty-root behavior — tests/unit/test_dan_manifest.py::test_worktree_defaults
- The guard propagates a malformed nonempty land table — tests/unit/test_dan_manifest.py::test_guard_marker


## File input

- Text and binary input keep their original newline behavior when calling loads — lib/dan/contracts/test_files.py::test_manifest
- Model errors distinguish encoding, syntax and nesting and preserve the parser diagnostic — lib/dan/contracts/test_files.py::test_manifest_errors
- Missing history defaults to ccwuji and invalid history names or tables are refused — zone/tests/test_codeteam_ccwuji.py::test_history

## Memory backend

- `[memory]` may name `backend` as `moot` or `files`; an absent table or key names no backend. A non-table or another value raises `JjError` naming the manifest path and value — tests/unit/test_dan_manifest_memory_backend.py::test_key
- The plugin record's `plugins` object identifies MOOT by a key whose part before `@` is `mootx01`; missing or invalid JSON and a missing entry count as absent — tests/unit/test_dan_manifest_memory_backend.py::test_plugin_present

## Staff

- `dan.manifest.staff.staff(manifest)` returns `orc` followed by non-external assistants, deduplicated in first-name order; the last entry for a repeated assistant decides whether it is external — tests/unit/test_dan_manifest_staff.py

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
