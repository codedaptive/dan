"""Whether Codex took the text the loop typed, from the files Codex writes for its turns."""
from __future__ import annotations

from typing import TYPE_CHECKING

from dan.model.codex_launch_refused import CodexLaunchRefused
from dan.model.team import Session
from dan.paths.codex_home import codex_home
from dan.timefmt.epoch import epoch
from dan.transcripts.tail import parse_lines

from .codex_thread_id import codex_thread_id
from .prepare_point import launch_context

if TYPE_CHECKING:
    from .runtime import Runtime


def codex_enter_submitted(rt: Runtime, s: Session, typed: dict) -> bool:
    ctx = launch_context(rt.files, rt.team.dir / "launch" / f"{s.key}.sh")
    thread = codex_thread_id(rt.files, ctx, s.key)
    if not thread:
        return False
    try:
        home = codex_home({**rt.ports.child_env(), **ctx}, rt.files.expanduser)
    except CodexLaunchRefused:
        return False
    pattern = home / "sessions/*/*/*" / f"rollout-*-{thread}.jsonl"
    return any(_holds(rt.files, path, typed) for path in rt.files.glob(str(pattern)))


def _holds(files, path: str, typed: dict) -> bool:
    try:
        if files.info(path).mtime < typed["at"]:
            return False
        data = files.read_bytes(path)
    except OSError:
        return False
    wanted = "".join(typed["text"].split())
    return any(wanted in "".join(_user_text(record).split()) and (epoch(record.get("timestamp")) or 0) >= typed["at"]
               for record in parse_lines(data))


def _user_text(record: dict) -> str:
    match record:
        case {"type": "response_item", "payload": {"type": "message", "role": "user", "content": list(content)}}:
            return "".join(str(part.get("text", "")) for part in content
                           if isinstance(part, dict) and part.get("type") == "input_text")
    return ""
