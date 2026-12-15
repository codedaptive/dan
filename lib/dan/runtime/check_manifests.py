from __future__ import annotations

from pathlib import Path

from dan.manifest import reader
from dan.model.errors import FileError, JjError, TextError
from dan.ports.session import ManifestPorts


def main(ports: ManifestPorts, argv):
    teams = Path(argv[0]) if argv else ports.here.parent / "teams"
    bad = []
    for m in sorted(ports.files.glob(teams, '*.toml')):
        # history before both Teams: codeteam-land's Team reads `land` as a table, so `land = "x"` would trip it first.
        for what, read in (("TOML", lambda: reader.loads(ports.files.read_text(m))),
                           ("history", lambda: _history(ports, m)),
                           ("codeteam", lambda: ports.session_team(str(m))),
                           ("codeteam-land", lambda: ports.landing_team(str(m), create=False))):
            try:
                read()
            except SystemExit as e:
                bad.append(f"{m.name} ({what}): {e}")
                break
            except Exception as e:
                # Preserve the original diagnostic type when the file adapter normalized the error.
                cause = e.__cause__ if isinstance(e, (FileError, TextError)) else None
                bad.append(f"{m.name} ({what}): {type(cause or e).__name__}: {e}")
                break
    for line in bad:
        print(f"FAIL {line}", file=ports.stdout())
    print(f"manifests: {len(list(ports.files.glob(teams, '*.toml'))) - len(bad)} load, {len(bad)} do not", file=ports.stdout())
    return 1 if bad else 0


def _history(ports, m):
    """Raise shared's JjError carrying codeteam's history_problem text for manifest m, if it has one, so it prints as
    shared's refusal does."""
    if problem := ports.history_problem(m):
        raise JjError(problem)
