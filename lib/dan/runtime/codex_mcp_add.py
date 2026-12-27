import json
from collections.abc import Mapping, Sequence

from dan.paths.codex_home import codex_home
from dan.ports.files import Files
from dan.ports.proc import Proc
from dan.runtime.codex_mcp_record import CodexMcpRecord
from dan.runtime.codex_mcp_run import codex_mcp_run


def codex_mcp_add(proc: Proc, files: Files, record: dict, environ: Mapping[str, str],
                  name: str, server: Sequence[str]) -> bool:
    home = codex_home(environ, files.expanduser)
    codex = record["harness_bin"]["codex"]["path"]
    result = codex_mcp_run(proc, codex, home, environ, "list", "--json")
    if name in {entry["name"] for entry in json.loads(result.text())}:
        return False
    codex_mcp_run(proc, codex, home, environ, "add", name, *server)
    servers = CodexMcpRecord(files, home)
    added = servers.names()
    if name not in added:
        added.append(name)
        servers.write(added)
    return True
