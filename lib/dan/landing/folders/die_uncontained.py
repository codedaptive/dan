from typing import NoReturn

from dan.landing.shared.commands import die
from dan.ports.landing import LandingPorts


def die_uncontained(ports: LandingPorts, rec: dict) -> NoReturn:
    die(ports, f"{rec['wo']}: its branch is not contained in zone/{rec['zone']}; "
               "--drop --reason removes it, keeping its tip under refs/wuji/dropped/", 1)
