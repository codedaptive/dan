# path_env: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

# Called from launchd, hooks and sessions with any PATH: git's hooks need git-lfs, the gate needs make and cargo, and
# tool-check needs cctao in ~/.local/bin. Every step env (team_env) copies this PATH.
# codeteam's own bin comes first so cargo, swift and xcodebuild in the gate's jobs go through the slot wrappers
# (bin/cargo -> codeteam-slot, whose cargo_target() sends a CODETEAM_CARGO_TARGET=1 team's Rust into
# <tree>/cargo-target), not rustup's cargo into <tree>/target (creator #4371, D488).
os.environ["PATH"] = tool_path(os.environ.get("PATH", "/usr/bin:/bin"))
