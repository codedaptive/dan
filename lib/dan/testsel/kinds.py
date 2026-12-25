"""Choose test groups and construct integration commands."""
import shlex
from collections.abc import Callable, Mapping

from dan.testsel.asked_kinds import asked_kinds


def kinds_by_name(env: Mapping) -> bool:
    """True when env sets CODETEAM_KINDS_BY_NAME to 1."""
    return str(env.get("CODETEAM_KINDS_BY_NAME", "")).strip() == "1"


BY_NAME = "by-name"


def kinds_mode(environ: Mapping[str, str]) -> str | None:
    """"by-name" when environ's CODETEAM_KINDS_BY_NAME is "1" after strip; else None (the record's "kinds" value)."""
    return BY_NAME if kinds_by_name(environ) else None


def rit_command(template: str, selector: str, rit_template: str | None = None) -> str | None:
    """The RIT-only command, with {dir}, {zone} and {cls} left for the caller; None when `template` is not a
    zone-test-one and no `rit_template` is given (the caller runs the root's whole ZIT step)."""
    quoted = shlex.quote(selector)
    if rit_template is not None:
        command = rit_template.replace("{selector}", quoted)
    elif "zone-test-one" in template:
        command = f"{template} CARGO_TEST_ARGS={quoted} SWIFT_TEST_ARGS={shlex.quote('--filter ' + selector)}"
    else:
        return None
    return f"export CODETEAM_RIT_SELECTOR={quoted}; {command}"


def reached_zone_steps(zones: list[str], changed: set[str], selector: str | None,
                       zit: Callable[[str], list], rits: Callable[[str], list]) -> list[tuple[str, str]]:
    """The steps for `zones`, each once in first-seen order: zit(zone) where asked_kinds gives None, else rits(zone)."""
    return [step for zone, kind in asked_kinds(zones, changed, selector).items()
            for step in (zit(zone) if kind is None else rits(zone))]


KIND_OPTION = "--codeteam-kind"
PROBE_OPTION = "--codeteam-kind-probe"


def selected_by_kind(requested: str, group: str | None, nodeid: str, unit_run: set[str]) -> bool:
    """Unnamed items belong to unit unless a different collection sees them only outside the unit run."""
    if group is not None:
        return group == requested
    return requested == "unit" or nodeid not in unit_run


def probe_args(args: tuple[str, ...]) -> list[str]:
    """The run's own arguments without this plugin's options and without the -p pair the probe adds itself."""
    kept: list[str] = []
    skip_next = False
    for index, arg in enumerate(args):
        if skip_next:
            skip_next = False
            continue
        if arg.startswith((f"{KIND_OPTION}=", f"{PROBE_OPTION}=")):
            continue
        if arg in (KIND_OPTION, PROBE_OPTION) or (
                arg == "-p" and index + 1 < len(args) and args[index + 1] == "no:cacheprovider"):
            skip_next = True
            continue
        kept.append(arg)
    return kept
