from __future__ import annotations

from collections.abc import Callable


def runner_checks(team: str, running: Callable[[str], bool]) -> list[tuple[bool, str, str]]:
    from dan.model.jobs import OLD_PREFIX as OLD_LABEL_PREFIX
    from dan.model.jobs import PREFIX as LABEL_PREFIX
    return [
        (running(f"{LABEL_PREFIX}.codeteam-{runner}.{team}") or running(f"{OLD_LABEL_PREFIX}.codeteam-{runner}.{team}"),
         f"v5: {command} runs (launchd)", "codeteam-land <m> service install")
        for runner, command in (("land", "queue-run"), ("validate", "validate-run"))
    ]
