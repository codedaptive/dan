from __future__ import annotations

from collections.abc import Callable, Mapping

from dan.ports.scheduler import Screen


class _HeldScreen(Screen):
    """Holds every pane: never an exit dialog, never the session's own input box, and no draft reader."""

    def exit_dialog(self, text: str) -> bool:
        return False

    def agent_view(self, text: str) -> str | None:
        return "held"


def screen_for_harness(claude: Screen, harness_of: Callable[[Mapping, str], str],
                       manifest: Mapping, key: str) -> Screen:
    """claude's reader for a claude seat; any other harness is held, so nothing is typed into it. An unknown harness
    value raises its ValueError."""
    return claude if harness_of(manifest, key) == "claude" else _HeldScreen()
