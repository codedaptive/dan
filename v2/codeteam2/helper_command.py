"""`codeteam2 helper`: a Codex seat's Claude helper runs as `claude -p`; an OpenAI one goes back to spawn_agent."""
from __future__ import annotations

import errno
import re
import tomllib
from pathlib import Path

from dan.manifest.seat_harness import seat_harness
from dan.manifest.seats import loop_seat_name
from dan.model.codex_launch_refused import CodexLaunchRefused
from dan.model.errors import ProcessError
from dan.model.harness.family_of import family_of
from dan.model.harness.harness import Harness
from dan.model.team import Team
from dan.paths.codex_home import codex_home
from dan.paths.env_name import env_name
from dan.paths.fault_log import fault_log_path
from dan.paths.new_stored_names import NEW_STORED
from dan.ports.cli import CommandPorts
from dan.team.agent_claude_source import agent_claude_source
from dan.team.constants import CODETEAM2
from dan.team.record_seat_fault import record_seat_fault
from dan.team.team_crew_route import team_crew_route
from dan.team.team_route_refusal import RouteRefusal

_AGENT_NAME = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]*")
_UNSAFE = re.compile(r"[^A-Za-z0-9_.()\[\]-]")


class _Refused(ValueError):
    def __init__(self, refusal: str, detail: object):
        super().__init__(detail)
        self.refusal = refusal


def helper_command(ports: CommandPorts, seat: str, agent: str, prompt: str) -> int:
    """Run the Codex seat's helper and return the exit status; no other model or harness stands in for one."""
    model = harness = None
    try:
        model, instructions = _agent(ports, seat, agent)
        family = family_of(model)
        if family == "openai":
            ports.err(f"helper {agent}: {model} is an OpenAI model, so start it with spawn_agent")
            return 1
        if family != "anthropic":
            raise _Refused("model-unsupported", f"{model} is neither a Claude nor an OpenAI model")
        harness = Harness.CLAUDE_CODE
        result = team_crew_route(ports.proc, model, f"{instructions}\n\n{prompt}", home=Path(ports.env["HOME"]))
    except (_Refused, RouteRefusal) as error:
        ports.err(f"helper {agent}: unavailable: {error}")
        _record_unavailable(ports, agent, _reason(agent, model, harness, error.refusal))
        return 1
    ports.out(result.text(), end="")
    return 0


def _reason(agent: str, model: str | None, harness: Harness | None, refusal: str) -> str:
    agent, model = (_UNSAFE.sub("?", value or "")[:64] or "none" for value in (agent, model))
    return f"helper-unavailable: {agent} model={model} harness={harness or 'none'} {refusal}"


def _record_unavailable(ports: CommandPorts, agent: str, reason: str) -> None:
    """Record one seat fault; a repeat of it goes to the orchestrator as a NOTE through `say`. The reason leaves out
    the error text, which can carry the prompt and would stop repeats from matching."""
    manifest = ports.env.get(env_name("CODETEAM_MANIFEST"), "")
    try:
        orchestrator = loop_seat_name(ports.files.read_manifest(manifest), "orchestrator")
    except (OSError, ValueError):
        orchestrator = loop_seat_name({}, "orchestrator")

    def send(recipient: str, body: str) -> None:
        argv = [str(CODETEAM2), "say", manifest, "general", NEW_STORED.sender, "NOTE", recipient, body]
        sent = ports.proc.run(argv, env=dict(ports.env), timeout=15)
        if sent.returncode:
            raise ProcessError(sent.error_text() or sent.text())

    home = ports.env.get("HOME")
    record_seat_fault(ports.files, ports.clock, fault_log_path(home) if home else None,
                      reason=reason, folder=str(Path.cwd()), log=ports.err,
                      who=f"helper {agent}", orchestrator=orchestrator, send=send)


def _codex_team(ports: CommandPorts, seat: str) -> Team:
    manifest = ports.env.get(env_name("CODETEAM_MANIFEST"))
    if not manifest:
        raise _Refused("manifest-unset", f"{env_name('CODETEAM_MANIFEST')} is unset")
    try:
        team = ports.files.read_manifest(manifest)
        harness = seat_harness(team, seat)
    except (OSError, ValueError) as error:
        raise _Refused("manifest-unreadable" if isinstance(error, OSError) else "manifest-invalid", error) from error
    if harness != "codex":
        raise _Refused("seat-not-codex", f"{seat!r} is not a Codex seat")
    return team


def _agent(ports: CommandPorts, seat: str, agent: str) -> tuple[str, str]:
    """The model and instructions of the agent's TOML in the seat's CODEX_HOME; with no TOML, those of its Claude role
    file in claude_source."""
    team = _codex_team(ports, seat)
    if not _AGENT_NAME.fullmatch(agent):
        raise _Refused("agent-name-invalid", f"{agent!r} is not an agent name")
    try:
        path = codex_home(ports.env, ports.files.expanduser) / "agents" / f"{agent}.toml"
    except CodexLaunchRefused as error:
        raise _Refused(error.reason, error) from error
    try:
        source = team.get("claude_source")
        if source and not ports.files.exists(path):
            role = agent_claude_source(ports.files, Path(ports.files.expanduser(source)) / "agents" / f"{agent}.md")
            if role:
                return role
        table = tomllib.loads(ports.files.read_text(path))
        values = table.get("model"), table.get("developer_instructions")
        if not all(isinstance(value, str) and value.strip() for value in values):
            raise ValueError(f"{path} must give a model and developer_instructions")
    except OSError as error:
        missing = error.errno == errno.ENOENT
        raise _Refused("agent-source-missing" if missing else "agent-source-unreadable", error) from error
    except ValueError as error:
        raise _Refused("agent-source-invalid", error) from error
    return values
