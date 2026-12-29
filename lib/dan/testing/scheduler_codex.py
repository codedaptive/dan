import json
from collections.abc import Callable, Mapping

from dan.model.errors import HerdrError
from dan.model.process import Result


def thread_record_stand_in(thread_id: str, source: str = "startup") -> str:
    return json.dumps({"harness": "codex", "thread_id": thread_id, "source": source})


def seat_harness_stand_in(harnesses: Mapping[str, str]) -> Callable[[Mapping, str], str]:
    def seat_harness(manifest: Mapping, key: str) -> str:
        return harnesses.get(key, "claude_code")

    return seat_harness


def install_record_stand_in(codex_path: str | None = None) -> dict:
    record = {
        "exists": False,
        "harness": {"claude_code": False, "codex": False},
        "harness_bin": {},
        "branches": {"develop": "develop", "candidate": "candidate", "main": "main"},
        "mirror_remote": "origin",
        "codex_hooks_sha256": None,
    }
    if codex_path is not None:
        record["harness"]["codex"] = True
        record["harness_bin"]["codex"] = {"path": codex_path, "version": "0.179.0"}
    return record


def codex_version_stand_in(proc, path: str, output: bytes) -> None:
    proc.programs[path] = lambda request: (0, Result(0, output))


def with_typing(panes, clock):
    panes.typed = []
    panes.typing_times = []
    panes.key_times = []
    send_keys = panes.agent_send_keys

    def agent_type(target: str, text: str) -> str:
        row = next(row for row in panes.agents() if target in (row["name"], row["pane_id"]))
        if panes.agent_get(row["pane_id"])["agent_status"] == "blocked":
            raise HerdrError("agent_blocked")
        panes.typed.append((target, text))
        panes.typing_times.append(clock.monotonic())
        if isinstance(getattr(panes, "screen", None), str):
            panes.screen += text
        else:
            panes.screens[row["pane_id"]] += text
        return row["pane_id"]

    def agent_send_keys(target: str, *keys: str, by_pane: bool = False) -> None:
        send_keys(target, *keys, by_pane=by_pane)
        panes.key_times.extend(clock.monotonic() for _ in keys)

    panes.agent_type = agent_type
    panes.agent_send_keys = agent_send_keys
    return panes
