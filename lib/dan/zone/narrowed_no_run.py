"""Report an empty test plan when a filter or an inner Jin run requires a test."""



from dan.zone.run_planned import NO_RUN


def narrowed_no_run(runs: list, target: str, *, ports) -> int | None:
    if runs:
        return None
    if any(ports.env.get(key, "").strip() for key in ("PYTEST_ARGS", "SWIFT_TEST_ARGS", "CARGO_TEST_ARGS")):
        print(f"test-one: {target}: the filter selected no test", flush=True)
        return NO_RUN
    return None
