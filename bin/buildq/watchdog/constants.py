"""The watchdog's paths, limits and launchd names, read by the modules beside this one."""
import re
from pathlib import Path

from buildq.repo_root import ROOT
from codeteam_runner_jobs import LABEL_PREFIX

TEAMS = ROOT / "teams"
# Every team-<x> folder lives here: the same default as the deck's (v2/codeteam2/deck/collect/team_manifests.py).
DEVLOP = Path.home() / "devlop"
STATE = ROOT / "run" / "watchdog.json"
STALE_S = 600
# A runner that is down is also told to the team's orchestrator, at most once per runner in this many seconds: a runner
# that exits at start and is restarted by launchd shows as running in some passes, and each pass that sees it down
# again opens a new episode (D497).
TELL_ORC_S = 6 * 3600
RUNNER_JOBS = {"landing": "land", "recheck": "recheck", "validation": "validate"}
# Disk (Bob, 2026-11-09: the disk reached 99% full; tessera's work order trees held 18-28 GB of build output each, and
# moot's gate died with "No space left on device"). Below DISK_MIN_GB free, the build output of work order trees idle
# DISK_IDLE_S is removed, oldest first; it is rebuilt (through sccache and the compile caches) when its lead returns.
DISK_MIN_GB = 150
DISK_IDLE_S = 1800
BUILD_DIRS = ("target", "cargo-target", ".build", "DerivedData")
# Below this, the landing tool's own long-lived clones lose their idle build output too (Orc-Tessera #4139, D409:
# tessera's land/validate/target held 50 GiB and land/itest/target 23 GiB while the disk filled for the third time on
# 11-13). Stages 5 and 6 reuse that warm output, and new work order trees copy it from land/itest, so the clones are
# cleared only below the deck's 50 GiB red line, not at DISK_MIN_GB.
LAND_DISK_MIN_GB = 50 * 2 ** 30 / 1e9
LAND_STAGES = {"Stage 5": "itest", "Stage 6": "validate"}
# Disk emergency (Bob, 2026-11-13, creator #4178: a standing permission, and the only exception to rule 1 it makes).
# Below EMERGENCY_GB free, without asking: Time Machine's local snapshots are deleted (each holds every file deleted
# since it was taken; on 11-13 the disk filled under the 09:00, 11:00 and 12:00 ones), the moot compile cache's
# generations other than the newest go, and sccache's oldest entries beyond its cap go. All of it is rebuildable and
# nobody's work; nothing else is touched. Each thing that goes is logged in the watchdog's log.
EMERGENCY_GB = 20
COMPILE_CACHE = Path.home() / "Library" / "Developer" / "moot-compilation-cache" / "builtin"
SCCACHE_DIR = Path.home() / "Library" / "Caches" / "Mozilla.sccache"
SCCACHE_CONFIG = Path.home() / "Library" / "Application Support" / "Mozilla.sccache" / "config"
SNAPSHOT_DATE = re.compile(r"\d{4}-\d{2}-\d{2}-\d{6}")
GENERATION = re.compile(r"v(\d+)\.(\d+)")
LABEL = f"{LABEL_PREFIX}.codeteam-watchdog"
LAUNCH_AGENTS = Path.home() / "Library" / "LaunchAgents"
