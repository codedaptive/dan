"""The loop's composition of a Team."""
from functools import partial
from pathlib import Path

from dan.manifest.install_record import install_record
from dan.model.team import TeamSettings
from dan.ports.team import TeamPorts

from .team import Team


def compose_team(session, legacy, *, files, clock, proc, env, home: Path, log, seats_factory, probe_factory) -> Team:
    """A Team for the bound v1 team `legacy`, over the collaborators the program passes. An installer record that
    cannot be read is kept in the settings as its error, for the launch that needs it to report."""
    try:
        record = install_record(files=files, team=legacy.product)
    except Exception as error:
        record = error.with_traceback(None)
    known = {} if isinstance(record, Exception) else record
    seats = seats_factory(session, legacy, install_record=known, hooks_sha256=known.get("hooks_sha256"))
    ports = TeamPorts(files, clock, seats, home / ".claude/tasks", log, env)
    config = Path(env.get("CODETEAM_CLAUDE_JSON", home / ".claude.json")).expanduser()
    team = Team(str(legacy.manifest), TeamSettings(env.get("CT_LANE_CAP", "16"), config, record), ports)
    team.proc = proc
    team.probe_factory = probe_factory
    team.post = partial(session.post, legacy)
    return team
