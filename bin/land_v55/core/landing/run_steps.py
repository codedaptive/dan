# run_steps: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def run_steps(tree: str | Path, steps: list[tuple[str, str]], env: dict[str, str], *,
              concurrent: bool = True, on_result: Callable[[dict], None] | None = None) -> tuple[bool, list[str]]:
    """Run every step without a time limit, concurrently by default; a failed step (step_failed) fails the batch, a
    SKIPPED one does not, unless on_result (no_check_judge) has made it a FAIL."""
    results = step_results(tree, steps, env, concurrent=concurrent, on_result=on_result)
    return (not any(step_failed(result["outcome"]) for result in results),
            [line for result in results for line in step_lines(result)])
