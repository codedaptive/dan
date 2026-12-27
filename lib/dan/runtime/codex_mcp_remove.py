from collections.abc import Mapping
from typing import TextIO

from dan.model.codex_launch_refused import CodexLaunchRefused
from dan.paths.codex_home import codex_home
from dan.ports.files import Files
from dan.ports.proc import Proc
from dan.runtime.codex_mcp_record import CodexMcpRecord
from dan.runtime.codex_mcp_run import codex_mcp_run


def codex_mcp_remove(proc: Proc, files: Files, record: dict, environ: Mapping[str, str],
                     name: str, *, stderr: TextIO) -> bool:
    try:
        home = codex_home(environ, files.expanduser)
    except CodexLaunchRefused as error:
        stderr.write(f"codex mcp remove {name}: {error}\n")
        return False
    servers = CodexMcpRecord(files, home)
    added = servers.names()
    if name not in added:
        return False
    codex = record["harness_bin"]["codex"]["path"]
    codex_mcp_run(proc, codex, home, environ, "remove", name)
    added.remove(name)
    servers.write(added)
    return True
