from collections.abc import Mapping
from pathlib import Path

from dan.adapters.memory_catalog_toml import TomlMemoryCatalog
from dan.manifest.manifest_seat_roles import ManifestSeatRoles
from dan.manifest.seat_agents import seat_agents
from dan.model.agent_role import agent_role
from dan.model.allows import allows
from dan.model.session_key import session_key
from dan.model.team_memory_error import TeamMemoryError
from dan.model.team_name import team_name
from dan.model.team_refusal import team_refusal
from dan.ports.files import Files
from dan.program.team_memory import memory_policy
from dan.seat.seat_memory_access import seat_memory_access


def _seat_lookup(manifest_path: Path, seat: str) -> str:
    return f"{manifest_path}: looked for {seat} in [[assistants]], [[lanes]] and orc_agent"


def _no_role(manifest_path: Path, seat: str) -> str:
    return f"CODETEAM_SESSION={seat} has no role in {_seat_lookup(manifest_path, seat)}"


def _caller(seat: str, role: str, agent: str | None) -> str:
    return f"{seat} ({role})" if agent is None else f"{seat} ({role}) as {agent}"


def _other_team(manifest: Mapping, environ: Mapping[str, str], manifest_path: Path) -> str | None:
    return team_refusal(environ.get("CODETEAM_TEAM"),
                        team_name(manifest.get("product"), manifest_path.stem), manifest_path)


def _own_handoff(manifest: Mapping, environ: Mapping[str, str], seat: str, manifest_path: Path) -> str | None:
    if seat_agents(manifest).get(seat) is None:
        return _no_role(manifest_path, seat)
    return _other_team(manifest, environ, manifest_path)


def _policy_access(
    manifest: Mapping, environ: Mapping[str, str], seat: str, catalog: TomlMemoryCatalog,
    scope: str, kind: str, action: str,
    *, manifest_path: Path, target: str | None, agent: str | None,
) -> str | None:
    try:
        table = catalog.memory_access()
        roles = ManifestSeatRoles(manifest, table)
    except TeamMemoryError as exc:
        return str(exc)
    role = roles.role(seat)
    if role is None:
        return _no_role(manifest_path, seat)
    if action not in ("read", "read-write"):
        return f"unknown action {action} for {kind} in {scope}: use read or read-write"
    if agent is not None and agent_role(agent, table) is None:
        return (f"{_caller(seat, role, agent)}: agent {agent} has no role in {manifest_path}: "
                f"looked for [memory-access.{agent}] in {catalog.path}")
    granted = seat_memory_access(roles, catalog, environ, kind, scope, target=target, agent=agent)
    if not allows(granted, action):
        return (f"{_caller(seat, role, agent)} cannot use {action} for {kind} in {scope}: "
                f"[memory-access.{role}] in {catalog.path} grants {granted}")
    refusal = _other_team(manifest, environ, manifest_path)
    if refusal is not None:
        return refusal
    if target is not None and roles.role(target) is None:
        return f"{target} is not a seat in {_seat_lookup(manifest_path, target)}"
    return None


def verb_access(
    manifest: Mapping, environ: Mapping[str, str], scope: str, kind: str, action: str,
    *, machine_toml: Path, manifest_path: Path, files: Files | None = None,
    target: str | None = None, agent: str | None = None,
) -> str | None:
    seat = session_key(environ)
    if seat is None:
        return "CODETEAM_SESSION is unset or empty"
    try:
        catalog = memory_policy(manifest.get("product", ""), machine_toml, files=files)
        fault = catalog.fault()
    except TeamMemoryError as exc:
        fault = str(exc)
    if fault is None:
        return _policy_access(manifest, environ, seat, catalog, scope, kind, action,
                              manifest_path=manifest_path, target=target, agent=agent)
    if (scope == "repo" and kind == "handoff" and action in ("read", "read-write")
            and target in (None, seat) and agent is None):
        return _own_handoff(manifest, environ, seat, manifest_path)
    return fault


def handoff_readable(
    manifest: Mapping, seat: str, *, environ: Mapping[str, str],
    machine_toml: Path, manifest_path: Path, files: Files | None = None,
) -> str | None:
    return verb_access(manifest, {**environ, "CODETEAM_SESSION": seat}, "repo", "handoff", "read",
                       machine_toml=machine_toml, manifest_path=manifest_path, files=files)
