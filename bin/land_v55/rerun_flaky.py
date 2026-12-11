"""rerun_flaky: run once more, fresh, the flaky ccjin checks of the G7-family steps that failed, and let that run's
verdict stand (SPEC v5.5 §8 step 3, "On a team that tests through ccjin", rule 1)."""
from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def rerun_flaky(team: Team, folder: Path, steps: list[tuple[str, str]], results: list[dict]) -> list[dict]:
    """results (step_results' answer for steps, in order), with each failed ccjin step whose status names a flaky
    check run again: fresh_failed_receipts runs that step's flaky checks (those where flaky does not count) once more with `<ccjin> run --fresh <ids>`
    in folder, and when every check of the step is then proven, the step's result counts as passed (outcome "PASS")
    and a line saying so is printed. Any other step, or one still holding a check that is not proven, keeps its
    result, and g7_test_failures reads its failures. Nothing runs a third time: the flaky checks run once here."""
    failed = [(at, step) for at, (step, result) in enumerate(zip(steps, results)) if host.step_failed(result["outcome"])]
    after = host.fresh_failed_receipts(team, folder, [step for _, step in failed], ("flaky",))
    results = list(results)
    for (at, (name, _)), checks in zip(failed, after):
        if checks and all(check.get("verdict") == "proven" for check in checks):
            results[at] = results[at] | {"outcome": "PASS"}
            print(f"G7: {name}: PASS: its flaky checks were proven on a fresh run (`ccjin run --fresh`)", flush=True)
    return results
