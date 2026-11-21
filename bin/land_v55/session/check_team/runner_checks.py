host: object  # set by bin/codeteam-check-team before this file runs: its globals, read at call time


def runner_checks(team: str, running: host.Callable[[str], bool]) -> list[tuple[bool, str, str]]:
    return [
        (running(f"com.bob.codeteam-{runner}.{team}"), f"v5: {command} runs (launchd)",
         "codeteam-land <m> service install")
        for runner, command in (("land", "queue-run"), ("recheck", "recheck-run"), ("validate", "validate-run"))
    ]
