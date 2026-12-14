"""The zones other than the work order's own that call one changed declaration, from the callers answer of the tool
the caller passes as cg (ccting or the codegraph CLI; both answer the same JSON)."""

import json
from collections.abc import Callable

from dan.model.errors import ProcessError
from dan.testsel.graph import CODEGRAPH_LIMIT, codegraph_complete
from dan.testsel.scope import json_paths


def seed_zones(cg: str, tree: str, seed: dict, zone_of: Callable[[str], str | None], own_zone: str,
               run: Callable[[list[str]], str]) -> tuple[list[str], dict]:
    """(the zones, sorted and each once, of the files calling seed, own_zone left out; {} or the interface_error to
    record). An incomplete answer keeps the zones it names and says calling zones may be missing; a query that times
    out, answers no JSON or cannot run cg (a missing binary) gives no zones and names the exception."""
    name = seed["name"]
    try:
        answer = json.loads(run([cg, "callers", name, "-f", seed["path"], "-p", tree, "-j",
                                 "-l", str(CODEGRAPH_LIMIT)]))
    except ProcessError as ex:
        reason = "TimeoutExpired" if ex.timeout is not None else type(ex.__cause__ or ex).__name__
        return [], {"interface_error": f"callers {name}: {reason}"}
    except (ValueError, OSError) as ex:
        return [], {"interface_error": f"callers {name}: {type(ex).__name__}"}
    zones = sorted({z for z in map(zone_of, set(json_paths(answer))) if z and z != own_zone})
    if codegraph_complete(answer, "callers"):
        return zones, {}
    return zones, {"interface_error": f"callers {name}: incomplete answer, calling zones may be missing"}
