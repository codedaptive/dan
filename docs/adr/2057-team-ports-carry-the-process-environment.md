# 2057: The team ports carry the process environment

Date: 2026-12-27. Decided by: the designer, recording set settings-files-home (shared settings-files-home-2, loop
team-ports-env-2), on Kong's finding that it cited ADR 2029, which does not cover it.

## What changed

`TeamPorts` has a required `env` field. The program (`v2/codeteam2/program.py`) fills it with the process
environment; nothing below the program reads `os.environ`. The test helper `team_inputs` takes `env`, and gives
`{'HOME': <root>}` when none is passed. The seat's config folder and settings-file list (`dan.manifest`
`claude_config_folder`, `settings_files`) are pure functions that take the `CLAUDE_CONFIG_DIR` value from that port.

## Why

House rule 3: logic depends on interfaces, and only the program joins implementations. Reading the process
environment inside a kit made the settings check depend on whoever ran it and could not be tested with a stand-in.
