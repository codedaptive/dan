# floor_clean_command: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def floor_clean_command(path: str, keep: list[str]) -> str:
    # A negated ignore rule makes a kept folder not-ignored, so -X leaves it. An exclude pathspec (":!path") does not:
    # git clean -d removes an ignored folder whole (moot, #3880, 2026-11-11: the neural-embed weights went).
    keeps = " ".join(f"-e {shlex.quote('!/' + entry.strip('/'))}" for entry in [".codegraph", *keep])
    return f"cd {clone_shell_path(path)} && git clean -q -f -d -X {keeps} -- ."
