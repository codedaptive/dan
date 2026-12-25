from collections import ChainMap

from dan.hooks.words.shell_value import shell_value
from dan.hooks.zone_guard.check_write import check_write

_WRITE_VARIABLES = ("TMPDIR", "HOME", "CARGO_TARGET_DIR", "CARGO_BUILD_TARGET_DIR", "CARGO_HOME", "GOCACHE",
                    "GOMODCACHE", "GOPATH", "PYTHONPYCACHEPREFIX", "COVERAGE_FILE", "XDG_CACHE_HOME", "UV_CACHE_DIR",
                    "PIP_CACHE_DIR")


def env_writes(ctx, words: list[str], cwd: str | None, line_env: dict[str, str] | None = None,
               own: dict[str, str] | None = None) -> None:
    """Judges as a write (check_write) each path the environment of the command `words` tells it to write in: `own`,
    its VAR= prefix, over `line_env`, what the command line hands it. The line's values are expanded from the hook's
    environment (_line_values), the prefix's from the line's first (_prefix_readings: `export TMPDIR=/x;
    TMPDIR=$TMPDIR/y cargo build`), with the folder `cwd` as PWD."""
    session = ChainMap({"PWD": cwd or ctx.SWT}, ctx.env)
    line = _line_values(line_env or {}, session)
    readings = {**{name: [value] for name, value in line.items()},
                **_prefix_readings(own or {}, ChainMap(line, session))}
    for name in _WRITE_VARIABLES:
        for value in readings.get(name, []):
            if name == "GOPATH":
                value = value.partition(":")[0]
            if value:
                check_write(ctx, value, cwd, f"`{' '.join(words[:2])}` with {name}= (drop {name}= or point it inside "
                                             "your zone or scratchpad):")


def _line_values(env, session):
    """`env` with each value expanded from its other names, then from `session`, which holds what the name itself was.
    A value shell_value cannot know stays as written, which check_write refuses to a lane."""
    expanded = {}
    for name, value in env.items():
        others = {key: other for key, other in env.items() if key != name}
        known = shell_value(value, ChainMap(others, session))
        expanded[name] = value if known is None else known
    return expanded


def _prefix_readings(own, before):
    """The values each name of the prefix `own` may have: expanded left to right, as bash and zsh assign `D=/x V=$D
    cmd`, a value that cannot be known staying as written; and, when it can be known, expanded from `before` alone,
    as the shell expands the words of `env D=/x V=$D cmd` before env runs."""
    assigned, readings = {}, {}
    for name, value in own.items():
        in_turn, alone = shell_value(value, ChainMap(assigned, before)), shell_value(value, before)
        assigned[name] = value if in_turn is None else in_turn
        readings[name] = list(dict.fromkeys(v for v in (assigned[name], alone) if v is not None))
    return readings
