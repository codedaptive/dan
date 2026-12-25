from pathlib import Path

from dan.ports.landing import LandingPorts


def zone_mk(ports: LandingPorts) -> Path:
    """The tool checkout's zone/zone.mk."""
    return ports.here.parent / "zone" / "zone.mk"
