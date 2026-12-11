from __future__ import annotations

# Set by preflight_lookup.py before this file runs, from the files it loads before this one.
_Runner: object
_Unusable: type[Exception]


def _output(argv: list[str], run: _Runner) -> str:
    rc, out, err = run(argv)
    if rc != 0:
        first = err.splitlines()[0] if err else ""
        raise _Unusable(f"codegraph {argv[1]} exited {rc}: {first}")
    return out
