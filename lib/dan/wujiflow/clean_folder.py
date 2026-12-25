"""Clean a request folder before it is removed."""
from dan.model.errors import ProcessError
from dan.ports.proc import Proc


def clean_folder(proc: Proc, folder, makefile) -> str | None:
    """Run makefile's zone-clean in folder; return the failure's text, or None when it passes."""
    try:
        result = proc.run(["make", "-C", str(folder), "-f", str(makefile), "zone-clean"], cwd=str(folder))
    except ProcessError as failure:
        return f"make zone-clean failed in the folder: {failure}"
    if result.returncode:
        text = result.error_text().strip()
        return f"make zone-clean failed in the folder: exit {result.returncode}" + (f": {text}" if text else "")
    return None
