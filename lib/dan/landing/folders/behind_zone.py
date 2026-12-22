from dan.landing.shared.commands import git
from dan.ports.landing import LandingPorts


def behind_zone(ports: LandingPorts, rec: dict) -> bool:
    tree = rec["tree"]
    tip = git(ports, tree, "rev-parse", rec["bookmark"]).stdout.strip()
    return git(ports, tree, "merge-base", "--is-ancestor", tip, "HEAD", check=False).returncode != 0
