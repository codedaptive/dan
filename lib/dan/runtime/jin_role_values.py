from dan.manifest.reader import runs_ccjin
from dan.runtime.role_text import CCJIN


def jin_role_values(t) -> dict[str, str]:
    if not runs_ccjin(t):
        return {"scripted_proof": "", "g7_runner": "It runs", "g7_proof": ""}
    rit = f"`{CCJIN} prove --level rit`"
    return {
        "scripted_proof": f" and `{CCJIN} prove --level zit` passes on it",
        "g7_runner": (
            f"On a Jin team it runs {rit} against the landing base. Publication requires that same tested tip. "
            "On other teams it runs"
        ),
        "g7_proof": f"on a Jin team, {rit} for this landing, otherwise ",
    }
