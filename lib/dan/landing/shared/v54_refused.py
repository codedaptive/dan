from dan.landing.shared.commands import die
from dan.ports.landing import LandingPorts


def refuse_v54(ports: LandingPorts, m: dict) -> None:
    from dan.manifest.v54_refusal import v54_refusal

    if line := v54_refusal(m):
        die(ports, line)
