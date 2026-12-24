"""codeteam-check-manifests [DIR]: every teams/*.toml of this checkout loads.

Each manifest is read the four ways the tools read it: as TOML, for its `[land] history` (by codeteam's
history_problem, through dan.wujiflow.api.Workflow.history; a value either does not know, and jj, is
refused), by codeteam's Team (bin/codeteam: modes, tiers,
assistants, lanes) and by codeteam-land's Team. Nothing is created or changed. Exit 1 naming each manifest that does not load, so
it cannot land (2026-11-09: a Nagatha entry with a tier a lab team cannot have landed, aimodel's and
bench's manifests stopped loading, and aimodel's loop stayed down)."""
from pathlib import Path

from dan.program.session import open_session, prepare_session_environment, runtime_ports
from dan.ports.session import ManifestPorts
from dan.runtime import check_manifests as manifests


def _load(root: Path) -> ManifestPorts:
    """Load the two team readers from this checkout without executing either entry script."""
    session = open_session(runtime_ports(checkout=root), None)
    land = session.land_module()
    return ManifestPorts(stdout=session.ports.stdout, files=session.ports.files, here=root / "bin", session_team=session.Team,
                         landing_team=land.Team, history_problem=session.history_problem)


def check_manifests(root: Path, argv: list[str]) -> int:
    prepare_session_environment(ssh=False)
    return manifests.main(_load(root), argv)
