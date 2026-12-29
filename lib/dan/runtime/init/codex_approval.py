from __future__ import annotations

import hashlib
import shlex
import sys
import tomllib
from pathlib import Path
from typing import NoReturn

from dan.manifest.harness_of import harness_of
from dan.manifest.install_record_write import DEFAULT_PATH, install_record_write
from dan.manifest.serialize_toml import serialize_toml
from dan.ports.session import Session
from dan.runtime.init.codex_config import codex_config
from dan.runtime.init.codex_home import codex_home
from dan.runtime.init.codex_plugin import codex_plugin
from dan.runtime.init.codex_profiles import codex_profiles
from dan.runtime.launch import Launch
from dan.runtime.trust import Trust
from dan.manifest.install_record import install_record


_POLICY_PATH = "~/.codeteam/codex-launch-policy.toml"


def codex_approval(session: Session, t, team) -> None:
    names = [*t.staff(), *team["lanes"]]
    seats = [name for name in names if harness_of(t.m, name) == "codex"]
    if not seats:
        return
    files = session.ports.files
    home = codex_home(t)
    digest = hashlib.sha256(codex_plugin(session, t)).hexdigest()
    codex_profiles(session, t, team, seats)

    policy = tomllib.loads(files.read_text(files.expanduser(_POLICY_PATH)))
    config = home / "config.toml"
    current = tomllib.loads(files.read_text(config)) if files.exists(config) else {}
    launch = Trust.launch_dirs(session, t, team)
    merged = current | policy
    if "projects" in merged:
        merged["projects"] = {name: entry for name, entry in merged["projects"].items() if name in launch}
    written = serialize_toml(merged)
    files.write_atomic(config, written)

    pending = home / f"dan-{t.product}-approval.sha256"
    trusted = _approved_config(session, t, team, seats[0], policy, written, digest, pending)

    try:
        copied = codex_config(written, trusted, t.product, map(Path, launch))
    except ValueError as error:
        sys.exit(str(error))
    files.write_atomic(config, copied)
    install_record_write(files=files, team=t.product, hooks_sha256=digest)
    files.remove(pending, missing_ok=True)


def _approved_config(session: Session, t, team, seat: str, policy: dict, written: bytes, digest: str,
                     pending: Path) -> bytes:
    files = session.ports.files
    plugin = f"ccdan@dan-{t.product}"
    try:
        record = install_record(files=files, team=t.product)
    except ValueError as error:
        sys.exit(f"init stops at a hand step: seat {seat} uses codex, but {error}")
    approval = codex_home(t) / f"dan-{t.product}-approval.config.toml"
    bound = files.exists(approval) and files.exists(pending) and files.read_text(pending) == digest
    evidence = [files.read_bytes(approval)] if bound else []
    if record["hooks_sha256"] == digest:
        evidence.append(written)
    trusted = next((data for data in evidence if _trusts(data, plugin)), None)
    if trusted is not None:
        return trusted
    if not bound:
        files.write_atomic(approval, serialize_toml({"plugins": {plugin: {"enabled": True}}}))
        files.write_atomic(pending, digest)
    _stop_at_hand_step(session, t, team, seat, policy, record["codex_path"])


def _stop_at_hand_step(session: Session, t, team, seat: str, policy: dict,
                       binary: str | None) -> NoReturn:
    if not binary:
        record = session.ports.files.expanduser(DEFAULT_PATH)
        sys.exit(f"init stops at a hand step: seat {seat} uses codex, but {record} has no [codex] path.")
    model = Launch.launch_target(session, t, team, seat)[5]
    sys.exit(_instructions(t, binary, model, policy))


def _trusts(data: bytes, plugin: str) -> bool:
    state = tomllib.loads(data.decode()).get("hooks", {}).get("state", {})
    return any(name.startswith(f"{plugin}:") for name in state)


def _instructions(t, binary: str, model: str, policy: dict) -> str:
    provider = policy["model_providers"][policy["model_provider"]]
    variables = [provider.get("env_key"), *provider.get("env_http_headers", {}).values()]
    argv = [binary, "-C", str(t.root), "-p", f"dan-{t.product}-approval", "-m", model,
            "-s", "danger-full-access", "-a", "never"]
    return "\n".join([
        f"init stops at a hand step: a person approves the Codex hooks of {t.product}.",
        f"Export these in your shell first: {', '.join(filter(None, variables))}",
        "Then run:",
        f"  CODEX_HOME={shlex.quote(str(codex_home(t)))} {shlex.join(argv)}",
        f"Approve only the ccdan@dan-{t.product} hook prompt, exit Codex, and run init again.",
    ])
