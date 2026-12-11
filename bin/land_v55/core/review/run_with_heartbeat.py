# run_with_heartbeat: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def run_with_heartbeat(tree: Path, steps: list[tuple[str, str]], env: dict[str, str], interval: float,
                       stop: threading.Event) -> bool:
    """Run the steps, flushing each one's summary as it ends and a `waiting:` line every interval while any is pending.

    land-check kills the suite when its log stops growing for CODETEAM_HANG_WINDOW and its process tree is idle. A
    step (one `zone-tool test` run, in the suite's process tree) prints only `done:` lines until its scripts end, and
    its output reaches the log only when the step ends, so a long step would look hung without the heartbeat. Its lines
    start with `waiting:` and so never match validation_tests' step pattern."""
    pending = [name for name, _ in steps]
    lock = threading.Lock()

    def finished(result: dict) -> None:
        with lock:
            pending.remove(result["name"])
            print("\n".join(step_lines(result)), flush=True)

    def beat() -> None:
        started = time.monotonic()
        while not stop.wait(interval):
            with lock:
                if not pending:
                    return
                print(f"waiting: {', '.join(pending)} ({time.monotonic() - started:.0f} s)", flush=True)

    heartbeat = threading.Thread(target=beat, daemon=True)
    heartbeat.start()
    try:
        ok, _ = run_steps(tree, steps, env, on_result=finished)
    finally:
        stop.set()
        heartbeat.join()
    return ok
