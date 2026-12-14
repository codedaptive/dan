"""The detached worker holds the inherited lock until the final line is published."""
from dan.model.errors import ProcessError


def warm(files, proc, dest, log):
    files.write(log, "")
    try:
        rc = proc.run(["make", "--no-print-directory", "warm"], cwd=dest, log=log).returncode
    except ProcessError as error:
        rc = type(error.__cause__ or error).__name__
    files.append(log, f"warm ended: {rc}\n")
