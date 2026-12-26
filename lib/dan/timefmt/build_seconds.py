"""Measure build time and recover step timings from queue summaries."""
import re
from dan.model.strip_colour import lane_strip_colour
from dan.timefmt.ran import ran_seconds


# zone-tool's line before a queue job's summary when it timed the build, anchored like ran's JOB_RAN.
JOB_BUILD = re.compile(r"^zone-tool: queued \d+ s, ran \d+ s \(job [^,)\n]+, build (\d+) s\)\nzone-test: ", re.M)


def build_seconds(text: str) -> int | None:
    """The build seconds of a step's zone-tool jobs, summed; None when no job line carries a build part, so the
    step's run counts whole (D585)."""
    builds = JOB_BUILD.findall(text)
    return sum(int(build) for build in builds) if builds else None


_CARGO = re.compile(r"    Finished .* target\(s\) in (?:(\d+)h )?(?:(\d+)m )?(\d+(?:\.\d+)?)s")
_SWIFTPM = re.compile(r"Build complete! \((\d+(?:\.\d+)?)s\)")
_INVOCATION = "Command line invocation:"
_BUILD_ACTIONS = frozenset({"build", "build-for-testing", "test"})
_CLOSERS = frozenset({"** TEST BUILD SUCCEEDED **", "** TEST BUILD FAILED **",
                      "** BUILD SUCCEEDED **", "** BUILD FAILED **"})
_CAPTURED_SECTIONS = (
    (re.compile(r"-{2,} Captured (?:stdout|stderr|log) (?:setup|call|teardown) -{2,}"),
     re.compile(r"_+ .+ _+|={2,} .+ ={2,}")),
    (re.compile(r"---- .+ (?:stdout|stderr) ----"), re.compile(r"failures:|test result:.*")),
)


class BuildClock:
    """Feed every output line with line(t, text); seconds(end) is the build time so far."""

    def __init__(self) -> None:
        self._total = 0.0
        self._invoked_at: float | None = None
        self._phase_start: float | None = None
        self._section_end: re.Pattern[str] | None = None

    def line(self, t: float, text: str) -> None:
        plain = lane_strip_colour(text).rstrip()
        self._section_end = _section_end_after(self._section_end, plain)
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
        if self._section_end is None:
            self._total += _reported(plain)

    def seconds(self, end: float) -> float:
        return float(self._total + (end - self._phase_start if self._phase_start is not None else 0.0))

    def record(self, end: float) -> dict:
        return {"build_seconds": round(self.seconds(end), 1)}


def _section_end_after(section_end: re.Pattern[str] | None, line: str) -> re.Pattern[str] | None:
    """The pattern that ends the captured-output section open after this line, or None outside one. Only an open
    section's own pattern ends it, so another tool's headers inside captured output change nothing."""
    if section_end is None:
        return next((end for start, end in _CAPTURED_SECTIONS if start.fullmatch(line)), None)
    return None if section_end.fullmatch(line) else section_end


def _reported(line: str) -> float:
    """The duration on cargo's or SwiftPM's own completion line, the whole line as the tool prints it, or 0."""
    if m := _CARGO.fullmatch(line):
        hours, minutes, secs = m.groups()
        return int(hours or 0) * 3600 + int(minutes or 0) * 60 + float(secs)
    if m := _SWIFTPM.fullmatch(line):
        return float(m.group(1))
    return 0.0


def build_part(record: object) -> str:
    build = record.get("build_seconds") if isinstance(record, dict) else None
    if isinstance(build, bool) or not isinstance(build, (int, float)):
        return ""
    return f", build {build:.0f} s"


def step_timing(text: str) -> dict[str, int]:
    """"ran" (ran_seconds) and "build" (build_seconds) of a step's output, each
    only when its reader finds it (0 is kept: a step answered from its record ran 0 seconds)."""
    timing = {"ran": ran_seconds(text), "build": build_seconds(text)}
    return {key: seconds for key, seconds in timing.items() if seconds is not None}
