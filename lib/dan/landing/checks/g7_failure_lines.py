from dan.landing.checks.proof import failures
from dan.model.jin import Proof


def g7_failure_lines(proof: Proof) -> list[str]:
    lines = []
    for row in proof["tests"]:
        if failures({**proof, "tests": [row]}):
            message = row.get("message")
            lines.append(f"{row['test']}: {message}" if message else row["test"])
    if proof["exit"] == 1:
        lines.extend(map(str, proof["findings"]))
    return lines
