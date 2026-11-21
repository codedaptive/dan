# run_steps: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def run_steps(tree: str | Path, steps: list[tuple[str, str]], env: dict[str, str], *,
              concurrent: bool = True, on_result: Callable[[dict], None] | None = None) -> tuple[bool, list[str]]:
    """Run every step without a time limit, concurrently by default; exit 124 or a final HUNG verdict fails the batch."""
    results = step_results(tree, steps, env, concurrent=concurrent, on_result=on_result)
    return all(result["outcome"] == "PASS" for result in results), [line for result in results for line in step_lines(result)]
