from __future__ import annotations

from pathlib import Path

from dan.landing.folders.completion_clean import completion_clean
from dan.landing.folders.kept_line import kept_line
from dan.landing.folders.remove import remove_request_tree
from dan.landing.folders.retirement import retire_request
from dan.landing.shared.cache import clean_dirs
from dan.landing.shared.tracked_output import tracked_output
from dan.model.errors import JjError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.zone.storage import children


def finish_joined_folder(ports: LandingPorts, team: Team, rec: dict) -> bool:
    """Retire the joined request only after cleaning it and removing its build output and folder."""
    tree = Path(rec["tree"])
    try:
        if not ports.files.is_link(tree) and ports.files.is_dir(tree):
            if not completion_clean(ports, team, rec, tree):
                return False
            names = clean_dirs(ports)
            for entry in children(tree, ports=ports):
                if (entry.name in names and not ports.files.is_link(entry) and ports.files.is_dir(entry)
                        and not tracked_output(ports, tree, entry.name)):
                    ports.files.remove_tree(entry)
        remove_request_tree(ports, team, rec, clean=False)
    except (JjError, OSError) as e:
        return _kept(ports, rec, str(e))
    except SystemExit:
        return _kept(ports, rec, f"{tree} not removed")
    retire_request(ports, team, rec, "join", quiet=True)
    return True


def _kept(ports: LandingPorts, rec: dict, reason: str) -> bool:
    ports.emit(kept_line(rec["wo"], reason), file=ports.stderr())
    return False
