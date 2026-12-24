"""Slot admission's refusal of a team Jin call on a team whose manifest turns Jin off."""
from dan.manifest.landing import jin_explicitly_off
from dan.model.errors import ManifestDepthError

REFUSED = {"prove", "run", "tests-for"}


def _info_form(sub: str, flags: list[str]) -> bool:
    from dan.buildq.slot.client import CCJIN_PROVE_INFO
    info = CCJIN_PROVE_INFO if sub == "prove" else {"--help", "-h"}
    return any(a in info for a in flags)


def jin_off(ports, name: str, args: list[str]) -> str | None:
    """The one `ccdan slot: ` refusal line for a ccjin prove, run or tests-for on a jin = 0 team, else None."""
    from dan.buildq.slot.client import _flags, subcommand
    sub = subcommand(name, args)
    if name != "ccjin" or sub not in REFUSED or _info_form(sub, _flags(args)):
        return None
    path = ports.env.get("CODETEAM_MANIFEST")
    if not path:
        return None
    try:
        team = ports.files.read_manifest(ports.expand(path), binary=True)
    except (OSError, ValueError, ManifestDepthError):
        return None
    if not jin_explicitly_off(team):
        return None
    return (f"ccdan slot: ccjin {sub} refused: [land] jin = 0 in {path} turns Jin off for this team; "
            "run tests with make zone-test-one")
