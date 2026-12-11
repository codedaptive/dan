"""The zone guard's settings, read once per process at import from the environment, HOME and this file's place.

The folder and file paths read from the environment (CODETEAM_SWT, CODETEAM_HOME, CODETEAM_BIN) are expanded with
expanduser, so a `~/...` value resolves under the session's HOME."""
import os
import sys
from pathlib import Path

# share/ holds lane_walls, the ownership rule this guard shares with codeteam push-up, and lane_own_owns.
# Appended, so the hooks folder (sys.path[0], the entry's own folder) still wins for its own siblings.
# This file is share/claude-hooks/zone_guard/config.py: three levels up is share/.
_SHARE = str(Path(__file__).resolve().parent.parent.parent)
if _SHARE not in sys.path:
    sys.path.append(_SHARE)

HOME = Path.home()
ZONE = os.environ.get("CODETEAM_ZONE", "").strip().strip("/")
SWT = os.path.expanduser(os.environ.get("CODETEAM_SWT", ""))
LANE = os.environ.get("CODETEAM_SESSION", "")
CT_HOME = Path(os.environ.get("CODETEAM_HOME", str(HOME / "devlop" / "codeteam"))).expanduser()
# The codeteam command hooks call (say, compact-now): v1, or codeteam2 for a team on herdr (2026-10-24).
CT_BIN = os.path.expanduser(os.environ.get("CODETEAM_BIN") or str(CT_HOME / "bin" / "codeteam"))
LOG = HOME / ".claude" / "audit" / "hook-events.log"
# The Wuji binary the Stop hook runs `snapshot` with: CODETEAM_CCWUJI, else `ccwuji` on PATH.
CCWUJI = os.path.expanduser(os.environ.get("CODETEAM_CCWUJI") or "ccwuji")
LANE_DIR = Path(SWT).parent if SWT else None
# Where a lane parks its moot memory pairs while moot does not answer, to file them when it does.
PENDING_MOOT = LANE_DIR / "ledger" / "memory" / "pending-moot.md" if LANE_DIR else None
TEAM_ROOT = LANE_DIR.parent.parent if LANE_DIR else None
PROTECTED = [str(HOME / "devlop"), str(HOME / "dev_docs")]
PREPARE_AT = float(os.environ.get("CT_CTX_PREPARE", "0.70"))
# The launch-time copy of the lane's `owns` (globs allowed): only the fallback when team.json has none (lane_rule).
ENV_OWNS = os.environ.get("CODETEAM_OWNS", "").split(":")
PRODUCT = TEAM_ROOT.name.removeprefix("team-") if TEAM_ROOT else "moot"
ORC = f"Orc-{PRODUCT[:1].upper()}{PRODUCT[1:]}"
MOOT = PRODUCT == "moot"
# The orchestrator's own session, as codeteam launches it (D587): its writes in or on a code
# package folder are refused (git rm, mv and the worktree writes too, not merge), nothing else.
ORC_ZONE = LANE == "orc" and not SWT and bool(os.environ.get("CODETEAM_MANIFEST"))

# A test-route refusal starts with this, so mode_pretool prints it as the test guard's text.
TEST_ROUTE = "TEST:"
GIT_ROUTE = "GIT:"   # a git zone-ref refusal printed as its own text, not as "outside zone"
# A ccwuji refusal (check_ccwuji, and check_ccwuji_landing, which reaches packages_only sessions too: mode_packages
# strips it as well) starts with this: printed as its own text, not as "in another lane's folder".
CCWUJI_ROUTE = "CCWUJI:"
# A package-manager, disk-space (du, df), test-runner (tests_via_jin_refusal), unreadable-input (decide, mode_packages),
# ccjin receipt (jin_write) or workshop-file or request-folder SPEC/INTERFACE (check_write, check_git, through
# workshop_refusal and docs_files_refusal) refusal starts with this: printed as its own text.
PKG_ROUTE = "PKG:"

# The JavaScript package managers and their runners: each walks up to the nearest project root and to any workspace
# file above it, and may install there, so every session codeteam starts (the orchestrator, designers, Kong and every
# lane) is held to a root and workspace files inside its walls (check_package_manager, mode_packages).
PACKAGE_MANAGERS = ("pnpm", "pnpx", "npm", "npx", "yarn", "yarnpkg", "bun", "bunx", "corepack")

# The runner's helpers that take a package or crate folder as their first argument
# (moot-test-xcode.py resolves it from the working folder).
DIR_HELPERS = ("moot-test-xcode.py", "test-times.py", "swift-test-xcode")
