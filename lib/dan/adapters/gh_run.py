from pathlib import Path

from dan.model.errors import ProcessError
from dan.model.process import Result
from dan.model.release_error import ReleaseError
from dan.ports.proc import Proc


def gh_run(proc: Proc, words: list[str], repo: Path) -> Result:
    try:
        result = proc.run(words, cwd=str(repo), capture="both", stdin=b"")
    except ProcessError as error:
        raise ReleaseError(error.stderr.decode(errors="replace") or str(error)) from error
    if result.returncode:
        raise ReleaseError(result.error_text() or f"{' '.join(words[:3])} exited {result.returncode}")
    return result
