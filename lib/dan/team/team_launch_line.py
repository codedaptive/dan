from pathlib import Path
from typing import Protocol, runtime_checkable

from dan.manifest.assistants_by_name import assistants_by_name
from dan.model.check_launch import check_launch
from dan.model.model_refused import ModelRefused
from dan.team.team_codex_argv import codex_argv
from dan.team.team_thread_record import thread_record


@runtime_checkable
class _CodexSeats(Protocol):
    codex_bin: str
    snapshot: str
    policy: Path
    team_config: Path

    def check_codex_launch(self, display: str, argv: list[str], env: dict[str, str], *, snapshot: str,
                           policy: Path, team_config: Path) -> None: ...


def launch_line(team, s, resume_sid, new_sid):
    seat = team.seat_env(s)
    target = team.ports.seats.launch_target(team.team_json(), s.key, resume_sid)
    if _harness(team.data.manifest, s.key) == "codex":
        return _codex_line(team, target, seat["exports"])
    flags = seat["flags"] + ["--add-dir", str(target.session_dir if s.kind == "lane" else team.data.root)]
    flags += ["--name", target.display, "--append-system-prompt-file", str(target.role)]
    if resume_sid and target.transcript is not None and team.ports.files.exists(target.transcript):
        flags += ["--resume", resume_sid]
    else:
        flags += ["--session-id", new_sid()]
    env = {key: value for key, value in seat["exports"] if value is not None}
    refusal = None
    try:
        check_launch(target.display, flags, env, seat["settings"] or {},
                     routing=team.data.manifest.get("routing"), role=target.agent)
    except ModelRefused as error:
        refusal = error
    return target, seat["exports"], flags, refusal


def _harness(manifest, seat):
    entry = assistants_by_name(manifest).get(seat) or next(
        (lane for lane in manifest.get("lanes", ()) if lane["name"] == seat), {})
    harness = entry.get("harness", manifest.get("harness", "claude"))
    if harness not in ("claude", "codex"):
        raise ValueError(f"{seat}: unknown harness {harness}")
    return harness


def _codex_line(team, target, exports):
    seats = team.ports.seats
    model = team.data.manifest.get("codex_model")
    exports = [[key, "codex" if key == "HERDR_AGENT" else value] for key, value in exports]
    exports.append(["CODEX_HOME", str(team.home / "codex-home")])
    argv = []
    refusal = None
    try:
        if not isinstance(seats, _CodexSeats):
            raise ValueError("missing Codex launch prerequisite: seats adapter "
                             "(codex_bin, snapshot, policy, team_config, check_codex_launch)")
        argv = _checked_argv(team.ports.files, target, exports, model=model, codex_bin=seats.codex_bin,
                             snapshot=seats.snapshot, policy=seats.policy, team_config=seats.team_config,
                             check_codex_launch=seats.check_codex_launch)
    except ModelRefused as error:
        refusal = error
    except (OSError, ValueError) as error:
        refusal = ModelRefused(f"{target.display}: {error}", model=model, source="codex launch")
    return target, exports, tuple(argv), refusal


def _checked_argv(files, target, exports, *, model, codex_bin, snapshot, policy, team_config, check_codex_launch):
    missing = [name for name, value in (("codex_bin", codex_bin), ("snapshot", snapshot), ("policy", policy),
                                        ("team_config", team_config), ("check_codex_launch", check_codex_launch))
               if value is None]
    if not model:
        missing.append("codex_model")
    if missing:
        raise ValueError(f"missing Codex launch prerequisite: {', '.join(missing)}")
    record = thread_record(files, target.session_dir)
    argv = codex_argv(codex_bin, target.cwd, snapshot, model, record["thread_id"] if record else None)
    env = {key: value for key, value in exports if value is not None}
    check_codex_launch(target.display, argv, env, snapshot=snapshot, policy=policy, team_config=team_config)
    return argv
