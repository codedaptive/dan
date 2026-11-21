# step_results: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
# The codeteam_step_timing import sits here with step_results, its one user: step_results reads it only
# when called, so loading it after the definitions above changes nothing.

# The entry imports these too; the lines here let scripts/interface_extract.py, which reads one file at a
# time, see the codeteam_step_timing.step_timing this file uses.
import codeteam_step_timing


def step_results(tree: str | Path, steps: list[tuple[str, str]], env: dict[str, str], *,
                 concurrent: bool = True, on_result: Callable[[dict], None] | None = None,
                 keep_text: bool = False, group: str | None = None) -> list[dict]:
    """Run every step, concurrently by default, and time each through its output closing: "seconds", and "start"
    and "end" in epoch seconds to 0.1 (D564). A step whose output names zone-test records carries their paths as
    "records" (record_paths, D554). zone-tool's own run of the step's jobs is "ran" (R-26) and the build within it
    "build" (D585), each when the output gives it (step_timing). keep_text keeps each
    step's whole output under "text" (Stage 5 saves a failing step's log from it). A step that did not pass and
    whose output says the machine stopped it carries "stopped_by" (D402, D406). Given a group, each result carries
    it as "group" (D486)."""
    if not steps:
        return []
    procs = ((name, time.time(), subprocess.Popen(cmd, shell=True, cwd=tree, stdout=subprocess.PIPE,
                                                stderr=subprocess.STDOUT, text=True, env=env,
                                                start_new_session=True)) for name, cmd in steps)

    def finish(job):
        name, started, pr = job
        text = pr.communicate()[0] or ""
        ended = time.time()
        outcome = step_outcome(pr.returncode, text)
        result = {"name": name, "outcome": outcome, "seconds": ended - started, "start": round(started, 1),
                  "end": round(ended, 1), "tail": text.splitlines()[-30:]} \
            | ({"group": group} if group is not None else {})
        if paths := record_paths(text):
            result["records"] = paths
        if (waited := queued_seconds(text)) is not None:
            result["queued"] = waited
        result |= codeteam_step_timing.step_timing(text)
        if kind := stopped_by(outcome, text):
            result["stopped_by"] = kind
        return result | {"text": text} if keep_text else result

    if not concurrent:
        return serial_results(procs, finish, on_result, stop_steps)
    procs = list(procs)
    # A slow first step must not delay reading or timing the other steps.
    with ThreadPoolExecutor(max_workers=len(procs)) as pool:
        futures = [pool.submit(finish, proc) for proc in procs]
        try:
            for future in as_completed(futures):
                if on_result is not None:
                    on_result(future.result())
        except BaseException:
            stop_steps(procs)       # else the pool's shutdown waits for every running step to end
            raise
        return [future.result() for future in futures]
