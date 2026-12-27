from collections.abc import Callable
from pathlib import Path
from subprocess import CalledProcessError, TimeoutExpired

from dan.deck.collect.team_manifests import team_manifests
from dan.model.errors import TerminalError
from dan.model.team_session import team_session
from dan.ports.deck import DeckPorts
from dan.ports.hc_core import HcCore
from dan.team.constants import CODETEAM2, CT_HOME

DECK = "deck"
DECK_SESSION = "dan-deck"


def deck_terminal(ports: DeckPorts, hc_core: HcCore, out: Callable[[str], object], teams: list[str],
                  no_motion: bool = False, *, teams_dir: Path | None = None) -> int:
    labels = {"dan.seat": DECK}
    try:
        if len(teams) == 1:
            path = next((p for p in team_manifests(ports, teams_dir) if p.stem == teams[0]), None)
            if path is None:
                out(f"deck: no manifest for team {teams[0]}")
                return 1
            product = ports.manifest(path).product
            session = team_session(product)
            labels["dan.team"] = product
        else:
            session = DECK_SESSION
            hc_core.ensure(session)
        terminals = ports.open_terminals(session)
        if terminals is None:
            out(f"hc: no terminals for session {session}")
            return 1
        if any(t.state == "live" for t in terminals.list(labels)):
            out("deck already running")
            return 0
        terminals.run(DECK, str(CT_HOME), [str(CODETEAM2), "deck", *teams,
                                           *(["--no-motion"] if no_motion else [])], labels)
    except (TerminalError, CalledProcessError, TimeoutExpired, OSError) as e:
        out(f"hc: {e}")
        return 1
    return 0
