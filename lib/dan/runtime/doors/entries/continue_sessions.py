"""codeteam-continue: a mechanical sweep (Bob, 2026-11-04). Run by cron every minute.

A turn that ends on "API Error: Connection lost mid-response. The response above may be incomplete." leaves the
session idle mid-task, and nothing wakes it until mail arrives. This finds those sessions in herdr and types
"continue" to them, once per ended turn.

It types only when all of these hold:
- the session is a codeteam team's (its herdr name starts with a team's product) and the team is not HALTED or down;
- herdr shows it idle or done (its turn has ended; never into a working or blocked session);
- the error is the last thing it printed: among the last few non-empty lines above its input box;
- its input box is empty (nobody is typing in it);
- it hasn't been nudged since its turn ended (herdr's completion count has moved since the last nudge);
- herdr's pid and birth token for it equal the identity its team's state recorded for this start (identity_refused);
  a session with no recorded identity, or none in its team, gets nothing; the refusal text is logged and kept as
  `unknown_owner` in its state entry. The owner is checked only when it is about to type (after the error line, no
  draft, under the hourly cap); an agent those tests stop keeps the mark until a later check finds the recorded
  owner again and clears it.
After 5 nudges in an hour for the same session it stops nudging it and sends Bob a herdr notification instead.
Log: codeteam/scratchpad/continue.log.
State: codeteam/run/continue-state.json (per session: nudge record and any `unknown_owner`).
"""
from dataclasses import replace
from pathlib import Path

from dan.screen import reader as screen_mod          # noqa: E402
from codeteam2.machine import open_panes as Herdr  # noqa: E402
from dan.scheduler.identity_refused import identity_refused  # noqa: E402
from codeteam2.program import open_team as Team  # noqa: E402

from dan.adapters.clock import SystemClock
from dan.adapters.files import LocalFiles
from dan.manifest import reader
from dan.manifest.runtime import runtime_settings
from dan.ports.session import ContinuePorts
from dan.runtime import continue_tool


def _herdr_sessions(files: LocalFiles, root: Path) -> list[str]:
    sessions = set()
    for path in files.glob(root / "teams", "*.toml"):
        try:
            m = reader.loads(files.read_text(path))
            settings = runtime_settings(m.get("v2", {}), m.get("session_cache_ttl", "1h"))
        except Exception:
            continue
        sessions.add(settings["herdr_session"])
    return sorted(sessions)


def continue_sessions(root: Path, argv: list[str]) -> None:
    files = LocalFiles()
    ports = ContinuePorts(files=files, clock=SystemClock(), home=root, log=root / "scratchpad/continue.log",
                          state=root / "run/continue-state.json", session="",
                          plain=screen_mod.plain, prompt=screen_mod.PROMPT, draft=screen_mod.draft,
                          open_team=Team, open_panes=Herdr, identity_refused=identity_refused)
    for session in _herdr_sessions(files, root):
        continue_tool.main(replace(ports, session=session))
