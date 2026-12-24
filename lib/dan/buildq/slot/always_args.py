import os
from pathlib import Path

from dan.buildq.slot.always_refused import AlwaysRefused
from dan.buildq.slot.client import GATED

_GATED = {*GATED, "xcodebuild"}
_OPTIONS = ("--deadline", "--record")
_UNKNOWN = "unknown or repeated option {}; only --deadline S and --record FILE, once each, come before --"


def always_args(args: list[str]) -> tuple[float | None, str | None, list[str]]:
    """The deadline in seconds, the record file (None for either when not given) and the command of
    `--always [--deadline S] [--record FILE] -- ARGV`; the first `--` ends the options. AlwaysRefused(2) for any
    other shape, a relative path, or a tool with gated forms."""
    if "--" not in args:
        raise AlwaysRefused(2, "no -- before the command", record=_first_record(args))
    split = args.index("--")
    deadline, record = _options(args[:split])
    argv = args[split + 1:]
    if not argv:
        raise AlwaysRefused(2, "no command after --", record=record)
    name = argv[0]
    if "/" in name and not os.path.isabs(name):
        raise AlwaysRefused(2, f"{name} is a relative path; give a bare name or an absolute path", record=record)
    if Path(name).name in _GATED:
        raise AlwaysRefused(2, f"{Path(name).name} has gated forms; call it without --always", record=record)
    return deadline, record, argv


def _first_record(args: list[str]) -> str | None:
    return args[args.index("--record") + 1] if "--record" in args[:-1] else None


def _options(options: list[str]) -> tuple[float | None, str | None]:
    found: dict[str, str] = {}
    errors: list[str] = []
    tokens = iter(options)
    for flag in tokens:
        if flag not in _OPTIONS:
            errors.append(_UNKNOWN.format(flag))
        elif (value := next(tokens, None)) is None:
            errors.append(f"{flag} has no value")
        elif flag in found:
            errors.append(_UNKNOWN.format(flag))
        else:
            found[flag] = value
            errors.extend(_deadline_error(value) if flag == "--deadline" else [])
    if errors:
        raise AlwaysRefused(2, errors[0], record=found.get("--record"))
    return (float(found["--deadline"]) if "--deadline" in found else None), found.get("--record")


def _deadline_error(value: str) -> list[str]:
    try:
        seconds = float(value)
    except ValueError:
        return [f"--deadline {value} is not a number of seconds"]
    return [] if seconds > 0 else [f"--deadline {value} is not above 0 seconds"]
