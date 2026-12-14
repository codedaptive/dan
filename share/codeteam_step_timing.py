"""step_timing: a landing step's run and build seconds, from zone-tool's output, as result keys (R-35, D585).

R-35 limits a landing's tests by their run time; D585 times the build apart so the landing can take it out of the
run. dan.timefmt reads the run and build; a step's result carries each only when the
output gives it, so a step whose output shows neither has no timing keys at all.
"""
from dan.timefmt.build_seconds import build_seconds
from dan.timefmt.ran import ran_seconds


def step_timing(text: str) -> dict[str, int]:
    """"ran" (ran_seconds) and "build" (build_seconds) of a step's output, each
    only when its reader finds it (0 is kept: a step answered from its record ran 0 seconds)."""
    timing = {"ran": ran_seconds(text), "build": build_seconds(text)}
    return {key: seconds for key, seconds in timing.items() if seconds is not None}
