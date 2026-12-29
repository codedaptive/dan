from functools import partial
from typing import Protocol, runtime_checkable

from dan.model.check_launch import check_launch
from dan.model.model_refused import ModelRefused
from dan.manifest.harness_of import harness_of
from dan.team.constants import CT_HOME
from dan.team.team_codex_argv import codex_argv
from dan.team.team_thread_record import thread_record


@runtime_checkable
class _CodexSeats(Protocol):
    codex_bin: str | None
    policy: str
    team_config: str

    def snapshot(self, seat: str) -> str: ...

    def check_codex_launch(self, display: str, argv: list[str], env: dict[str, str], *, snapshot: str,
                           policy: str, team_config: str, seat: str, effort: str | None) -> None: ...


def launch_line(team, s, resume_sid, new_sid):
    seat = team.seat_env(s)
    target = team.ports.seats.launch_target(team.team_json(), s.key, resume_sid)
    try:
        harness = harness_of(team.data.manifest, s.key)
    except ValueError as error:
        refused = ModelRefused(f"{target.display}: {error}", model=None, source="harness selection")
        return target, seat["exports"], (), refused
    if harness == "codex":
        return _codex_line(team, s.key, target, seat)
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


def _require_codex_approval(record):
    if isinstance(record, Exception):
        raise ValueError(f"Codex is not approved: the installer record cannot be read: {record}")
    if record.get("harness", {}).get("codex") is not True:
        raise ValueError("Codex is not approved: the installer record needs [harness] codex = true")


def _codex_line(team, key, target, seat):
    seats = team.ports.seats
    model = team.data.manifest.get("codex_model")
    exports = [[name, "codex" if name == "HERDR_AGENT" else value]
               for name, value in seat["exports"] if name not in ("CODEX_HOME", "PYTHONPATH")]
    exports.append(["CODEX_HOME", str(team.home / "codex-home")])
    pythonpath = (str(CT_HOME / "lib"), dict(seat["exports"]).get("PYTHONPATH"))
    exports.append(["PYTHONPATH", ":".join(filter(None, pythonpath))])
    flags = seat["flags"]
    effort = flags[flags.index("--effort") + 1] if "--effort" in flags else None
    argv = []
    refusal = None
    try:
        _require_codex_approval(team.settings.install_record)
        if not isinstance(seats, _CodexSeats):
            raise ValueError("missing Codex launch prerequisite: seats adapter "
                             "(codex_bin, snapshot, policy, team_config, check_codex_launch)")
        argv = _checked_argv(team.ports.files, target, exports, model=model, codex_bin=seats.codex_bin,
                             snapshot=seats.snapshot(key), policy=seats.policy, team_config=seats.team_config,
                             check_codex_launch=partial(seats.check_codex_launch, seat=key, effort=effort))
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
