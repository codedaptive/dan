from pathlib import Path
from typing import TextIO

from dan.model.errors import FileError, ProcessError
from dan.ports.files import Files, is_file
from dan.ports.proc import Proc
from dan.runtime.doors.process_failure_reason import process_failure_reason
from dan.runtime.doors.tool_install_paths import TOOL_INSTALL_PATHS
from dan.runtime.doors.tool_install_smoke import tool_install_smoke

_OMEGA = "claude@omega"
_OPTIONS = ["-o", "BatchMode=yes", "-o", "ConnectTimeout=20"]
_SSH = ["ssh", *_OPTIONS, _OMEGA]


def _remote(proc: Proc, argv: list[str], timeout: int = 30, *, timeout_note: str = "") -> str | None:
    try:
        code = proc.run(argv, timeout=timeout).returncode
    except ProcessError as exc:
        return process_failure_reason(exc) + (timeout_note if exc.timeout is not None else "")
    return f"exit {code}" if code else None


def _discard(files: Files, proc: Proc, staged: Path, remote: str) -> str:
    errors = []
    try:
        files.remove(staged, missing_ok=True)
    except FileError as exc:
        errors.append(f"; cleanup on mac failed: {exc}")
    if reason := _remote(proc, [*_SSH, f"rm -f {remote}.staged"]):
        errors.append(f"; cleanup on omega failed: {reason}")
    return "".join(errors)


def _restore_mac(files: Files, installed: Path, had_build: bool) -> str | None:
    try:
        if had_build:
            files.move_atomic(installed.with_suffix(".previous"), installed)
        else:
            files.remove(installed)
    except FileError as exc:
        return f"go-back on mac failed: {exc}"
    return None


def _switch_mac(files: Files, installed: Path, had_build: bool) -> str | None:
    try:
        if had_build:
            files.move_atomic(installed, installed.with_suffix(".previous"))
        try:
            files.move_atomic(installed.with_suffix(".staged"), installed)
        except FileError as exc:
            if had_build:
                return f"{exc}; {_restore_mac(files, installed, had_build) or 'went back on mac'}"
            return str(exc)
    except FileError as exc:
        return str(exc)
    return None


def _switch_and_smoke(files: Files, proc: Proc, tool: str, installed: Path, remote: str) -> str | None:
    if reason := _remote(proc, [*_SSH, f"mv -f {remote}.staged {remote}"]):
        return f"switch on omega failed: {reason}"
    if reason := tool_install_smoke(files, proc, tool, installed):
        return f"smoke after the switch failed: {reason}"
    if reason := _remote(proc, [*_SSH, f"{remote} --version"]):
        return f"smoke after the switch failed: omega {remote} --version {reason}"
    return None


def _stage(files: Files, proc: Proc, build: Path, staged: Path, remote: str) -> str | None:
    try:
        files.ensure_folder(staged.parent)
        if files.exists(staged) and files.same_file(build, staged):
            return "staging on mac failed: build is the staging file"
        files.remove(staged, missing_ok=True)
        files.copy_metadata_and_bytes(build, staged)
    except FileError as exc:
        return f"staging on mac failed: {exc}"

    source = str(build)
    if source.startswith("-") or ":" in build.parts[0]:
        source = f"./{build}"
    if reason := _remote(proc, ["scp", "-p", *_OPTIONS, source, f"{_OMEGA}:{remote}.staged"], timeout=120):
        return f"staging on omega failed: scp {reason}{_discard(files, proc, staged, remote)}"
    return None


def _prepare_omega(proc: Proc, remote: str) -> tuple[bool, str | None]:
    try:
        code = proc.run([*_SSH, f"test -e {remote}"], timeout=30).returncode
    except ProcessError as exc:
        return False, process_failure_reason(exc)
    if code == 1:
        return False, None
    if code:
        return False, f"exit {code}"
    return True, _remote(proc, [*_SSH, f"mv -f {remote} {remote}.previous"],
                         timeout_note="; hosts may be mismatched")


def _go_back(files: Files, proc: Proc, installed: Path, had_build: bool, remote: str, omega_had_build: bool) -> str:
    mac = _restore_mac(files, installed, had_build)
    if reason := _remote(proc, [*_SSH, f"mv -f {remote}.previous {remote}" if omega_had_build else f"rm -f {remote}"]):
        return f"{mac or 'went back on mac'}; go-back on omega failed: {reason}"
    if mac:
        return f"{mac}; went back on omega"
    return "went back on mac and omega"


def cmd_install_tool(files: Files, proc: Proc, home: Path, tool: str, build: Path, out: TextIO) -> int:
    prefix = f"install-tool: {tool}"
    if tool not in TOOL_INSTALL_PATHS:
        print(f"{prefix} unknown tool", file=out)
        return 2
    if not is_file(files, build):
        print(f"{prefix} build is not a file: {build}", file=out)
        return 2

    remote = TOOL_INSTALL_PATHS[tool]
    installed = home / remote
    staged = installed.with_suffix(".staged")
    if reason := _stage(files, proc, build, staged, remote):
        print(f"{prefix} {reason}; nothing switched", file=out)
        return 1
    if reason := tool_install_smoke(files, proc, tool, staged):
        print(f"{prefix} smoke before the switch failed: {reason}; nothing switched"
              f"{_discard(files, proc, staged, remote)}", file=out)
        return 1

    had_build = files.exists(installed)
    if reason := _switch_mac(files, installed, had_build):
        print(f"{prefix} switch on mac failed: {reason}{_discard(files, proc, staged, remote)}", file=out)
        return 1
    omega_had_build, reason = _prepare_omega(proc, remote)
    if reason:
        print(f"{prefix} switch on omega failed: {reason}; "
              f"{_restore_mac(files, installed, had_build) or 'went back on mac'}", file=out)
        return 1
    if failure := _switch_and_smoke(files, proc, tool, installed, remote):
        print(f"{prefix} {failure}; {_go_back(files, proc, installed, had_build, remote, omega_had_build)}", file=out)
        return 1

    print(f"{prefix} installed from {build}; previous build at {installed.with_suffix('.previous')}", file=out)
    return 0
