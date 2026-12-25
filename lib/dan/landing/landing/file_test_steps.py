import shlex
from collections.abc import Iterable

from dan.landing.landing.checks import TEST_TEMPLATE
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam


def file_test_steps(
    ports: LandingPorts, team: LandingTeam, zone: str, cls: str, files: Iterable[str],
) -> list[tuple[str, str]]:
    template = team.c("test", TEST_TEMPLATE).replace("{zone}", shlex.quote(zone)).replace("{cls}", cls)
    return [(f"tests {zone} ({file})", template.replace("{dir}", shlex.quote(file)))
            for file in dict.fromkeys(files)]
