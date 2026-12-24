import sys
from collections.abc import Callable
from pathlib import Path

from dan.ports.session import RuntimePorts
from dan.runtime.doors.checks import changed_paths, require_clean, walls_refusals
from dan.runtime.git import out


def push_checks(ports: RuntimePorts, wt: str | Path, target: str, lane: str, feature: str, team: dict,
                team_file: str | Path, manifest: str | Path, orc: str, lab: bool,
                record: Callable[[], None] | None) -> None:
    require_clean(ports, wt)
    if out(ports, wt, "rev-list", "--count", f"{target}..HEAD") == "0":
        sys.exit(f"nothing to push: the lane has no commits beyond {target}")
    refused = walls_refusals(ports, team_file, team["lanes"], lane, changed_paths(ports, wt, target),
                             manifest=manifest)
    if refused:
        from dan.paths.walls import ORCHESTRATOR
        lines = [f"  {path}: {f'orchestrator ({orc})' if owner == ORCHESTRATOR else owner}"
                 for path, owner in refused]
        sys.exit("\n".join([f"push-up refused: lane {lane} changes paths outside its walls (ruling R-3):", *lines,
                            "Nothing was pushed. Take those changes off the lane (there is no override). A change another "
                            f"lane or the orchestrator owns goes to {orc} as one NOTE naming the files."]))
    if record is not None:
        record()
    prior = team.get("features", {}).get(feature)
    if prior and prior.get("state") != "lanes" and not lab:
        sys.exit(f"feature {feature} has moved on to {prior['state']}; push this work under a new feature name")
