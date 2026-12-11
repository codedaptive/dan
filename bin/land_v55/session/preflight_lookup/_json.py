from __future__ import annotations

import json

# Set by preflight_lookup.py before this file runs, from the files it loads before this one.
_Runner: object
_Unusable: type[Exception]
_output: object


def _json(argv: list[str], run: _Runner) -> dict:
    out = _output(argv, run)
    try:
        return json.loads(out)
    except json.JSONDecodeError:
        raise _Unusable(f"codegraph {argv[1]} gave no JSON") from None
