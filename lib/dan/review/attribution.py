"""Review attribution."""
from collections.abc import Callable


# The name of the one test a batch of refused steps counts as is this prefix, the cause, then ")".
BATCH = "compile batch ("


def batch_name(cause: str) -> str:
    """The name of the one test a batch of steps refused for cause counts as."""
    return f"{BATCH}{cause})"


def compile_folder_zone(name: str, folder_owner: Callable[[str], str]) -> str | None:
    """orc for the compile batch step; folder_owner(<folder>) for another "compile <zone> (<folder>)" step; else
    None."""
    if not (name.startswith("compile ") and " (" in name and name.endswith(")")):
        return None
    if name.startswith(BATCH):
        return "orc"
    return folder_owner(name.split(" (", 1)[1][:-1])


def step_zone(name: str, is_test_step: Callable[[str], bool], step_owner: Callable[[str], str]) -> str | None:
    """The zone a "compile <zone> (...)" step names; step_owner(name) for a test step; else None."""
    if name.startswith("compile ") and " (" in name:
        return name.split(" ", 1)[1].split(" (", 1)[0]
    return step_owner(name) if is_test_step(name) else None


def batch_owner(rows: list[dict], zone: str | None) -> dict:
    """The last row whose "zones" holds zone; else, or when zone is None, the last row."""
    return next((row for row in reversed(rows) if zone is not None and zone in row["zones"]), rows[-1])


def recheck_owner(rows: list[dict], row: dict, step_zone: Callable[[str], str | None],
                  landed: Callable[[str], dict | None],
                  validation_zone: Callable[[str], str]) -> Callable[[dict], tuple[dict, dict | None]]:
    """owner(test) -> (owner row, its landed record) for the recheck of rows run as row (row["M"] is the batch's M)."""
    if row.get("move"):
        return lambda test: (row, {"wo": "v54-move", "feature": "v54-move", "zone": validation_zone(test["name"])})

    def owner(test: dict) -> tuple[dict, dict | None]:
        owner_row = batch_owner(rows, step_zone(test["name"])) | {"M": row["M"]}
        return owner_row, landed(owner_row["wo"])
    return owner


# codeteam-land's tool check prints this, then the reason, as the last line of a check its tool could not run.
COULD_NOT_RUN = "the check could not run:"


def refusal_cause(step: dict) -> str | None:
    """The text from the could-not-run marker to the end of the last tail line holding it, stripped; None if none.
    Causes come from non-passing steps only: a passing step (a queue-run "outcome" of "PASS", or a recheck "result"
    of "pass") gives None whatever its tail holds."""
    if step.get("outcome") == "PASS" or step.get("result") == "pass":
        return None
    for line in reversed(step.get("tail") or []):
        if COULD_NOT_RUN in line:
            return line[line.index(COULD_NOT_RUN):].strip()
    return None
