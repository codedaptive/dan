# codechi:test zit
import hashlib
import json

import pytest

from dan.model.codex_launch_refused import CodexLaunchRefused


def test_codex_bin(codex_seats):
    build, _, _, _ = codex_seats
    assert build().codex_bin == "/opt/tools/codex"


@pytest.mark.parametrize("seat,case,reason", [
    ("orc", "present", None),
    ("alpha", "present", None),
    ("orc", "missing", "profile-missing"),
    ("orc", "ambiguous", "profile-ambiguous"),
])
def test_snapshot(codex_seats, seat, case, reason):
    build, home, _, digest = codex_seats
    path = home / "profiles" / f"dan-toy-{seat}-{digest}.toml"
    if case == "missing":
        path.unlink()
    if case == "ambiguous":
        (path.parent / f"dan-toy-{seat}-{'0' * 64}.toml").write_text("other")
    if reason is None:
        assert build().snapshot(seat) == str(path)
    else:
        with pytest.raises(CodexLaunchRefused) as caught:
            build().snapshot(seat)
        assert (caught.value.seat, caught.value.reason) == (seat, reason)


def test_team_config(codex_seats):
    build, home, _, _ = codex_seats
    assert build().team_config == str(home / "config.toml")


def test_policy(codex_seats):
    build, _, policy, _ = codex_seats
    assert build().policy == str(policy)


@pytest.mark.parametrize("case,reason", [
    ("accepted", None),
    ("team-root", None),
    ("orc-session-folder", "config-key"),
    ("alpha-lane-cwd", None),
    ("unrelated-root-child", "config-key"),
    ("policy-mismatch", "config-provider"),
    ("exports-only", "policy-env-unset"),
    ("missing-trust", "codex-trust-stale"),
    ("wrong-trust", "codex-trust-stale"),
    ("missing-profile", "profile-missing"),
    ("missing-config", "config-missing"),
    ("effort-mismatch", "profile-key"),
    ("outside-same-stem", "profile-flag"),
    ("filename-bytes-mismatch", "profile-flag"),
])
def test_check_codex_launch(codex_seats, monkeypatch, tmp_path, case, reason):
    build, home, policy, digest = codex_seats
    trust = {"missing-trust": None, "wrong-trust": "0" * 64}.get(
        case, "0cbcae5314557c56e57b28e180f747b18ed858897d7489bcfc7e7ab3c58c6ac6")
    seats = build(trust)
    snapshot = home / "profiles" / f"dan-toy-orc-{digest}.toml"
    config = home / "config.toml"
    project = {
        "team-root": tmp_path / "base",
        "orc-session-folder": tmp_path / "base/design/Orchestrator",
        "alpha-lane-cwd": tmp_path / "lane-launch",
        "unrelated-root-child": tmp_path / "base/unrelated",
    }.get(case)
    if project is not None:
        config.write_text(config.read_text() + f'\n[projects.{json.dumps(str(project))}]\ntrust_level = "trusted"\n')
    if case == "policy-mismatch":
        policy.write_text(policy.read_text().replace("http://proxy.invalid/v1", "http://other.invalid/v1"))
    if case == "exports-only":
        monkeypatch.delenv("PROXY_KEY")
    if case == "missing-profile":
        snapshot.unlink()
    if case == "missing-config":
        config.unlink()
    if case == "outside-same-stem":
        outside = tmp_path / snapshot.name
        outside.write_bytes(snapshot.read_bytes())
        snapshot = outside
    stem = snapshot.stem
    if case == "filename-bytes-mismatch":
        profile = snapshot.read_bytes() + b"\n"
        snapshot.write_bytes(profile)
        stem = f"dan-toy-orc-{hashlib.sha256(profile).hexdigest()}"
    argv = ["/opt/tools/codex", "-p", stem, "-m", "gpt-test"]
    kwargs = dict(snapshot=str(snapshot), policy=str(policy), team_config=str(config), seat="orc",
                  effort="low" if case == "effort-mismatch" else "high")
    if reason is None:
        assert seats.check_codex_launch("Orc-Toy", argv, {}, **kwargs) is None
    else:
        with pytest.raises(CodexLaunchRefused) as caught:
            seats.check_codex_launch("Orc-Toy", argv, {"PROXY_KEY": "export-value"}, **kwargs)
        assert (caught.value.seat, caught.value.reason) == ("orc", reason)
        if case in ("outside-same-stem", "filename-bytes-mismatch"):
            assert str(snapshot) in caught.value.detail
        if case in ("orc-session-folder", "unrelated-root-child"):
            assert caught.value.detail == f'projects."{project}"'
