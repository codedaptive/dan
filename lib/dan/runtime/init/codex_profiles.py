from __future__ import annotations

from collections.abc import Iterable

from dan.manifest.codex_profile_stem import codex_profile_stem
from dan.manifest.serialize_toml import serialize_toml
from dan.ports.session import Session
from dan.runtime.init.codex_home import codex_home
from dan.runtime.launch import Launch


def codex_profiles(session: Session, t, team, seats: Iterable[str]) -> None:
    files = session.ports.files
    folder = codex_home(t) / "profiles"
    files.ensure_folder(folder)
    for seat in seats:
        role = Launch.launch_target(session, t, team, seat)[3]
        profile: dict = {"developer_instructions": files.read_text(role)}
        if effort := t.effort_of(seat):
            profile["model_reasoning_effort"] = effort
        profile["plugins"] = {f"ccdan@dan-{t.product}": {"enabled": True}}
        data = serialize_toml(profile)
        files.write_atomic(folder / f"{codex_profile_stem(t.product, seat, data)}.toml", data, mode=0o444)
