"""Which processes hold any of the given files open."""
from dan.model.errors import ProcessError


def check_open_files(files, ports) -> tuple[str, str]:
    """The holders' pids and, with none listed, why lsof's answer is unclear. Both empty means nothing is open."""
    if not files:
        return "", ""
    try:
        result = ports.proc.run(["lsof", "-t", "--", *sorted(map(str, files))], env=ports.env)
    except ProcessError as error:
        return "", str(error)
    pids, errors = " ".join(result.text().split()), result.error_text().strip()
    if pids or (result.returncode == 1 and not errors):
        return pids, ""
    return "", f"lsof exit {result.returncode}: {errors}"
