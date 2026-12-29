from __future__ import annotations

from collections.abc import Mapping

from dan.manifest.seat_harness import seat_harness


def codex_helper_text(manifest: Mapping, key: str) -> str:
    if seat_harness(manifest, key) != "codex":
        return ""
    return (
        "\n## Helpers\n\n"
        f"Start every Claude-model helper with `codeteam2 helper {key} <agent> <prompt>`, which runs it with "
        "`claude -p`. Pass no manifest argument: the manifest and `CODEX_HOME` are inherited. "
        "Start helpers on OpenAI models with the native `spawn_agent`.\n"
    )
