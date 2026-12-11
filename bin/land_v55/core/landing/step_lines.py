# step_lines: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def step_lines(result: dict) -> list[str]:
    lines = [f"{result['outcome']} {result['name']} ({result['seconds']:.0f} s)"]
    if step_failed(result["outcome"]):
        lines.extend(f"  | {line}" for line in result["tail"])
    return lines
