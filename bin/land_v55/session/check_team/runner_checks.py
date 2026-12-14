host: object  # set by bin/codeteam-check-team before this file runs: its globals, read at call time


def runner_checks(team: str, running: host.Callable[[str], bool]) -> list[tuple[bool, str, str]]:
    lib = host._SESSION.parents[2] / "lib"
    if str(lib) not in host.sys.path:
        host.sys.path.insert(0, str(lib))
    from dan.model.jobs import PREFIX as LABEL_PREFIX, OLD_PREFIX as OLD_LABEL_PREFIX
    # The new label is asked first: when a runner is installed under both, the com.codeteam one is the one taken
    # (SPEC-launchd-labels §2.2); the old label is asked only when the new one is not loaded.
    return [
        (running(f"{LABEL_PREFIX}.codeteam-{runner}.{team}") or running(f"{OLD_LABEL_PREFIX}.codeteam-{runner}.{team}"),
         f"v5: {command} runs (launchd)", "codeteam-land <m> service install")
        for runner, command in (("land", "queue-run"), ("recheck", "recheck-run"), ("validate", "validate-run"))
    ]
