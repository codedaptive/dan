from pathlib import Path

from dan.model.errors import FileError, ProcessError
from dan.ports.files import Files
from dan.ports.proc import Proc
from dan.runtime.doors.process_failure_reason import process_failure_reason


def _steps(tool: str, binary: str, folder: str):
    yield ["git", "init", "-q"], (0,)
    yield ["git", "add", "-A"], (0,)
    yield ["git", "-c", "user.name=smoke", "-c", "user.email=smoke@localhost", "commit", "-qm", "smoke"], (0,)
    yield [binary, "--version"], (0,)
    match tool:
        case "ccting":
            yield [binary, "status", folder], (0,)
        case "cctao":
            yield [binary, "check", "a.py"], (0,)
        case "ccwuji":
            yield [binary, "init"], (0, 3)
            yield [binary, "log"], (0,)
        case "ccjin":
            yield [binary, "init"], (0, 3)
            yield [binary, "prove", "--level", "zut", "--plan"], (0, 3, 4)


def tool_install_smoke(files: Files, proc: Proc, tool: str, binary: Path) -> str | None:
    try:
        folder = files.temporary_folder()
        try:
            files.write_text(Path(folder) / "a.py", "x = 1\n")
            files.write_text(Path(folder) / "pyproject.toml", '[project]\nname = "smoke"\nversion = "0.0.0"\n')
            for argv, accepted in _steps(tool, str(binary), folder):
                try:
                    code = proc.run(argv, cwd=folder, timeout=15).returncode
                except ProcessError as exc:
                    return f"{' '.join(argv)} {process_failure_reason(exc)}"
                if code not in accepted:
                    return f"{' '.join(argv)} exit {code}"
        finally:
            files.discard_folder(folder)
    except FileError as exc:
        return f"smoke folder: {exc}"
    return None
