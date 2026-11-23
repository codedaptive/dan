# tool_path: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def tool_path(path: str) -> str:
    """`path` with the landing tool's own dirs in front and /usr/bin and /bin behind, each dir once.

    One list for the tool's PATH at load (path_env) and the runner plists' PATH (service_plist), so a codeteam-land
    started by a session runs its steps with the same dirs as one started by launchd: ~/.local/bin holds tm, mr, ts and
    tn, which tool-check needs (a session's PATH without it failed every tessera G7 tool-check step, 51 of 61, with
    'tm is not on PATH')."""
    return ":".join(dict.fromkeys([str(HERE), str(HERE.parent / "v2" / "bin"), str(Path.home() / ".cargo" / "bin"),
                                   "/opt/homebrew/bin", str(Path.home() / ".local" / "bin"),
                                   *path.split(":"), "/usr/bin", "/bin"]))
