# revert_args: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def revert_args(parents: list[str]) -> list[str]:
    return ["revert", *(["-m", "1"] if len(parents) == 2 else []), "--no-edit"]
