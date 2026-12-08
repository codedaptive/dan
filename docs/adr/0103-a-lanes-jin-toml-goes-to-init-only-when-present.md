# 0103: A lane's jin.toml goes to ccwuji init only when it exists

Date: 2026-12-08

## What changed in the spec

SPEC v5.5 §11 step 4: the lane's `jin.toml` is among a zone's paths for `ccwuji init` only when the file exists.

## Why

`ccwuji` refuses a path it does not find (Mortar #27196), so a lane with no `jin.toml` would stop the setup.
Creator's hotfix to `zone_folder_paths` already keeps it only when present; the spec now says what the code does.
Nothing a zone holds is lost: a missing file has nothing to carry.

## Who decided

Designer-CodeteamJJ, on Coord-land #27296.
