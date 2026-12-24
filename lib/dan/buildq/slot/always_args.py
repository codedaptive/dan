import os
from pathlib import Path

from dan.buildq.slot.always_refused import AlwaysRefused
from dan.buildq.slot.client import GATED

_GATED = {*GATED, "xcodebuild"}


def always_args(args: list[str]) -> tuple[float | None, list[str]]:
    """The deadline in seconds (None for none) and the command of `--always [--deadline S] -- ARGV`; the first `--`
    ends the options. AlwaysRefused(2) for any other shape, a relative path, or a tool with gated forms."""
    if "--" not in args:
        raise AlwaysRefused(2, "no -- before the command")
    split = args.index("--")
    argv = args[split + 1:]
    if not argv:
        raise AlwaysRefused(2, "no command after --")
    deadline = _deadline(args[:split])
    name = argv[0]
    if "/" in name and not os.path.isabs(name):
        raise AlwaysRefused(2, f"{name} is a relative path; give a bare name or an absolute path")
    if Path(name).name in _GATED:
        raise AlwaysRefused(2, f"{Path(name).name} has gated forms; call it without --always")
    return deadline, argv


def _deadline(options: list[str]) -> float | None:
    if not options:
        return None
    if options[0] != "--deadline" or len(options) != 2:
        raise AlwaysRefused(2, f"unknown options {' '.join(options)}; only --deadline S comes before --")
    try:
        seconds = float(options[1])
    except ValueError:
        raise AlwaysRefused(2, f"--deadline {options[1]} is not a number of seconds") from None
    if not seconds > 0:
        raise AlwaysRefused(2, f"--deadline {options[1]} is not above 0 seconds")
    return seconds
