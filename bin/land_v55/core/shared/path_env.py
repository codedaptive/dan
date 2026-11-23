# path_env: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def tool_path(path: str) -> str:
    """`path` with the landing tool's own dirs in front and /usr/bin and /bin behind, each dir once.

    One list for the tool's PATH at load and the runner plists' PATH (service_plist), so a codeteam-land started by a
    session runs its steps with the same dirs as one started by launchd: ~/.local/bin holds tm, mr, ts and tn, which
    tool-check needs (a session's PATH without it failed every tessera G7 step with 'tm is not on PATH')."""
    return ":".join(dict.fromkeys([str(HERE), str(HERE.parent / "v2" / "bin"), str(Path.home() / ".cargo" / "bin"),
                                   "/opt/homebrew/bin", str(Path.home() / ".local" / "bin"),
                                   *path.split(":"), "/usr/bin", "/bin"]))


# Called from launchd, hooks, loops and sessions with any PATH: git's hooks need git-lfs, the gate needs make and cargo.
# codeteam's own bin comes first so cargo, swift and xcodebuild in the gate's jobs go through the slot wrappers
# (bin/cargo -> codeteam-slot, whose cargo_target() sends a CODETEAM_CARGO_TARGET=1 team's Rust into
# <tree>/cargo-target), not rustup's cargo into <tree>/target (creator #4371, D488).
os.environ["PATH"] = tool_path(os.environ.get("PATH", "/usr/bin:/bin"))
