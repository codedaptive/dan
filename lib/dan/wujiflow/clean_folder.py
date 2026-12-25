"""Clean a request folder before it is removed."""
from dan.model.errors import ProcessError
from dan.paths.clean_make_env import clean_make_env
from dan.ports.proc import Proc


def clean_folder(proc: Proc, folder, makefile, env) -> str | None:
    """Run makefile's zone-clean in folder; return the failure's text, or None when it passes."""
    try:
        result = proc.run(["make", "-C", str(folder), "-f", str(makefile), "zone-clean"], cwd=str(folder),
                          env=clean_make_env(env))
    except ProcessError as failure:
        return f"make zone-clean failed in the folder: {failure}"
    if result.returncode:
        text = result.error_text().strip()
        return f"make zone-clean failed in the folder: exit {result.returncode}" + (f": {text}" if text else "")
    return None
