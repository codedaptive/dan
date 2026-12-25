from dan.ports.landing import LandingPorts


def clean_make_env(ports: LandingPorts) -> dict[str, str]:
    """The child environment for a clean's make, without the inherited MAKEFILES and CODETEAM_HOME."""
    return {key: value for key, value in ports.child_env().items() if key not in ("MAKEFILES", "CODETEAM_HOME")}
