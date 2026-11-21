"""Keep rebuildable build output out of Time Machine (Bob, Q-58, 2026-11-12).

Time Machine runs from Bob's hourly launchd job, and its local snapshot pins every block a backed-up file held until the
backup to the external disk ends, so build output that is backed up and then deleted still fills the disk. Measured on
moot: land/itest, land/landing-tree and DerivedData in work order trees were backed up; cargo-target was not (zone-tool's
warm clone excludes it).

A sticky exclusion (CSBackupSetItemExcluded with excludeByPath false, what `tmutil addexclusion` without -p does) marks
the folder itself and goes with it when the folder is deleted. So a folder is marked once it exists. The landing tool's
own trees are marked whole when they are made (land/itest, land/validate). A work tree's build output is marked when the
tree is cut, for what its warm clone brought, and by codeteam's hourly sweep (`exclude_team`) for what its builds made
since. Nothing here pre-creates a folder: an empty build folder would make the idle sweep run zone-clean and mark the tree
cleaned before anything was built, and zone-clean deletes the folders anyway. The build queue never marks anything
(zone/docs/TESTING.md: nothing on the queue path calls tmutil), so nothing here runs on it.

Measured 2026-11-12: `tmutil addexclusion` took 11 s per folder, even for one already marked (33 s for three), so a
team's ~230 folders would take 42 min; CoreServices' CSBackupSetItemExcluded wrote the same mark
(com.apple.metadata:com_apple_backup_excludeItem, "com.apple.backupd") on two folders in 67 ms, and `tmutil isexcluded`
reports them excluded. So the API marks, and tmutil is the fallback where the API cannot be loaded.
"""
from __future__ import annotations

import ctypes
import ctypes.util
import importlib.util
import os
import platform
import subprocess
from pathlib import Path
from typing import Iterable

# Build output at a tree's root: codeteam's tools build into DerivedData (swift-test-xcode, xcodebuild
# -derivedDataPath) and cargo-target (codeteam-slot's CARGO_TARGET_DIR); .codegraph is the CodeGraph index, rebuilt
# from the tree.
ROOT_DIRS = ("DerivedData", "cargo-target", "target", ".build", "node_modules", ".codegraph")
# Build output beside each tracked package manifest.
BESIDE = {"Package.swift": ".build", "Cargo.toml": "target", "package.json": "node_modules"}
# Trees the landing tool makes for itself under <root>/land: marked whole. landing-tree is v5.1's, still on disk.
LAND_TREES = ("itest", "landing-tree", "validate")
BATCH = 400          # paths per tmutil call, well inside the argument limit


# The functions live in sibling files, one symbol each, loaded by path so this file still loads by path with share off
# sys.path (tests/integration/tm-exclusions.py loads it so and replaces platform and mark on it). Each piece reads this
# module's names through `host`, a live view of this namespace, so a replacement reaches the moved code. _API, the
# API cache, lives in its piece beside _api, the one function that writes it; the _API bound here is its value at
# load, None. Listed in load order; the loader's own
# names are deleted afterwards, so they are not taken for codeteam_tm's own.
_here = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("codeteam_jj_load_with_host", _here / "codeteam_jj_load_with_host.py")
_loader = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_loader)
for _stem, _names in (("build_dirs", "build_dirs"), ("api", "_API _api"), ("mark", "mark"), ("exclude", "exclude"),
                      ("team_paths", "team_paths"), ("exclude_team", "exclude_team")):
    _piece = _loader.codeteam_jj_load_with_host(_here / f"codeteam_tm_{_stem}.py", globals())
    globals().update({_name: getattr(_piece, _name) for _name in _names.split()})
del importlib, _here, _spec, _loader, _stem, _names, _piece
