"""Measure build time and recover step timings from queue summaries."""
import math
import re
from dan.timefmt.floor_tenths import floor_tenths
from dan.timefmt.ran import ran_seconds


# zone-tool's line before a queue job's summary when it timed the build, anchored like ran's JOB_RAN.
JOB_BUILD = re.compile(r"^zone-tool: queued \d+ s, ran \d+ s \(job [^,)\n]+, build (\d+) s\)\nzone-test: ", re.M)


def build_seconds(text: str) -> int | None:
    """The build seconds of a step's zone-tool jobs, summed; None when no job line carries a build part, so the
    step's run counts whole (D585)."""
    builds = JOB_BUILD.findall(text)
    return sum(int(build) for build in builds) if builds else None


_CARGO = re.compile(r"\bFinished\b.* target\(s\) in (?:(\d+)h )?(?:(\d+)m )?(\d+(?:\.\d+)?)s$")
_SWIFTPM = re.compile(r"\bBuild complete! \((\d+(?:\.\d+)?)s\)")
_INVOCATION = "Command line invocation:"
# `test-without-building` is absent on purpose: it builds nothing.
_BUILD_ACTIONS = frozenset({"build", "build-for-testing", "test"})
_CLOSERS = frozenset({"** TEST BUILD SUCCEEDED **", "** TEST BUILD FAILED **",
                      "** BUILD SUCCEEDED **", "** BUILD FAILED **"})


class BuildClock:
    """Feed every output line with line(t, text); seconds(end) is the build time so far."""

    def __init__(self) -> None:
        self._total = 0.0
        self._invoked_at: float | None = None  # an invocation line waiting for its command line
        self._phase_start: float | None = None  # an open xcodebuild build phase

    def line(self, t: float, text: str) -> None:
        stripped = text.strip()
        if not stripped:
            return
        if stripped == _INVOCATION:
            self._invoked_at = t
            return
        if self._invoked_at is not None:
            if self._phase_start is None and _BUILD_ACTIONS.intersection(stripped.split()):
                self._phase_start = self._invoked_at
            self._invoked_at = None
            return
        if self._phase_start is not None and (stripped in _CLOSERS or stripped.startswith("Testing started")):
            self._total += t - self._phase_start
            self._phase_start = None
            return
        self._total += _reported(stripped)

    def seconds(self, end: float) -> float:
        return float(self._total + (end - self._phase_start if self._phase_start is not None else 0.0))

    def record(self, end: float) -> dict:
        return {"build_seconds": self.seconds(end)}


def _reported(stripped: str) -> float:
    """The duration cargo or SwiftPM printed on this line, or 0."""
    if m := _CARGO.search(stripped):
        hours, minutes, secs = m.groups()
        return int(hours or 0) * 3600 + int(minutes or 0) * 60 + float(secs)
    if m := _SWIFTPM.search(stripped):
        return float(m.group(1))
    return 0.0


def build_part(record: object) -> str:
    build = record.get("build_seconds") if isinstance(record, dict) else None
    if isinstance(build, bool) or not isinstance(build, (int, float)):
        return ""
    return f", build {math.floor(floor_tenths(build))} s"


def step_timing(text: str) -> dict[str, int]:
    """"ran" (ran_seconds) and "build" (build_seconds) of a step's output, each
    only when its reader finds it (0 is kept: a step answered from its record ran 0 seconds)."""
    timing = {"ran": ran_seconds(text), "build": build_seconds(text)}
    return {key: seconds for key, seconds in timing.items() if seconds is not None}
