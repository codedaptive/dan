from collections import ChainMap

from dan.hooks.words.deny import deny
from dan.hooks.words.shell_value import shell_value
from dan.hooks.zone_guard.check_write import check_write
from dan.hooks.zone_guard.lane_session import lane_session
from dan.hooks.zone_guard.make_root import make_root
from dan.hooks.zone_guard.mktemp_value import mktemp_value

_WRITE_VARIABLES = ("TMPDIR", "HOME", "CARGO_TARGET_DIR", "CARGO_BUILD_TARGET_DIR", "CARGO_HOME", "GOCACHE",
                    "GOMODCACHE", "GOPATH", "PYTHONPYCACHEPREFIX", "COVERAGE_FILE", "XDG_CACHE_HOME", "UV_CACHE_DIR",
                    "PIP_CACHE_DIR", "ZONE_ROOT")


def env_writes(ctx, words: list[str], cwd: str | None, line_env: dict[str, str] | None = None,
               own: dict[str, str] | None = None) -> None:
    """Judges as a write (check_write) each path the environment of the command `words` tells it to write in: `own`,
    its VAR= prefix, over `line_env`, what the command line hands it. The line's values are expanded from the hook's
    environment (_line_values), the prefix's from the line's first (_prefix_readings: `export TMPDIR=/x;
    TMPDIR=$TMPDIR/y cargo build`), with the folder `cwd` as PWD. A `$(mktemp -d ...)` is read as the folder it makes
    (mktemp_value). Only _WRITE_VARIABLES are judged. For make, each ZONE_ROOT on its own command line is judged
    too: in a lane session a `!=` one is refused (make_root), and so is an empty one, with which make would cd to
    HOME. A relative ZONE_ROOT is read from make's folder (make_root)."""
    typed = ctx.state.TOP_LEVEL_COMMAND or ""
    session = ChainMap({"PWD": cwd or ctx.SWT}, ctx.env)
    line = _line_values(line_env or {}, session, typed)
    readings = {**{name: [value] for name, value in line.items()},
                **_prefix_readings(own or {}, ChainMap(line, session), typed)}
    make_dir, make_roots = make_root(ctx, words, cwd)
    for root in make_roots:
        values = _prefix_readings({"ZONE_ROOT": root}, ChainMap(line, session), typed)["ZONE_ROOT"]
        if lane_session(ctx) and not all(value.strip() for value in values):
            deny(f"`{' '.join(words[:2])}` with an empty ZONE_ROOT= (make would cd to HOME; drop ZONE_ROOT= or point it "
                 "inside your zone or scratchpad)")
        readings.setdefault("ZONE_ROOT", []).extend(values)
    for name in _WRITE_VARIABLES:
        for value in readings.get(name, []):
            if name == "GOPATH":
                value = value.partition(":")[0]
            if value:
                check_write(ctx, value, make_dir if name == "ZONE_ROOT" else cwd,
                            f"`{' '.join(words[:2])}` with {name}= (drop {name}= or point it inside your zone or "
                            "scratchpad):")


def _known(name, value, variables, typed):
    """The value `value` gives `name`, from `variables` (shell_value) or as mktemp's new folder on the line `typed`
    (mktemp_value); None when neither can know it."""
    known = shell_value(value, variables)
    return mktemp_value(name, value, typed, variables) if known is None else known


def _line_values(env, session, typed):
    """`env` with each value expanded from its other names, those before it expanded already, then from `session`,
    which holds what the name itself was. A value that cannot be known (_known) stays as written, which check_write
    refuses to a lane."""
    expanded = {}
    for name, value in env.items():
        others = {key: other for key, other in env.items() if key != name}
        known = _known(name, value, ChainMap(expanded, others, session), typed)
        expanded[name] = value if known is None else known
    return expanded


def _prefix_readings(own, before, typed):
    """The values each name of the prefix `own` may have: expanded left to right, as bash and zsh assign `D=/x V=$D
    cmd`, a value that cannot be known staying as written; and, when it can be known, expanded from `before` alone,
    as the shell expands the words of `env D=/x V=$D cmd` before env runs."""
    assigned, readings = {}, {}
    for name, value in own.items():
        in_turn, alone = (_known(name, value, known, typed) for known in (ChainMap(assigned, before), before))
        assigned[name] = value if in_turn is None else in_turn
        readings[name] = list(dict.fromkeys(v for v in (assigned[name], alone) if v is not None))
    return readings
