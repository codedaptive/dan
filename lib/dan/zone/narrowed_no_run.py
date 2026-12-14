"""Report an empty test plan when a filter or an inner Jin run requires a test."""


from dan.zone.ccjin_command_run import narrowing_words
from dan.zone.run_planned import NO_RUN


def narrowed_no_run(runs: list, target: str, *, ports) -> int | None:
    if runs:
        return None
    if narrowing_words(ports=ports):
        print(f"test-one: {target}: the filter selected no test", flush=True)
        return NO_RUN
    if ports.env.get("CODETEAM_CCJIN_INNER") == "1":
        print(f"test-one: {target}: no test, and the folder is no zone", flush=True)
        return NO_RUN
    return None
