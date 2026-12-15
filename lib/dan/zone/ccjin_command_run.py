"""Run a command through ccjin without nesting ccjin runs."""

import sys
from pathlib import Path
from typing import Callable

from dan.zone.ccjin_exit import NO_VERDICT
from dan.zone.ccjin_nested import run_env
from dan.zone.ccjin_run_printed import ccjin_run_printed
from dan.zone.invokes_ccjin import invokes_ccjin
from dan.zone.run_group import test_group

NARROWING = ("PYTEST_ARGS", "SWIFT_TEST_ARGS", "CARGO_TEST_ARGS")


def ccjin_command_run(root: Path, cmd: list[str], call: Callable[[Path, list[str]], dict], *, ports) -> int:
    """Run ccjin itself directly unless narrowed. Wrap other commands as one ccjin check
    with narrowing in the receipt key. Return 0 or 1 for those exits, else NO_VERDICT."""
    narrowing = narrowing_words(ports=ports)
    if invokes_ccjin(cmd, ports.env):
        if narrowing:
            print("Cannot key a narrowed run of a command that is itself ccjin; "
                  "run it unnarrowed or run ccjin with the ids directly.", file=sys.stderr)
            return NO_VERDICT
        rc = ports.jin.execute(root, cmd, env=run_env(root, ports=ports))
    else:
        group = test_group(ports.env)
        rc = ccjin_run_printed(
            root,
            ["--", "env", "CODETEAM_CCJIN_INNER=1", "PYTHONDONTWRITEBYTECODE=1",
             *narrowing, *([f"CODETEAM_TEST_GROUP={group}"] if group != "unit" else []),
             *_key_words(ports=ports), *cmd],
            call,
        ).get("exit")
    return rc if rc in (0, 1) else NO_VERDICT


def _key_words(*, ports) -> list[str]:
    words = []
    for name in ports.env.get("ZONE_TEST_KEY_VARS", "").split():
        if name in ("CODETEAM_KINDS_BY_NAME", "CODETEAM_RIT_SELECTOR"):
            continue
        if value := ports.env.get(name, "").strip():
            words.append(f"{name}={value}")
    if ports.rules.kinds_mode(ports.env):
        words.append("CODETEAM_KINDS_BY_NAME=1")
    if selector := ports.env.get("CODETEAM_RIT_SELECTOR", "").strip():
        words.append(f"CODETEAM_RIT_SELECTOR={selector}")
    return words


def narrowing_words(*, ports) -> list[str]:
    """`<NAME>=<value>` for each NARROWING variable whose value (stripped) is not blank, in NARROWING's order; [] when
    the run is not narrowed."""
    return [f"{name}={value}" for name in NARROWING if (value := ports.env.get(name, "").strip())]
