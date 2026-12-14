"""What a blocked helper waits on (SPEC-api-retry-wait-2026-12-02 §4.4, blocked): a command, with its build-queue
ticket, or a helper of its own with that helper's state."""
import json
import re
from collections.abc import Callable
from pathlib import Path

from dan.model.records import Scan
from .helper_meta import helper_meta

_TICKET = re.compile(r"job wait ([\w-]+)")


def _own_helper(folder: Path, tool_id: str) -> str | None:
    """The helper whose meta names `tool_id` as the tool call that started it."""
    for meta_path in folder.glob("agent-*.meta.json"):
        try:
            meta = json.loads(meta_path.read_text())
        except (OSError, ValueError):
            continue
        if isinstance(meta, dict) and meta.get("toolUseId") == tool_id:
            return meta_path.name[len("agent-"):-len(".meta.json")]
    return None


def _running(s: Scan, state_of: Callable[[str], str]) -> list[tuple[str, str | None]]:
    """(tool_use id, helper id or None) for each command or helper started in the background with no finished
    notification; a helper also counts finished once its own state is handed back or dead."""
    out = []
    for kind, ident, tool in s.launched:
        if ident in s.finished:
            continue
        if kind == "helper" and state_of(ident) in ("handed back", "dead"):
            continue
        out.append((tool, ident if kind == "helper" else None))
    return out


def _waits_on(folder: Path, s: Scan, tool: str, child: str | None, state_of: Callable[[str], str]) -> str:
    """`helper <id> (<description>), <its state>` for a helper of its own, else `command <the command>` with
    ` (build-queue job <ticket>)` when the command or its result names one; a call with no command is
    `tool call <name>`."""
    child = child or _own_helper(folder, tool)
    if child:
        return f"helper {child} ({helper_meta(folder, child).get('description', '')}), {state_of(child)}"
    block = s.calls.get(tool, ({}, {}))[1]
    command = (block.get("input") or {}).get("command")
    if not command:
        return f"tool call {block.get('name')}"
    ticket = _TICKET.search(f"{command}\n{s.results.get(tool, '')}")
    return f"command {command}" + (f" (build-queue job {ticket.group(1)})" if ticket else "")
